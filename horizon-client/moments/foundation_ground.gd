extends "res://pitch_screen.gd"
const UI = preload("res://foundation_theme.gd")
const TOUCH = preload("res://front_end/touch_match_controls.gd")
var touch_overlay: Control
var mode_selector: OptionButton
var evolution_selector: OptionButton
var rhythm_label: Label
var dev_toggle: Button
var diagnostic_controls: Array[Control] = []
var diagnostics_visible := false
const REPLAY = preload("res://dev/flight_replay.gd")
var recorder: Node
var mark_button: Button
var record_status: Label
var export_dialog: FileDialog
var export_full := true
var replay: Control
var tactics_panel: AcceptDialog
var pose_button: Button
const TACTICS = preload("res://front_end/horizon_tactics_panel.gd")
const MOMENTS = preload("res://front_end/moments_lab.gd")
var moments_dialog
var moments_button: Button


func _ready() -> void:
	theme=UI.theme()
	var col := UI.margin(self,8)
	col.add_theme_constant_override("separation",5)
	var head := HBoxContainer.new(); col.add_child(head)
	var title := UI.label(head,"H / GROUND",22,Color("8dc5b7")); title.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	mode_selector = OptionButton.new()
	mode_selector.add_item("PLAYER / ST",1)
	mode_selector.add_item("TEAM",2)
	mode_selector.add_item("CPU",0)
	head.add_child(mode_selector)
	mode_selector.item_selected.connect(_mode_selected)
	evolution_selector=OptionButton.new()
	evolution_selector.add_item("ORIGINAL",0)
	evolution_selector.add_item("EVOLUTION",1)
	evolution_selector.select(1)
	head.add_child(evolution_selector)
	evolution_selector.item_selected.connect(_evolution_selected)
	rhythm_label=UI.label(head,"EVO / READY",13,Color("b9d9a0"))
	UI.button(head,"TACTICS",_open_tactics)
	pose_button=UI.button(head,"3D CLIPS",_cycle_view_path)
	pose_button.tooltip_text="Cycle: 3D CLIPS / 3D POSE / 2D CLASSIC / 2D PREMIUM / 3D HYBRID / 3D MINIATURE"
	dev_toggle=UI.button(head,"DEV",_toggle_diagnostics)
	dev_toggle.size_flags_horizontal=Control.SIZE_SHRINK_END
	lab=load("res://pitch_integration.gd").new(); add_child(lab); lab.setup(self,col)
	recorder=get_node_or_null("/root/FlightRecorder")
	if recorder != null: recorder.attach(lab)
	var record_bar:=HBoxContainer.new(); col.add_child(record_bar)
	col.move_child(record_bar,1)
	record_status=UI.label(record_bar,"REC / READY",13,Color("e7a39b")); record_status.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	moments_button=UI.button(record_bar,"MOMENTS",_open_moments)
	mark_button=UI.button(record_bar,"MARK",_mark)
	UI.button(record_bar,"REPLAY",_replay)
	UI.button(record_bar,"BENCHMARK",_benchmark)
	UI.button(record_bar,"EXPORT MARKS",func(): _export(false))
	UI.button(record_bar,"EXPORT ALL",func(): _export(true))
	fluid_live=UI.label(col,"FLUID / READY",13,Color("8dc5b7"))
	col.move_child(fluid_live,2)
	fluid_live.hide()
	var bar: Node = lab.back_button.get_parent()
	for child in bar.get_children():
		if child is Button and child!=lab.quality_button and not child.text in ["BACK","CAMERA","START MATCH","STOP","COPY REPORT","STADIUM BARE","PRESENT"]:
			diagnostic_controls.append(child)
	diagnostic_controls.append(lab.motion_label)
	diagnostic_controls.append(lab.stats)
	diagnostic_controls.append(lab.actions_button)
	diagnostic_controls.append(lab.sync_selector.get_parent())
	lab.status.add_theme_font_size_override("font_size",14)
	_apply_diagnostics()
	touch_overlay=TOUCH.new()
	add_child(touch_overlay)
	touch_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	touch_overlay.configure(lab,lab.pitch_vp.get_parent())
	var driver := get_node_or_null("/root/NativeMatch")
	if driver != null:
		mode_selector.select(maxi(0,mode_selector.get_item_index(int(driver.touch_mode))))
		evolution_selector.select(1 if driver.evolution_enabled else 0)
		driver.snapshot.connect(_evolution_snapshot)
		_set_pose_path(not bool(driver.evolution_enabled))
		# 60 Hz is the existing compact-pose path, selected for responsiveness.
		if not driver.attempted and driver.motion_supported(): driver.set_motion_hz(60)
		if lab.visual_style<0: lab.set_adaptive_camera(true)

func _open_moments() -> void:
	if is_instance_valid(moments_dialog): return
	var driver := get_node_or_null("/root/NativeMatch")
	if driver==null: return
	if is_instance_valid(touch_overlay):
		touch_overlay.suspended=true
		touch_overlay._clear_input()
	moments_dialog=MOMENTS.new()
	add_child(moments_dialog)
	moments_dialog.configure(int(driver.moment_requested),int(driver.latest.get("moment_id",0)),bool(driver.busy or driver.attempted),bool(driver.available()))
	moments_dialog.moment_selected.connect(_launch_moment)
	moments_dialog.confirmed.connect(_close_moments)
	moments_dialog.canceled.connect(_close_moments)
	moments_dialog.popup_centered()

func _close_moments() -> void:
	if is_instance_valid(moments_dialog): moments_dialog.queue_free()
	moments_dialog=null
	if is_instance_valid(touch_overlay): touch_overlay.suspended=false

