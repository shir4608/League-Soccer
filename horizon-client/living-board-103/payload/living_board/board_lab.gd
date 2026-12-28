extends Control
signal back_requested
const RULES=preload("res://living_board/board_rules.gd")
const UI=preload("res://foundation_theme.gd")
var rules=RULES.new()
var field:Control
var score_label:Label
var info:Label
var report:Label
var stats:Label
var moves_button:Button
var pass_button:Button
var shot_button:Button
var tackle_button:Button
var ai_button:Button
var mode_button:Button
var difficulty:OptionButton
var hero_mode:=true
var selected:=9
var action_mode:="move"
var seed_value:=20261228
var dice_history:Array[String]=[]

class Pitch extends Control:
	signal cell_selected(p:Vector2i)
	var lab:Control
	var scale_px:float=25
	var origin:Vector2
	func _ready()->void:
		mouse_filter=Control.MOUSE_FILTER_STOP
		resized.connect(queue_redraw)
	func center(p:Vector2i)->Vector2:
		return origin+Vector2(float(p.x)*1.5*scale_px,(float(p.y)+float(p.x&1)*0.5)*sqrt(3.0)*scale_px)
	func _draw()->void:
		if not is_instance_valid(lab):return
		scale_px=minf((size.x-30)/23.0,(size.y-30)/(9.5*sqrt(3.0)))
		if scale_px<=0:return
		origin=Vector2((size.x-21*scale_px)/2.0,(size.y-8.5*sqrt(3.0)*scale_px)/2.0)
		var r=lab.rules
		var can:Array=[]
		if not r.ended and r.side==0:can=r.legal(lab.selected)
		var goals:Dictionary={}
		for a in can:
			if lab.action_mode=="move" and a.kind=="move":goals[a.pos]=true
			if lab.action_mode=="pass" and a.kind=="pass":goals[r.players[a.target].pos]=true
		var left:=center(Vector2i(0,0)).x-scale_px
		var right:=center(Vector2i(14,0)).x+scale_px
		var top:=origin.y-scale_px
		var bottom:=origin.y+9.5*scale_px*sqrt(3.0)-scale_px*0.8
		draw_rect(Rect2(Vector2(left,top),Vector2(right-left,bottom-top)),Color("193d2c"))
		for y in r.H:
			for x in r.W:
				var p:=Vector2i(x,y)
				var xy:=center(p)
				var poly:=PackedVector2Array()
				for k in 6:
					poly.append(xy+Vector2.from_angle(float(k)*TAU/6)*scale_px*0.98)
				var fill:=Color("335c43") if x%2==0 else Color("2b503b")
				if goals.has(p):fill=Color("718b4c") if lab.action_mode=="move" else Color("447d82")
				draw_colored_polygon(poly,fill)
				poly.append(poly[0]);draw_polyline(poly,Color(0.75,0.90,0.78,0.15),1.0,true)
		var mid:Vector2=center(Vector2i(7,4))
		draw_line(Vector2(mid.x,top),Vector2(mid.x,bottom),Color("94bd9f"),1.3,true)
		draw_arc(mid,scale_px*2.1,0,TAU,48,Color("94bd9f"),1.3,true)
		for x in [left,right]:
			var sx:float=1 if x==left else -1
			draw_rect(Rect2(Vector2(x if sx>0 else x-3.2*scale_px,mid.y-2.6*scale_px),Vector2(3.2*scale_px,5.2*scale_px)),Color("94bd9f"),false,1.4)
			draw_line(Vector2(x,mid.y-scale_px),Vector2(x,mid.y+scale_px),Color("f1e9c5"),4.0,true)
		if lab.action_mode=="pass" and lab.selected==r.ball_owner:
			for a in can:
				if a.kind=="pass":
					var dest:Vector2i=r.players[a.target].pos
					var color:=Color("e2b46c") if r.pass_block(lab.selected,a.target)>0 else Color("a9e1be")
					draw_dashed_line(center(r.players[lab.selected].pos),center(dest),color,1.5,7,true)
		var font:=get_theme_default_font()
		for pl in r.players:
			var xy:=center(pl.pos)
			var radius:float=scale_px*0.69
			var color:=Color("dfb65b") if pl.id==9 else (Color("669ed5") if pl.team==0 else Color("c87568"))
			draw_circle(xy+Vector2(0,3),radius,Color(0,0,0,0.35))
			draw_circle(xy,radius,color)
			draw_arc(xy,radius,0,TAU,32,Color("fff1a4") if pl.id==lab.selected else Color("d4e2da"),3 if pl.id==lab.selected else 1,true)
			var text:=str(pl.id%11+1)
			var fs:=maxi(10,int(scale_px*0.63))
			draw_string(font,xy+Vector2(-font.get_string_size(text,HORIZONTAL_ALIGNMENT_LEFT,-1,fs).x/2,fs*0.33),text,HORIZONTAL_ALIGNMENT_LEFT,-1,fs,Color("12242a"))
			if pl.id==r.ball_owner:
				draw_circle(xy+Vector2(radius*0.85,radius*0.85),radius*0.43,Color.WHITE)
				draw_arc(xy+Vector2(radius*0.85,radius*0.85),radius*0.43,0,TAU,20,Color("16262b"),1.5,true)
	func _gui_input(event:InputEvent)->void:
		var point:Vector2
		if event is InputEventMouseButton and event.pressed and event.button_index==MOUSE_BUTTON_LEFT:point=event.position
		elif event is InputEventScreenTouch and event.pressed:point=event.position
		else:return
		var near:=Vector2i(-1,-1)
		var d:float=scale_px
		for y in 9:
			for x in 15:
				var p:=Vector2i(x,y)
				var n:=center(p).distance_to(point)
				if n<d:d=n;near=p
		if near.x>=0:cell_selected.emit(near);accept_event()

