extends SceneTree
const Native=preload("res://hero/native_motion_reconstruction.gd")
const Motion=preload("res://hero/motion_director.gd")
var failures:=0
func _initialize():call_deferred("run")
func check(value:bool,why:String)->void:
	if not value:failures+=1;printerr("FAIL ",why)
func run()->void:
	var records:=Native.records()
	check(records.size()==9,"nine verified source clips")
	check(Motion.source_count()==586,"native library retained")
	check(absf(Native.root_at("movement_sprint_000_idlelevel1",24).z-1.68)<0.001,"native sprint displacement")
	check(int(records.shot_idle_020.touch[0][0])==25,"source shot touch frame")
	var game=load("res://main.tscn").instantiate();root.add_child(game);await process_frame
	for portrait in [false,true]:
		game.set_orientation(portrait);game.app._show("native_motion");await process_frame
		var lab=game.app.overlay.get_node_or_null("NativeMotionLab")
		check(lab!=null and lab.available,"lab route original rig")
		if lab==null or not lab.available:continue
		for i in lab.NAMES.size():
			lab.clip_index=i;lab.native=true;lab.reset()
			var n:String=lab.NAMES[i]
			var a:Animation=Motion.SOURCE.get_animation(n)
			for f in [0.0,0.25,0.5,0.75,1.0]:
				lab.clock=a.length*f;lab.sample()
				check(lab.rig.position.is_finite() and lab.camera.global_position.is_finite(),"finite pose "+n)
				var p:=Native.root_at(n,lab.clock*100)
				check(lab.rig.position.distance_to(lab.rig.basis*Vector3(p.x,0,p.z))<0.001,"source root "+n)
				var rec:Dictionary=lab.rig._clip_record(n)
				for bone in rec.ids:
					var idx:int=lab.rig.sk.find_bone(bone)
					if idx>=0:
						var want:=a.rotation_track_interpolate(rec.ids[bone],lab.clock)
						check(absf(want.dot(lab.rig.sk.get_bone_pose_rotation(idx)))>0.9999,"exact source rotation "+bone)
			lab.native=false;lab.reset();lab.clock=a.length;lab.sample()
			check(lab.rig.position.length()<0.001,"legacy root stays still")
	game.queue_free();await process_frame
	print("Native motion: ",failures," failures")
	quit(0 if failures==0 else 1)