func _launch_moment(id: int) -> void:
	var driver := get_node_or_null("/root/NativeMatch")
	if driver==null: return
	# Reuse the existing match start action and input mapping rather than inventing another engine path.
	var start: Button
	for child in lab.back_button.get_parent().get_children():
		if child is Button and child.text=="START MATCH":
			start=child
			break
	if not is_instance_valid(start) or start.disabled:
		moments_dialog.set_feedback("START MATCH is not available. Return to Ground.")
		return
	if not driver.select_moment(id):
		moments_dialog.set_feedback("Restart Godot before starting another moment.")
		return
	if id>0:
		mode_selector.select(mode_selector.get_item_index(2))
		touch_overlay.change_mode(2)
	_close_moments()
	moments_button.text="MOMENTS / LOADING" if id>0 else "MOMENTS"
	start.pressed.emit()

func _mode_selected(index: int) -> void:
	if is_instance_valid(touch_overlay): touch_overlay.change_mode(mode_selector.get_item_id(index))

func _toggle_diagnostics() -> void:
	diagnostics_visible = not diagnostics_visible
	_apply_diagnostics()

func _apply_diagnostics() -> void:
	for control in diagnostic_controls: control.visible=diagnostics_visible
	dev_toggle.text="DEV ON" if diagnostics_visible else "DEV"

func _evolution_selected(index: int) -> void:
	var driver := get_node_or_null("/root/NativeMatch")
	if driver == null: return
	if is_instance_valid(touch_overlay): touch_overlay._clear_input()
	driver.set_evolution(evolution_selector.get_item_id(index)==1)
	_set_pose_path(not bool(driver.evolution_enabled))
	rhythm_label.text="SWITCHING..." if driver.attempted else ("EVO / READY" if driver.evolution_enabled else "ORIGINAL / READY")

func _set_pose_path(direct: bool) -> void:
	if not is_instance_valid(lab): return
	lab.set_direct_pose(direct)
	pose_button.text = lab.visual_style_name()

func _cycle_view_path() -> void:
	if not is_instance_valid(lab): return
	if lab.visual_style>=0:
		if lab.visual_style<3:
			lab.set_visual_style(lab.visual_style+1)
		else:
			lab.set_visual_style(-1)
			_set_pose_path(false)
	elif lab.direct_pose_enabled:
		lab.set_visual_style(0)
	else:
		_set_pose_path(true)
	pose_button.text=lab.visual_style_name()

func _evolution_snapshot(packet: Dictionary) -> void:
	var driver := get_node_or_null("/root/NativeMatch")
	if driver == null: return
	if int(packet.get("evolution_v",0))!=1:
		rhythm_label.text="EVO / NO ACK"
		return
	var active := bool(packet.get("evolution_active",false))
	if active!=bool(driver.evolution_enabled):
		rhythm_label.text="SWITCHING..."
		return
	if not active:
		rhythm_label.text="ORIGINAL"
		return
	var phases: Array=packet.get("rhythm_phase",[])
	var tempos: Array=packet.get("rhythm_tempo",[])
	if phases.size()!=2 or tempos.size()!=2:
		rhythm_label.text="EVO / ACTIVE"
		return
	var names := ["DEF","BUILD","FLOW","BURST"]
	rhythm_label.text="EVO %s %d%% | %s %d%%" % [names[clampi(int(phases[0]),0,3)],roundi(float(tempos[0])*100),names[clampi(int(phases[1]),0,3)],roundi(float(tempos[1])*100)]

func _process(_dt: float) -> void:
	if is_instance_valid(moments_button):
		var moment_driver := get_node_or_null("/root/NativeMatch")
		if moment_driver!=null and moment_driver.moment_requested>0:
			var acknowledged := int(moment_driver.latest.get("moment_id",0))
			if acknowledged==int(moment_driver.moment_requested):
				moments_button.text="MOMENTS / "+str(acknowledged)
			elif moment_driver.ended:
				moments_button.text="MOMENTS / RESTART"
	_refresh_fluid()
	if is_instance_valid(feel_readout):
		var driver := get_node_or_null("/root/NativeMatch")
		if driver!=null:
			feel_readout.text="Requested: %d min | native: %s min\nInput: %s | accepted: %d" % [driver.feel_match_minutes,str(driver.latest.get("feel_match_minutes","pending")),driver.feel_route_status(),int(driver.latest.get("feel_input_local_accepted",0))]
			if int(driver.latest.get("feel_gameplay_v",0))==1:
				feel_readout.text += "\nGameplay: %s" % ("ACTIVE" if bool(driver.latest.get("feel_gameplay_active",false)) else "OFF / inactive")
			else:
				feel_readout.text += "\nGameplay: native acknowledgement pending"
	if is_instance_valid(defense_readout): _refresh_defense_readout()
	if is_instance_valid(animation_readout) and is_instance_valid(lab): animation_readout.text=lab.human_animation.status()
	if is_instance_valid(camera_readout) and is_instance_valid(lab):
		camera_readout.text=lab.adaptive_camera.status() if lab.camera_mode==lab.CAMERA_ADAPTIVE and lab.visual_style<0 else "FIXED CAMERA / adaptive requires 3D CLIPS or 3D POSE"
	if is_instance_valid(presentation_fps) and is_instance_valid(lab.presentation):
		presentation_fps.text="%d FPS | %s" % [roundi(lab.presentation.fps_avg),lab.presentation.texture_status]
	if recorder==null or not is_instance_valid(record_status): return
	mark_button.disabled=recorder.file==null or not recorder.error.is_empty()
	record_status.text="REC  %d frames / %d marks" % [recorder.frames,recorder.marks.size()]
	if recorder.file==null: record_status.text="REC READY / %d saved" % recorder.frames
	if not recorder.error.is_empty(): record_status.text=recorder.error

