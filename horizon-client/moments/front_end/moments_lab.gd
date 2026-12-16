extends AcceptDialog
## Original four scenario choices. No alternate match simulation.
signal moment_selected(id: int)
const TITLES := ["Great Chance","Counter Attack","Wing Attack","Breaking the Line"]
const DETAILS := ["One-on-one with the goalkeeper; a defender is closing from behind.","Three attackers against two retreating defenders.","Attack from the wing: cross, cut back or go for goal.","Pick a through ball between the defenders."]
var feedback: Label

func configure(requested: int, acknowledged: int, locked: bool, available: bool) -> void:
	title="HORIZON / MOMENTS LAB"
	ok_button_text="BACK"
	var col := VBoxContainer.new()
	col.custom_minimum_size=Vector2(730,380)
	col.add_theme_constant_override("separation",12)
	add_child(col)
	var intro := Label.new()
	intro.text="Play the opening of a real attacking situation using the existing engine."
	intro.add_theme_font_size_override("font_size",19)
	col.add_child(intro)
	var grid := GridContainer.new()
	grid.columns=2
	grid.size_flags_vertical=Control.SIZE_EXPAND_FILL
	grid.add_theme_constant_override("h_separation",12)
	grid.add_theme_constant_override("v_separation",12)
	col.add_child(grid)
	for i in range(4):
		var id := i+1
		var card := Button.new()
		card.text=TITLES[i]+"\n"+DETAILS[i]
		card.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
		card.custom_minimum_size=Vector2(350,105)
		card.size_flags_horizontal=Control.SIZE_EXPAND_FILL
		card.size_flags_vertical=Control.SIZE_EXPAND_FILL
		card.disabled=locked or not available
		card.pressed.connect(func(): moment_selected.emit(id))
		grid.add_child(card)
	var normal := Button.new()
	normal.text="START NORMAL MATCH"
	normal.disabled=locked or not available
	normal.pressed.connect(func(): moment_selected.emit(0))
	col.add_child(normal)
	feedback=Label.new()
	feedback.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	feedback.add_theme_color_override("font_color",Color("a5c9b9"))
	if not available:
		feedback.text="Native engine unavailable. Android arm64 and the matching engine are required."
	elif locked:
		feedback.text=("Loaded: "+TITLES[acknowledged-1]+". " if acknowledged>0 and acknowledged<=4 else ("Selected: "+TITLES[requested-1]+". " if requested>0 and requested<=4 else ""))+"Stop the match and fully reopen Godot to try another layout."
	else:
		feedback.text="Team control. Four starting layouts. Full football AI and physics."
	col.add_child(feedback)

func set_feedback(message: String) -> void:
	if is_instance_valid(feedback): feedback.text=message
