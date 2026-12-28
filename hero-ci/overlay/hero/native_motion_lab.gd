extends Control
const Native=preload("res://hero/native_motion_reconstruction.gd")
const Rig=preload("res://hero/original_rig.gd")
const Motion=preload("res://hero/motion_director.gd")
const NAMES=["movement_idle_000_idlelevel1","movement_sprint_000_idlelevel1","ballcontrol_walk_000","ballcontrol_sprint_000_close","pass_idle_000","highpass_idle_000_long","shot_idle_020","shot_idle_090","trap_idle_000_IB000"]
const LABELS=["Idle","Sprint","Walk with ball","Sprint with ball","Ground pass","Lofted pass","Shot 20°","Shot 90°","First touch"]
var app:Control
var rig:Node3D
var camera:Camera3D
var stage:Node3D
var slider:HSlider
var status:Label
var play_button:Button
var ball:MeshInstance3D
var clip_index:=1
var clock:=0.0
var duration:=1.0
var rate:=0.25
var playing:=false
var native:=true
var ground_offset:=0.0
var close_view:=false
var available:=false
var prev_foot:=Vector3.ZERO
var prev_clock:=-1.0
var slip:=0.0
func build(owner:Control)->void:
	app=owner
	var margin:=MarginContainer.new();add_child(margin);margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for edge in ["left","right","top","bottom"]:margin.add_theme_constant_override("margin_"+edge,10)
	var col:VBoxContainer=app._v(margin,6)
	var header:HBoxContainer=app._h(col)
	var title:Label=app._label("NATIVE MOTION LAB",22,app.GOLD);title.size_flags_horizontal=Control.SIZE_EXPAND_FILL;header.add_child(title)
	app._button(header,"BACK",func():app._show("labs"))
	var select:=OptionButton.new();select.size_flags_horizontal=Control.SIZE_EXPAND_FILL;col.add_child(select)
	for label in LABELS:select.add_item(label)
	select.select(clip_index);select.item_selected.connect(func(i:int):clip_index=i;reset())
	var frame:=SubViewportContainer.new();frame.stretch=true;frame.size_flags_vertical=Control.SIZE_EXPAND_FILL;frame.custom_minimum_size.y=240;col.add_child(frame)
	var view:=SubViewport.new();view.own_world_3d=true;view.render_target_update_mode=SubViewport.UPDATE_ALWAYS;frame.add_child(view)
	stage=Node3D.new();view.add_child(stage)
	var env:=WorldEnvironment.new();var e:=Environment.new();e.background_mode=Environment.BG_COLOR;e.background_color=Color("#b7c8c0");e.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR;e.ambient_light_color=Color.WHITE;e.ambient_light_energy=0.8;env.environment=e;stage.add_child(env)
	var light:=DirectionalLight3D.new();stage.add_child(light);light.rotation_degrees=Vector3(-50,-28,0);light.shadow_enabled=true
	var p:=PlaneMesh.new();p.size=Vector2(30,16);_mesh(p,Color("#457454"),Vector3.ZERO)
	for i in range(-3,9):
		var line:=BoxMesh.new();line.size=Vector3(0.012,0.003,4);_mesh(line,Color("#96ac85"),Vector3(i,0.003,0))
	rig=Rig.new();stage.add_child(rig);available=rig.build(app.career_identity,Color("#8f3049"),false)
	var bm:=SphereMesh.new();bm.radius=0.11;bm.height=0.22;ball=_mesh(bm,Color.WHITE,Vector3.ZERO)
	camera=Camera3D.new();stage.add_child(camera);camera.current=true;camera.fov=48
	var mode:HBoxContainer=app._h(col)
	var source:Button=app._button(mode,"SOURCE ROOT",func():pass,true)
	source.pressed.connect(func():native=not native;source.text="SOURCE ROOT" if native else "HERO LEGACY";reset())
	var cam:Button=app._button(mode,"FULL BODY",func():pass)
	cam.pressed.connect(func():close_view=not close_view;cam.text="BOOT VIEW" if close_view else "FULL BODY";sample())
	var transport:HBoxContainer=app._h(col)
	play_button=app._button(transport,"PLAY",func():playing=not playing;play_button.text="PAUSE" if playing else "PLAY")
	app._button(transport,"REPLAY",func():reset();playing=true;play_button.text="PAUSE")
	var speed:OptionButton=OptionButton.new();transport.add_child(speed)
	for s in ["0.1×","0.25×","0.5×","1×"]:speed.add_item(s)
	speed.select(1);speed.item_selected.connect(func(i:int):rate=[0.1,0.25,0.5,1.0][i])
	slider=HSlider.new();slider.step=0.005;slider.custom_minimum_size.y=32;col.add_child(slider)
	slider.value_changed.connect(func(v:float):clock=v;prev_clock=-1;sample())
	status=app._label("",15,app.MUTED);col.add_child(status)
	reset()
func _mesh(mesh:Mesh,color:Color,pos:Vector3)->MeshInstance3D:
	var node:=MeshInstance3D.new();node.mesh=mesh
	var mat:=StandardMaterial3D.new();mat.albedo_color=color;mat.roughness=0.85;node.material_override=mat
	stage.add_child(node);node.position=pos;return node
func reset()->void:
	if not available:status.text="Original rig unavailable";return
	var name:String=NAMES[clip_index]
	duration=Motion.SOURCE.get_animation(name).length
	clock=0;playing=false;play_button.text="PLAY";prev_clock=-1;slip=0
	Native.pose(rig,name,0,true,0)
	ground_offset=0.005-rig.plant
	slider.max_value=duration;slider.set_value_no_signal(0);sample()
func sample()->void:
	if not available:return
	var name:String=NAMES[clip_index]
	Native.pose(rig,name,clock,native,ground_offset)
	var data:Dictionary=Native.records()[name]
	var root_pos:=Native.root_at(name,clock*100)
	var touch:Array=data.touch
	ball.visible=not touch.is_empty()
	if ball.visible:
		var p:=Native.point(touch[0]);ball.position=rig.basis*p
	var foot:Vector3=rig.to_global(rig.toe)
	if prev_clock>=0 and absf(clock-prev_clock)>0.00001:slip=foot.distance_to(prev_foot)
	prev_foot=foot;prev_clock=clock
	var focus:Vector3=rig.position+Vector3(0,0.95,0)
	if close_view:focus=rig.position+Vector3(0,0.23,0)
	camera.position=focus+(Vector3(1.65,0.65,1.75) if close_view else Vector3(2.0,1.0,4.2));camera.look_at(focus)
	var event:="No authored touch"
	if not touch.is_empty():event="Touch frame %d (%.2fs)"%[int(touch[0][0]),float(touch[0][0])/100.0]
	status.text="%s  |  %.2fs / %.2fs  |  %s\nRoot %.2fm • sole %.1fcm • toe Δ %.1fcm • %d FPS"%["Source" if native else "Legacy",clock,duration,event,Vector2(root_pos.x,root_pos.z).length(),rig.plant*100,slip*100,Engine.get_frames_per_second()]
func _process(dt:float)->void:
	if not available or not playing:return
	clock=minf(duration,clock+dt*rate)
	slider.set_value_no_signal(clock);sample()
	if clock>=duration:playing=false;play_button.text="PLAY"