func _mark() -> void:
	if recorder!=null: recorder.mark()

func _replay() -> void:
	if recorder==null or recorder.frames==0: return
	var driver:=get_node_or_null("/root/NativeMatch")
	if driver!=null and driver.busy:
		_notice("Stop the match before opening Replay Studio. Native play continues until stopped.")
		return
	if is_instance_valid(replay): return
	replay=REPLAY.new(); add_child(replay); replay.z_index=100
	replay.configure(recorder)

func _notice(message: String) -> void:
	var popup:=AcceptDialog.new(); popup.title="HORIZON FLIGHT RECORDER"; popup.dialog_text=message
	add_child(popup); popup.confirmed.connect(popup.queue_free); popup.canceled.connect(popup.queue_free); popup.popup_centered()

func _benchmark() -> void:
	if recorder==null or recorder.frames==0: return
	var s: Dictionary=recorder.summary()
	var p: Array=s.get("speed_percent",[0,0,0,0])
	var text: String="Measured Horizon movement (in-play player-seconds)\n<2 m/s: %.1f%%\n2–4 m/s: %.1f%%\n4–7 m/s: %.1f%%\n≥7 m/s: %.1f%%\n\nFrames: %d | marks: %d\nExact input acknowledgement: %s ms (n=%d)\nNative ack is NOT foot contact or screen latency.\nReal-match reference: use bundled benchmark_compare.py with Metrica data; no reference dataset bundled." % [float(p[0]),float(p[1]),float(p[2]),float(p[3]),int(s.get("frames",0)),s.get("marks",[]).size(),str(s.get("mean_observed_exact_ack_ms")),int(s.get("exact_input_ack_count",0))]
	_notice(text)

func _export(full: bool) -> void:
	if recorder==null or recorder.frames==0:
		_notice("No recorded match yet. Start a match first."); return
	var driver:=get_node_or_null("/root/NativeMatch")
	if driver!=null and driver.busy:
		_notice("Stop the match before exporting to avoid interrupting play."); return
	if is_instance_valid(export_dialog): export_dialog.queue_free()
	export_full=full
	export_dialog=FileDialog.new(); add_child(export_dialog)
	export_dialog.file_mode=FileDialog.FILE_MODE_SAVE_FILE; export_dialog.access=FileDialog.ACCESS_FILESYSTEM
	export_dialog.filters=PackedStringArray(["*.zip ; Flight Recorder ZIP"])
	export_dialog.current_dir=OS.get_system_dir(OS.SYSTEM_DIR_DOWNLOADS)
	export_dialog.current_file="Horizon-flight-"+str(recorder.session)+("-full.zip" if full else "-marks.zip")
	export_dialog.file_selected.connect(_save_export)
	export_dialog.popup_centered_ratio(0.85)

func _save_export(path: String) -> void:
	if not path.to_lower().ends_with(".zip"): path+=".zip"
	var result: String=recorder.export_to(path,export_full)
	# Android editor may not grant Downloads access; save to user data instead.
	if not result.begins_with("Saved:"):
		var fallback:=ProjectSettings.globalize_path("user://flight_recorder/flight-export.zip")
		result=recorder.export_to(fallback,export_full)
	DisplayServer.clipboard_set(result)
	_notice(result+"\nLocation copied to clipboard. Send the ZIP file, not the location text.")

func _open_tactics() -> void:
	if is_instance_valid(tactics_panel): return
	var driver := get_node_or_null("/root/NativeMatch")
	if driver == null: return
	if is_instance_valid(touch_overlay):
		touch_overlay.suspended=true
		touch_overlay._clear_input()
	tactics_panel=TACTICS.new()
	add_child(tactics_panel)
	tactics_panel.configure(driver)
	tactics_panel.confirmed.connect(_close_tactics)
	tactics_panel.canceled.connect(_close_tactics)
	tactics_panel.popup_centered_ratio(0.86)

func _close_tactics() -> void:
	if is_instance_valid(touch_overlay):
		touch_overlay._clear_input()
		touch_overlay.suspended=false
	if is_instance_valid(tactics_panel): tactics_panel.queue_free()


