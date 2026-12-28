extends RefCounted
## Source root path and touch events restored from the upstream .anim files.
## This is a clip viewer, not the native match engine or a new physics system.
const Rig=preload("res://hero/original_rig.gd")
const DATA=preload("res://hero/motion_director.gd")
static var clips:Dictionary={}
static func records()->Dictionary:
	if clips.is_empty():
		var parsed:Variant=JSON.parse_string(FileAccess.get_file_as_string("res://hero/native_motion_data.json"))
		if parsed is Dictionary:clips=parsed.get("clips",{})
	return clips
static func point(v:Array)->Vector3:
	return Vector3(float(v[1]),float(v[2]),float(v[3]))
static func root_at(name:String,frame:float)->Vector3:
	var keys:Array=records().get(name,{}).get("root",[])
	if keys.is_empty():return Vector3.ZERO
	for i in range(1,keys.size()):
		if frame<=float(keys[i][0]):
			return point(keys[i-1]).lerp(point(keys[i]),clampf(inverse_lerp(float(keys[i-1][0]),float(keys[i][0]),frame),0,1))
	return point(keys.back())
static func pose(rig:Node3D,name:String,seconds:float,native:bool,ground_offset:float=0.0)->void:
	var rec:Dictionary=Rig._clip_record(name)
	if rec.is_empty():return
	var a:Animation=rec.anim
	var t:=clampf(seconds,0,a.length)
	rig.position=Vector3.ZERO
	if not native:
		rig._raw(name,t/maxf(0.001,a.length),1.0)
		return
	# Absolute source parent-local rotations, no procedural angles, Euler
	# interpolation, IK, proxy animation or forced seam. Original skin binds.
	for i in rig.sk.get_bone_count():
		var bone:String=rig.sk.get_bone_name(i)
		var q:Quaternion=rig.sk.get_bone_rest(i).basis.get_rotation_quaternion()
		if rec.ids.has(bone):q=a.rotation_track_interpolate(rec.ids[bone],t)
		rig.sk.set_bone_pose_rotation(i,q.normalized())
	var p:=root_at(name,t*100.0)
	rig.model.position=Vector3(0,p.y+ground_offset,0)
	# The existing rig faces +X after its +90 degree rotation.
	rig.position=rig.basis*Vector3(p.x,0,p.z)
	rig.sk.force_update_all_bone_transforms()
	rig.mount.transform=rig.sk.get_bone_global_pose(rig.neck_id)*rig.neck_bind*Rig.FIT
	rig._measure()