func _ready()->void:
	theme=UI.theme()
	var bg:=ColorRect.new();bg.color=Color("0c151d");add_child(bg);bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT);bg.mouse_filter=Control.MOUSE_FILTER_IGNORE
	var col:=UI.margin(self,10)
	col.add_theme_constant_override("separation",6)
	var head:=HBoxContainer.new();col.add_child(head)
	UI.button(head,"BACK",func():back_requested.emit()).size_flags_horizontal=Control.SIZE_SHRINK_BEGIN
	score_label=UI.label(head,"",24,Color("e5eee8"));score_label.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	mode_button=UI.button(head,"HERO MODE",_toggle_mode)
	difficulty=OptionButton.new();head.add_child(difficulty)
	for name_text in ["Academy","Club","Elite (heuristic)"]:difficulty.add_item(name_text)
	difficulty.select(1)
	UI.button(head,"NEW MATCH",_reset)
	var body:=HBoxContainer.new();col.add_child(body);body.size_flags_vertical=Control.SIZE_EXPAND_FILL
	field=Pitch.new();field.lab=self;body.add_child(field);field.size_flags_horizontal=Control.SIZE_EXPAND_FILL;field.cell_selected.connect(_select_cell)
	var sidebar:=VBoxContainer.new();body.add_child(sidebar);sidebar.custom_minimum_size.x=295;sidebar.add_theme_constant_override("separation",6)
	info=UI.label(sidebar,"",18,Color("e2c981"));info.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	stats=UI.label(sidebar,"",15);stats.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	moves_button=UI.button(sidebar,"MOVE / DRIBBLE",func():action_mode="move";_refresh())
	pass_button=UI.button(sidebar,"PASS",func():action_mode="pass";_refresh())
	shot_button=UI.button(sidebar,"SHOOT",func():_simple("shoot"))
	tackle_button=UI.button(sidebar,"TACKLE",func():_simple("tackle"))
	ai_button=UI.button(sidebar,"TEAM AI ACTION",_team_action)
	UI.button(sidebar,"HOLD POSITION",func():_simple("wait"))
	report=UI.label(col,"",15,Color("b2c8bd"));report.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;report.custom_minimum_size.y=55
	_reset()

func _reset()->void:
	seed_value+=1
	rules.reset(seed_value);selected=9;action_mode="move";dice_history.clear();_refresh()

func _toggle_mode()->void:
	hero_mode=not hero_mode
	selected=9;action_mode="move";_refresh()

func _has(kind:String)->bool:
	for a in rules.legal(selected):
		if a.kind==kind:return true
	return false

func _select_cell(p:Vector2i)->void:
	if rules.ended or rules.side!=0:return
	for a in rules.legal(selected):
		if action_mode=="move" and a.kind=="move" and a.pos==p:_execute(a);return
		if action_mode=="pass" and a.kind=="pass" and rules.players[a.target].pos==p:_execute(a);return
	var id:int=rules.at(p)
	if not hero_mode and id>=0 and id<11:selected=id;action_mode="move";_refresh()

func _simple(kind:String)->void:
	for a in rules.legal(selected):
		if a.kind==kind:_execute(a);return

func _team_action()->void:
	if rules.side!=0 or rules.ended:return
	var a:Dictionary=rules.choose_ai(difficulty.selected,-1,9 if hero_mode else -1)
	if not a.is_empty():_execute(a)

func _record_roll()->void:
	var result:String=rules.logs[-1]
	if not rules.dice.is_empty():result+="  |  dice "+str(rules.dice)
	dice_history.append(result)
	if dice_history.size()>3:dice_history.pop_front()

func _execute(a:Dictionary)->void:
	if not rules.perform(a):return
	_record_roll()
	# Every red decision uses the same legal-action and dice pipeline.
	while rules.side==1 and not rules.ended:
		var enemy:Dictionary=rules.choose_ai(difficulty.selected)
		if enemy.is_empty() or not rules.perform(enemy):break
		_record_roll()
	action_mode="move"
	_refresh()

func _refresh()->void:
	var pl:Dictionary=rules.players[selected]
	score_label.text="BLUE  %d : %d  RED   •   %02d / %02d"%[rules.score[0],rules.score[1],rules.turn,rules.MAX_TURNS]
	info.text="FULL TIME" if rules.ended else ("Your turn · Hero #10" if hero_mode else "Your turn · choose blue player")
	stats.text="#%d   Pace %d   Tech %d\nPower %d   Tackle %d\nBall: %s #%d"%[selected+1,pl.pace,pl.tech,pl.power,pl.tackle,"Blue" if rules.ball_owner<11 else "Red",rules.ball_owner%11+1]
	mode_button.text="HERO MODE" if hero_mode else "TEAM MODE"
	moves_button.disabled=not _has("move")
	pass_button.disabled=not _has("pass")
	shot_button.disabled=not _has("shoot")
	tackle_button.disabled=not _has("tackle")
	ai_button.disabled=rules.ended or rules.side!=0
	report.text="\n".join(dice_history) if not dice_history.is_empty() else "Choose a highlighted hex or let a teammate act. Amber pass lines cross an opponent."
	field.queue_redraw()