var presentation_dialog: AcceptDialog
var presentation_fps: Label
func _open_presentation() -> void:
	if is_instance_valid(presentation_dialog) or not is_instance_valid(lab.presentation): return
	if is_instance_valid(touch_overlay):
		touch_overlay.suspended=true; touch_overlay._clear_input()
	var visual=lab.presentation
	presentation_dialog=AcceptDialog.new(); presentation_dialog.title="MATCH PRESENTATION"; presentation_dialog.ok_button_text="BACK TO MATCH"
	add_child(presentation_dialog)
	var col:=VBoxContainer.new(); col.custom_minimum_size=Vector2(570,350); presentation_dialog.add_child(col)
	var weather:=OptionButton.new(); col.add_child(weather)
	for title in preload("res://front_end/match_presentation.gd").WEATHER_NAMES: weather.add_item(title)
	weather.select(visual.weather_index)
	weather.item_selected.connect(func(i: int): visual.apply_weather(i))
	var stadium:=OptionButton.new(); col.add_child(stadium)
	for title in preload("res://front_end/ground_stadium.gd").LABELS: stadium.add_item(title)
	stadium.select(lab.stadium_tier)
	stadium.item_selected.connect(func(i: int): lab.set_stadium_tier(i))
	var grid:=GridContainer.new(); grid.columns=2; col.add_child(grid)
	for entry in [["Natural turf","grass_enabled"],["Near-camera tufts","blades_enabled"],["Dynamic lighting","light_enabled"],["Dynamic shadows","shadows_enabled"],["Living pitch / FX","surface_enabled"],["Living goal nets","goals_enabled"],["Rain particles","rain_enabled"]]:
		var check:=CheckButton.new(); check.text=str(entry[0]); check.button_pressed=bool(visual.get(str(entry[1]))); grid.add_child(check)
		var key: String=str(entry[1])
		check.toggled.connect(func(value: bool): visual.set(key,value); visual.refresh())
	var living_row:=HBoxContainer.new(); col.add_child(living_row)
	var officials:=CheckButton.new(); officials.text="Officials"; officials.button_pressed=lab.officials_enabled; living_row.add_child(officials)
	officials.toggled.connect(func(v: bool): lab.officials_enabled=v)
	UI.button(living_row,"CONTROL LAB",func():
		_close_presentation()
		_open_control_lab())
	UI.button(living_row,"CAMERA LAB",func():
		_close_presentation()
		_open_camera_lab())
	UI.button(living_row,"SOUND LAB",func():
		_close_presentation()
		if is_instance_valid(lab.living_sound): lab.living_sound.open_lab(touch_overlay))
	UI.button(col,"EXPERIENCE / MATCH TIME",func():
		_close_presentation()
		_open_feel_lab())
	UI.button(col,"FLUID LAB",func():
		_close_presentation()
		_open_fluid_lab())
	UI.button(col,"DEFENSE LAB",func():
		_close_presentation()
		_open_defense_lab())
	UI.button(col,"HUMAN ANIMATION LAB",func():
		_close_presentation()
		_open_animation_lab())
	var iq_row:=HBoxContainer.new(); col.add_child(iq_row)
	for item in [["Football IQ feedback","feedback_enabled"],["Opportunity pulse","pulse_enabled"]]:
		var iq_check:=CheckButton.new()
		var prop: String=str(item[1])
		iq_check.text=str(item[0])
		iq_check.button_pressed=bool(lab.football_iq.get(prop))
		iq_row.add_child(iq_check)
		iq_check.toggled.connect(func(v: bool): lab.football_iq.set(prop,v))
	var detail_row:=HBoxContainer.new(); col.add_child(detail_row)
	UI.label(detail_row,"Turf detail",14,Color("dbe6ec"))
	var detail:=OptionButton.new(); detail_row.add_child(detail)
	for label in ["ORIGINAL","BALANCED","SMOOTH"]: detail.add_item(label)
	detail.select(visual.turf_smoothing)
	detail.item_selected.connect(func(i: int): visual.set_turf_smoothing(i))
	if is_instance_valid(touch_overlay):
		_add_hud_slider(col,"Joystick size",100.0,210.0,touch_overlay.stick_size_percent,func(v: float): touch_overlay.stick_size_percent=v)
		_add_hud_slider(col,"Joystick height",24.0,52.0,touch_overlay.stick_height_percent,func(v: float): touch_overlay.stick_height_percent=v)
	presentation_fps=UI.label(col,"",14,Color("91a8ad"))
	var note:=UI.label(col,"Visual only. Native physics unchanged. 2D uses lightweight shading and textures; near-camera blades only in close 3D.",12,Color("91a8ad")); note.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	presentation_dialog.confirmed.connect(_close_presentation)
	presentation_dialog.canceled.connect(_close_presentation)
	presentation_dialog.popup_centered()

func _add_hud_slider(parent: Control,title: String,lo: float,hi: float,value: float,apply: Callable) -> void:
	var row:=HBoxContainer.new(); parent.add_child(row)
	var label:=UI.label(row,title,14,Color("dbe6ec")); label.custom_minimum_size.x=150.0
	var slider:=HSlider.new(); slider.min_value=lo; slider.max_value=hi; slider.step=1.0; slider.value=value
	slider.size_flags_horizontal=Control.SIZE_EXPAND_FILL; row.add_child(slider)
	var number:=UI.label(row,"%d%%" % roundi(value),14,Color("91a8ad")); number.custom_minimum_size.x=60.0
	slider.value_changed.connect(func(v: float):
		apply.call(v)
		number.text="%d%%" % roundi(v))

func _close_presentation() -> void:
	if is_instance_valid(touch_overlay):
		touch_overlay._clear_input(); touch_overlay.suspended=false
	if is_instance_valid(presentation_dialog): presentation_dialog.queue_free()
	presentation_dialog=null; presentation_fps=null


var control_dialog: AcceptDialog
func _open_control_lab() -> void:
	if is_instance_valid(control_dialog) or not is_instance_valid(touch_overlay): return
	touch_overlay.suspended=true
	touch_overlay._clear_input()
	control_dialog=AcceptDialog.new()
	control_dialog.title="FOOTBALLER CONTROL / INPUT LAB"
	control_dialog.ok_button_text="BACK TO MATCH"
	add_child(control_dialog)
	var col:=VBoxContainer.new()
	col.custom_minimum_size=Vector2(550,250)
	control_dialog.add_child(col)
	_add_hud_slider(col,"Sensitivity",60.0,160.0,touch_overlay.input_sensitivity,func(v: float): touch_overlay.input_sensitivity=v)
	_add_hud_slider(col,"Dead zone",0.0,20.0,touch_overlay.input_deadzone,func(v: float): touch_overlay.input_deadzone=v)
	_add_hud_slider(col,"Response curve",60.0,180.0,touch_overlay.input_curve,func(v: float): touch_overlay.input_curve=v)
	var interval:=OptionButton.new()
	col.add_child(interval)
	for ms in [16,20,25,33]: interval.add_item("Input interval: %d ms" % ms,ms)
	for i in range(interval.item_count):
		if interval.get_item_id(i)==roundi(touch_overlay.input_interval): interval.select(i)
	interval.item_selected.connect(func(i: int): touch_overlay.input_interval=float(interval.get_item_id(i)))
	UI.label(col,touch_overlay.ack_readout,14,Color("91a8ad"))
	var note:=UI.label(col,"ACK includes snapshot return delay; not kick/contact latency. Lower curve = stronger small deflection. Runtime settings only.",12,Color("91a8ad"))
	note.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	UI.button(col,"RESET",func():
		touch_overlay._reset_control_profile()
		_close_control_lab()
		_open_control_lab())
	control_dialog.confirmed.connect(_close_control_lab)
	control_dialog.canceled.connect(_close_control_lab)
	control_dialog.popup_centered()

