extends Control
const UI = preload("res://foundation_theme.gd")
var home: Control
var active: Control
func _ready() -> void:
	layout_direction = Control.LAYOUT_DIRECTION_LTR
	theme = UI.theme()
	var bg := ColorRect.new(); bg.color = Color("0c151d"); bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(bg); bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	home = Control.new(); add_child(home); home.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var col := UI.margin(home,24)
	var heading := HBoxContainer.new(); col.add_child(heading)
	var eyebrow := UI.label(heading,"H / FOUNDATION     •     01",15,Color("8dc5b7")); eyebrow.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	var old_career := UI.button(heading,"LEGACY CAREER LAB",func(): open_area("res://career_lab.gd")); old_career.size_flags_horizontal=Control.SIZE_SHRINK_END
	var collection := UI.button(heading,"IDENTITY COLLECTION",func(): open_area("res://dev/identity_collection_lab.gd")); collection.size_flags_horizontal=Control.SIZE_SHRINK_END
	var presence := UI.button(heading,"IDENTITY STUDIO",func(): open_area("res://front_end/identity_presence.gd")); presence.size_flags_horizontal=Control.SIZE_SHRINK_END
	var space := Control.new(); space.size_flags_vertical = Control.SIZE_EXPAND_FILL; col.add_child(space)
	var title_row := HBoxContainer.new(); col.add_child(title_row)
	var title_label := UI.label(title_row,"HORIZON",52,Color("f0f5ef")); title_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var export_button := Button.new()
	export_button.text = "EXPORT DEV BUNDLE"
	export_button.custom_minimum_size = Vector2(248,48)
	export_button.size_flags_horizontal = Control.SIZE_SHRINK_END
	export_button.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	title_row.add_child(export_button)
	var exporter := preload("res://dev/developer_bundle.gd").new()
	add_child(exporter); exporter.setup(export_button)
	var board_gate := UI.button(title_row,"LIVING BOARD LAB",func(): open_area("res://living_board/board_lab.gd"))
	board_gate.custom_minimum_size=Vector2(210,48)
	board_gate.size_flags_horizontal=Control.SIZE_SHRINK_END
	board_gate.size_flags_vertical=Control.SIZE_SHRINK_CENTER
	UI.label(col,"THE FIRST FOUNDATION",17,Color("91a8ad"))
	var line := HSeparator.new(); col.add_child(line)
	var row := HBoxContainer.new(); row.add_theme_constant_override("separation",12); col.add_child(row)
	make_gate(row,"01 / FOOTBALL","GROUND","Match engine / Motion",func(): open_area("res://foundation_ground.gd"))
	make_gate(row,"02 / IDENTITY","NEW HORIZON","Identity / Clothing",func(): open_area("res://foundation_identity.gd"))
	make_gate(row,"03 / STADIUM","GRASS LAB","Turf / 3D grass",func(): open_area("res://grass_lab.gd"))
	make_gate(row,"04 / STADIUM","GOAL LAB","Net physics / Shots",func(): open_area("res://goal_lab.gd"))
	var row2 := HBoxContainer.new(); row2.add_theme_constant_override("separation",12); col.add_child(row2)
	make_gate(row2,"05 / STADIUM","PITCH LAB","Living surface / FX",func(): open_area("res://living_pitch_lab.gd"))
	make_gate(row2,"06 / STADIUM","LIGHT LAB","Lighting / Weather",func(): open_area("res://lighting_weather_lab.gd"))
	make_gate(row2,"07 / STADIUM","STADIUM LAB","Architecture / Living Crowd",func(): open_area("res://stadium_builder_lab.gd"))
	make_gate(row2,"08 / CAREER","BALANCE LAB","Career / Stress tests",func(): open_area("res://dev/career_balance_lab.gd"))
	var row3 := HBoxContainer.new(); row3.add_theme_constant_override("separation",12); col.add_child(row3)
	make_gate(row3,"09 / FRONT END","OPENING LAB","Live stadium / Main menu",func(): open_area("res://front_end/opening_lab.gd"))
	make_gate(row3,"10 / GAME","MAIN GAME","SOCCER.HYPE / Play",func(): open_area("res://front_end/main_game.gd"))
	make_gate(row3,"11 / HOME","HOME COMPOSITION","Daylight / Living Director",func(): open_area("res://front_end/home_composition.gd"))
	make_gate(row3,"12 / IDENTITY","MASTER CHARACTER","Look development / A-B",func(): open_area("res://dev/master_character_lab.gd"))
	var tail := Control.new(); tail.size_flags_vertical = Control.SIZE_EXPAND_FILL; col.add_child(tail)
func make_gate(row: HBoxContainer, kicker: String, name_text: String, sub: String, action: Callable) -> void:
	var b := UI.button(row,"",action); b.custom_minimum_size = Vector2(0,108)
	var m := MarginContainer.new(); b.add_child(m); m.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT); m.mouse_filter=Control.MOUSE_FILTER_IGNORE
	for s in ["left","right","top","bottom"]: m.add_theme_constant_override("margin_"+s,12)
	var v := VBoxContainer.new(); v.mouse_filter=Control.MOUSE_FILTER_IGNORE; m.add_child(v)
	for l in [UI.label(v,kicker,14,Color("8dc5b7")),UI.label(v,name_text,24),UI.label(v,sub,15,Color("9aafb5"))]: l.mouse_filter=Control.MOUSE_FILTER_IGNORE
func open_area(path: String, legacy: bool = false) -> void:
	if is_instance_valid(active): return
	var script := load(path) as Script
	if script == null or not script.can_instantiate(): return
	active = script.new() as Control
	home.hide(); set_patch_visible(legacy)
	add_child(active); active.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	if active.has_signal("back_requested"): active.connect("back_requested",close_area)
func close_area() -> void:
	if is_instance_valid(active):
		remove_child(active); active.queue_free(); active=null
	home.show(); set_patch_visible(true)
func set_patch_visible(value: bool) -> void:
	var pm := get_node_or_null("/root/SourcePatchManager") as CanvasLayer
	if pm != null: pm.visible=value
func open_legacy() -> void:
	open_area("res://main.gd",true)
	if is_instance_valid(active):
		var exit := Button.new(); exit.text="FOUNDATION"; exit.position=Vector2(12,0)
		active.add_child(exit); exit.z_index=50; exit.pressed.connect(close_area)