func _close_control_lab() -> void:
	if is_instance_valid(touch_overlay):
		touch_overlay._clear_input()
		touch_overlay.suspended=false
	if is_instance_valid(control_dialog): control_dialog.queue_free()
	control_dialog=null

var feel_dialog: AcceptDialog
var feel_readout: Label
func _open_feel_lab() -> void:
	if is_instance_valid(feel_dialog): return
	var driver := get_node_or_null("/root/NativeMatch")
	if driver==null: return
	if is_instance_valid(touch_overlay):
		touch_overlay.suspended=true
		touch_overlay._clear_input()
	feel_dialog=AcceptDialog.new()
	feel_dialog.title="FEEL OF FOOTBALL / EXPERIENCE + GAMEPLAY"
	feel_dialog.ok_button_text="BACK TO MATCH"
	add_child(feel_dialog)
	var col:=VBoxContainer.new()
	col.custom_minimum_size=Vector2(550,220)
	feel_dialog.add_child(col)
	UI.label(col,"Full match duration (before kickoff)",16,Color("dbe6ec"))
	var duration:=OptionButton.new()
	for minutes in [4,6,8]: duration.add_item("%d minutes" % minutes,minutes)
	duration.select(maxi(0,duration.get_item_index(driver.feel_match_minutes)))
	duration.disabled=driver.attempted or driver.busy
	col.add_child(duration)
	duration.item_selected.connect(func(i: int): driver.feel_match_minutes=duration.get_item_id(i))
	var fast:=CheckButton.new()
	fast.text="Fast local input (file fallback retained)"
	fast.button_pressed=driver.feel_fast_input
	fast.disabled=driver.attempted or driver.busy
	col.add_child(fast)
	fast.toggled.connect(func(v: bool): driver.feel_fast_input=v)
	var gameplay:=CheckButton.new()
	gameplay.text="Feel II / Gameplay (Evolution)"
	gameplay.button_pressed=driver.feel_gameplay_enabled
	col.add_child(gameplay)
	gameplay.toggled.connect(func(v: bool): driver.set_feel_gameplay_enabled(v))
	feel_readout=UI.label(col,"",14,Color("91a8ad"))
	var note:=UI.label(col,"90-minute clock; simulation speed unchanged. Stoppages add real time. Restart Godot to change the next session.",13,Color("91a8ad"))
	note.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	feel_dialog.confirmed.connect(_close_feel_lab)
	feel_dialog.canceled.connect(_close_feel_lab)
	feel_dialog.popup_centered()

func _close_feel_lab() -> void:
	if is_instance_valid(touch_overlay):
		touch_overlay._clear_input()
		touch_overlay.suspended=false
	if is_instance_valid(feel_dialog): feel_dialog.queue_free()
	feel_dialog=null
	feel_readout=null

func _add_feel_angle(parent: Control,title: String,lo: float,hi: float,value: float,apply: Callable) -> void:
	var row:=HBoxContainer.new()
	parent.add_child(row)
	var label:=UI.label(row,title,14,Color("dbe6ec"))
	label.custom_minimum_size.x=150
	var slider:=HSlider.new()
	slider.min_value=lo
	slider.max_value=hi
	slider.step=1
	slider.value=value
	slider.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	row.add_child(slider)
	var number:=UI.label(row,"%.0f deg" % value,14,Color("91a8ad"))
	number.custom_minimum_size.x=65
	slider.value_changed.connect(func(v: float):
		apply.call(v)
		number.text="%.0f deg" % v)

var camera_dialog: AcceptDialog
var camera_readout: Label
func _open_camera_lab() -> void:
	if is_instance_valid(camera_dialog) or not is_instance_valid(lab): return
	if is_instance_valid(touch_overlay):
		touch_overlay.suspended=true
		touch_overlay._clear_input()
	camera_dialog=AcceptDialog.new()
	camera_dialog.title="BROADCAST CAMERA 2.0 LAB"
	camera_dialog.ok_button_text="BACK TO MATCH"
	add_child(camera_dialog)
	var col:=VBoxContainer.new()
	col.custom_minimum_size=Vector2(560,345)
	camera_dialog.add_child(col)
	var check:=CheckButton.new()
	check.text="Adaptive camera (3D CLIPS / 3D POSE)"
	check.button_pressed=lab.camera_mode==lab.CAMERA_ADAPTIVE and lab.visual_style<0
	check.disabled=lab.visual_style>=0
	col.add_child(check)
	check.toggled.connect(func(v: bool): lab.set_adaptive_camera(v))
	var profile:=CheckButton.new()
	profile.text="Broadcast 2.0 (off = previous adaptive camera)"
	profile.button_pressed=lab.adaptive_camera.broadcast
	col.add_child(profile)
	profile.toggled.connect(func(v: bool): lab.adaptive_camera.broadcast=v; lab.adaptive_camera.reset())
	_add_feel_angle(col,"Elevation",15,40,lab.adaptive_camera.elevation,func(v: float): lab.adaptive_camera.elevation=v)
	_add_feel_angle(col,"Dynamic yaw",0,25,lab.adaptive_camera.yaw_range,func(v: float): lab.adaptive_camera.yaw_range=v)
	_add_feel_angle(col,"Field of view",35,60,lab.adaptive_camera.fov_degrees,func(v: float): lab.adaptive_camera.fov_degrees=v)
	_add_hud_slider(col,"Framing distance",75.0,140.0,lab.adaptive_camera.reach,func(v: float): lab.adaptive_camera.reach=v)
	_add_hud_slider(col,"Camera response",50.0,160.0,lab.adaptive_camera.response,func(v: float): lab.adaptive_camera.response=v)
	_add_hud_slider(col,"Run anticipation",0.0,150.0,lab.adaptive_camera.lead,func(v: float): lab.adaptive_camera.lead=v)
	var status_check:=CheckButton.new()
	status_check.text="Show live camera mode"
	status_check.button_pressed=lab.adaptive_camera.show_status
	col.add_child(status_check)
	status_check.toggled.connect(func(v: bool): lab.adaptive_camera.show_status=v)
	camera_readout=UI.label(col,"",14,Color("91a8ad"))
	var note:=UI.label(col,"Broadcast angle and look-ahead. Aiming holds framing unless a safety zoom-out is required. Original views remain available.",12,Color("91a8ad"))
	note.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	UI.button(col,"RESET CAMERA SETTINGS",func():
		lab.adaptive_camera.defaults()
		_close_camera_lab()
		_open_camera_lab())
	camera_dialog.confirmed.connect(_close_camera_lab)
	camera_dialog.canceled.connect(_close_camera_lab)
	camera_dialog.popup_centered()

func _close_camera_lab() -> void:
	if is_instance_valid(touch_overlay):
		touch_overlay._clear_input()
		touch_overlay.suspended=false
	if is_instance_valid(camera_dialog): camera_dialog.queue_free()
	camera_dialog=null
	camera_readout=null


var animation_dialog: AcceptDialog
var animation_readout: Label
func _open_animation_lab() -> void:
	if is_instance_valid(animation_dialog) or not is_instance_valid(lab): return
	if is_instance_valid(touch_overlay):
		touch_overlay.suspended=true
		touch_overlay._clear_input()
	animation_dialog=AcceptDialog.new()
	animation_dialog.title="FOOTBALLER / HUMAN ANIMATION LAB"
	animation_dialog.ok_button_text="BACK TO MATCH"
	add_child(animation_dialog)
	var col:=VBoxContainer.new()
	col.custom_minimum_size=Vector2(550,300)
	animation_dialog.add_child(col)
	var layer=lab.human_animation
	var check:=CheckButton.new()
	check.text="Human layer (off = ORIGINAL / A-B test)"
	check.button_pressed=layer.enabled
	col.add_child(check)
	check.toggled.connect(func(v: bool):
		layer.enabled=v
		layer.reset())
	_add_hud_slider(col,"Body lean",0.0,100.0,layer.lean,func(v: float): layer.lean=v)
	_add_hud_slider(col,"Shoulder rotation",0.0,100.0,layer.shoulders,func(v: float): layer.shoulders=v)
	_add_hud_slider(col,"Head anticipation",0.0,100.0,layer.head,func(v: float): layer.head=v)
	_add_hud_slider(col,"Weight cue",0.0,100.0,layer.weight,func(v: float): layer.weight=v)
	_add_hud_slider(col,"Sprint posture",0.0,100.0,layer.sprint,func(v: float): layer.sprint=v)
	_add_hud_slider(col,"Visual response",0.0,100.0,layer.response,func(v: float): layer.response=v)
	animation_readout=UI.label(col,layer.status(),14,Color("91a8ad"))
	var note:=UI.label(col,"Career ST only. 3D CLIPS / 3D POSE. Upper body only; original feet, root, ball and actions. Resume match to test. Runtime settings.",12,Color("91a8ad"))
	note.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	UI.button(col,"RESET ANIMATION SETTINGS",func():
		layer.defaults()
		_close_animation_lab()
		_open_animation_lab())
	animation_dialog.confirmed.connect(_close_animation_lab)
	animation_dialog.canceled.connect(_close_animation_lab)
	animation_dialog.popup_centered()

func _close_animation_lab() -> void:
	if is_instance_valid(touch_overlay):
		touch_overlay._clear_input()
		touch_overlay.suspended=false
	if is_instance_valid(animation_dialog): animation_dialog.queue_free()
	animation_dialog=null
	animation_readout=null


# Experimental away-side containment, available during a live Evolution match.
var defense_dialog: AcceptDialog
var defense_readout: Label

func _refresh_defense_readout() -> void:
	var driver := get_node_or_null("/root/NativeMatch")
	if driver==null or not is_instance_valid(defense_readout): return
	var packet: Dictionary=driver.latest
	if not driver.busy or driver.ended:
		defense_readout.text="READY / applied when match starts"
	elif int(packet.get("defense_lab_v",0))!=1:
		defense_readout.text="WAITING FOR BUILD 17 ACK"
	elif not bool(driver.evolution_enabled) or int(driver.touch_mode)==0:
		defense_readout.text="INACTIVE / use EVOLUTION + PLAYER or TEAM"
	elif bool(packet.get("defense_lab_active",false))!=bool(driver.defense_lab_enabled) or packet.get("defense_lab_values",[])!=driver.defense_values:
		defense_readout.text="APPLYING SETTINGS..."
	else:
		defense_readout.text="NATIVE ACK / "+("ACTIVE" if driver.defense_lab_enabled else "OFF — BASELINE")

func _open_defense_lab() -> void:
	if is_instance_valid(defense_dialog): return
	var driver := get_node_or_null("/root/NativeMatch")
	if driver==null: return
	if is_instance_valid(touch_overlay):
		touch_overlay.suspended=true
		touch_overlay._clear_input()
	defense_dialog=AcceptDialog.new()
	defense_dialog.title="DEFENSIVE INTELLIGENCE / OPPONENT"
	defense_dialog.ok_button_text="BACK TO MATCH"
	add_child(defense_dialog)
	var col:=VBoxContainer.new()
	col.custom_minimum_size=Vector2(570,290)
	defense_dialog.add_child(col)
	var toggle:=CheckButton.new()
	toggle.text="DEFENSIVE LAB ON"
	toggle.button_pressed=bool(driver.defense_lab_enabled)
	col.add_child(toggle)
	toggle.toggled.connect(func(v: bool): driver.set_defense_lab_enabled(v))
	_add_defense_slider(col,driver,"Pressing intensity",0,35,100,"%")
	_add_defense_slider(col,driver,"Hunting radius",1,35,100,"%")
	_add_defense_slider(col,driver,"Secondary pressure",2,0,100,"%")
	_add_defense_slider(col,driver,"Containment distance",3,100,300," cm")
	defense_readout=UI.label(col,"",14,Color("91a8ad"))
	_refresh_defense_readout()
	var note:=UI.label(col,"Opponent only. Settled possession outside dangerous zones: primary defender contains; extra chasers fall back. No global speed, contact or difficulty changes. Loose balls and nearby tackles stay native.",12,Color("91a8ad"))
	note.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	UI.button(col,"RESET TEST DEFAULTS",func():
		driver.defense_values.assign([65,65,0,180])
		driver.set_defense_lab_enabled(true)
		_close_defense_lab()
		_open_defense_lab())
	defense_dialog.confirmed.connect(_close_defense_lab)
	defense_dialog.canceled.connect(_close_defense_lab)
	defense_dialog.popup_centered()

func _add_defense_slider(parent: Control,driver: Node,title: String,index: int,lo: int,hi: int,suffix: String) -> void:
	var row:=HBoxContainer.new()
	parent.add_child(row)
	var label:=UI.label(row,title,14,Color("dbe6ec"))
	label.custom_minimum_size.x=175.0
	var slider:=HSlider.new()
	slider.min_value=lo
	slider.max_value=hi
	slider.step=1 if index!=3 else 10
	slider.value=float(driver.defense_values[index])
	slider.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	row.add_child(slider)
	var number:=UI.label(row,str(roundi(slider.value))+suffix,14,Color("91a8ad"))
	number.custom_minimum_size.x=68.0
	slider.value_changed.connect(func(v: float):
		driver.set_defense_lab_value(index,roundi(v))
		number.text=str(roundi(v))+suffix)

func _close_defense_lab() -> void:
	if is_instance_valid(touch_overlay):
		touch_overlay._clear_input()
		touch_overlay.suspended=false
	if is_instance_valid(defense_dialog): defense_dialog.queue_free()
	defense_dialog=null
	defense_readout=null


# Native Fluid I / II / III: intent, animation flow and collective diagnostics.
var fluid_dialog: AcceptDialog
var fluid_readout: Label
var fluid_live: Label
var fluid_show_debug := false
var fluid_last := ""

func _refresh_fluid() -> void:
	var driver := get_node_or_null("/root/NativeMatch")
	if driver==null: return
	var packet: Dictionary=driver.latest
	var state := "READY / applies in Evolution Player or Team mode"
	if driver.busy and not driver.ended:
		if int(packet.get("fluid_v",0))!=1: state="WAITING FOR FLUID NATIVE BUILD"
		elif not driver.evolution_enabled or int(driver.touch_mode)==0: state="INACTIVE / select Evolution + Player or Team"
		elif packet.get("fluid_values",[])!=driver.fluid_values or bool(packet.get("fluid_active",false))!=bool(driver.fluid_enabled): state="APPLYING SETTINGS..."
		else: state="NATIVE ACK / "+("ON" if driver.fluid_enabled else "OFF — BASELINE")
		var target := int(packet.get("fluid_target",-2))
		if target!=-2:
			fluid_last="%s | %s | selector %.3f ms" % ["CROSS" if bool(packet.get("fluid_cross",false)) else "PASS",("#%d" % target) if target>=0 else "native fallback",float(packet.get("fluid_solver_us",0))/1000.0]
	var flow_state := "FLOW II / READY"
	if driver.busy and not driver.ended:
		if int(packet.get("fluid_flow_v",0))!=1: flow_state="FLOW II / NATIVE BUILD NOT ACKNOWLEDGED"
		elif not driver.evolution_enabled or int(driver.touch_mode)==0 or not driver.fluid_enabled: flow_state="FLOW II / INACTIVE"
		elif bool(packet.get("fluid_flow_active",false))!=bool(driver.fluid_flow_enabled): flow_state="FLOW II / APPLYING..."
		else: flow_state="FLOW II / %s | clips %d/%d | last select %.3f ms" % ["ON" if driver.fluid_flow_enabled else "OFF",int(packet.get("fluid_flow_selected",0)),int(packet.get("fluid_flow_attempts",0)),float(packet.get("fluid_flow_select_us",0))/1000.0]
	var collective_state := "COLLECTIVE III / READY"
	if driver.busy and not driver.ended:
		if int(packet.get("fluid_collective_v",0))!=1: collective_state="COLLECTIVE III / NATIVE BUILD NOT ACKNOWLEDGED"
		elif not driver.evolution_enabled or int(driver.touch_mode)==0 or not driver.fluid_enabled: collective_state="COLLECTIVE III / INACTIVE"
		elif bool(packet.get("fluid_collective_active",false))!=bool(driver.fluid_collective_enabled) or packet.get("fluid_collective_values",[])!=driver.fluid_collective_values: collective_state="COLLECTIVE III / APPLYING..."
		else:
			var roles: Array=packet.get("fluid_collective_ids",[])
			var role_text := "-- / -- / --"
			if roles.size()==3: role_text="%s / %s / %s" % [str(roles[0]) if int(roles[0])>=0 else "--",str(roles[1]) if int(roles[1])>=0 else "--",str(roles[2]) if int(roles[2])>=0 else "--"]
			collective_state="COLLECTIVE III / %s | A/B/Run: %s" % ["ON" if driver.fluid_collective_enabled else "OFF",role_text]
	if is_instance_valid(fluid_readout): fluid_readout.text=state+"\n"+fluid_last+"\n"+flow_state+"\n"+collective_state
	if is_instance_valid(fluid_live):
		fluid_live.visible=fluid_show_debug and driver.busy and not driver.ended
		fluid_live.text="FLUID / "+fluid_last+"\n"+flow_state+"\n"+collective_state

func _open_fluid_lab() -> void:
	if is_instance_valid(fluid_dialog): return
	var driver := get_node_or_null("/root/NativeMatch")
	if driver==null: return
	if is_instance_valid(touch_overlay):
		touch_overlay.suspended=true
		touch_overlay._clear_input()
	fluid_dialog=AcceptDialog.new()
	fluid_dialog.title="FLUID MECHANICS I / II / III"
	fluid_dialog.ok_button_text="BACK TO MATCH"
	add_child(fluid_dialog)
	var scroll:=ScrollContainer.new()
	scroll.custom_minimum_size=Vector2(650,400)
	scroll.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_DISABLED
	fluid_dialog.add_child(scroll)
	var col:=VBoxContainer.new()
	col.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	scroll.add_child(col)
	var toggle:=CheckButton.new()
	toggle.text="FLUID I ON"
	toggle.button_pressed=driver.fluid_enabled
	col.add_child(toggle)
	toggle.toggled.connect(func(v: bool): driver.set_fluid_enabled(v))
	var flow_toggle:=CheckButton.new()
	flow_toggle.text="FLUID II / ANIMATION FLOW"
	flow_toggle.button_pressed=driver.fluid_flow_enabled
	col.add_child(flow_toggle)
	flow_toggle.toggled.connect(func(v: bool): driver.set_fluid_flow_enabled(v))
	var collective_toggle:=CheckButton.new()
	collective_toggle.text="FLUID III / COLLECTIVE FOOTBALL"
	collective_toggle.button_pressed=driver.fluid_collective_enabled
	col.add_child(collective_toggle)
	collective_toggle.toggled.connect(func(v: bool): driver.set_fluid_collective_enabled(v))
	_add_fluid_slider(col,driver,"Support intelligence",0,0,100,5,"%",true)
	_add_fluid_slider(col,driver,"Off-ball runs",1,0,100,5,"%",true)
	_add_fluid_slider(col,driver,"Target assistance",0,0,100,5,"%")
	_add_fluid_slider(col,driver,"Intent cone",1,5,60,5," deg")
	_add_fluid_slider(col,driver,"Stale action window",2,150,700,50," ms")
	var debug:=CheckButton.new()
	debug.text="Live receiver / timing / support roles"
	debug.button_pressed=fluid_show_debug
	col.add_child(debug)
	debug.toggled.connect(func(v: bool): fluid_show_debug=v)
	fluid_readout=UI.label(col,"",14,Color("91a8ad"))
	_refresh_fluid()
	var note:=UI.label(col,"Fluid III: coordinated support roles A/B/Run in your team. Roles can be unassigned. Native tactics, offside and contact remain active. Timing is animation selection, not total latency.",12,Color("91a8ad"))
	note.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	UI.button(col,"RESET TEST DEFAULTS",func():
		driver.fluid_values.assign([75,25,350])
		driver.set_fluid_enabled(true)
		driver.set_fluid_flow_enabled(true)
		driver.fluid_collective_values.assign([65,55])
		driver.set_fluid_collective_enabled(true)
		_close_fluid_lab()
		_open_fluid_lab())
	fluid_dialog.confirmed.connect(_close_fluid_lab)
	fluid_dialog.canceled.connect(_close_fluid_lab)
	fluid_dialog.popup_centered()

func _add_fluid_slider(parent: Control,driver: Node,title: String,index: int,lo: int,hi: int,step: int,suffix: String,collective: bool = false) -> void:
	var row:=HBoxContainer.new()
	parent.add_child(row)
	var label:=UI.label(row,title,14,Color("dbe6ec"))
	label.custom_minimum_size.x=180.0
	var slider:=HSlider.new()
	slider.min_value=lo
	slider.max_value=hi
	slider.step=step
	slider.value=float(driver.fluid_collective_values[index] if collective else driver.fluid_values[index])
	slider.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	row.add_child(slider)
	var number:=UI.label(row,str(roundi(slider.value))+suffix,14,Color("91a8ad"))
	number.custom_minimum_size.x=80.0
	slider.value_changed.connect(func(v: float):
		if collective: driver.set_fluid_collective_value(index,roundi(v))
		else: driver.set_fluid_value(index,roundi(v))
		number.text=str(roundi(v))+suffix)

func _close_fluid_lab() -> void:
	if is_instance_valid(touch_overlay):
		touch_overlay._clear_input()
		touch_overlay.suspended=false
	if is_instance_valid(fluid_dialog): fluid_dialog.queue_free()
	fluid_dialog=null
	fluid_readout=null
