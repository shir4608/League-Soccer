extends Control
const Opening=preload("res://front_end/opening_lab.gd")
const Home=preload("res://front_end/hero_home.gd")
const Appearance=preload("res://hero/appearance.gd")
const IdentityStudio=preload("res://hero/identity_studio.gd")
const Saves=preload("res://core/save_slots.gd")
var career_slot:=1
var career_identity:=0
var career_hair:=-1
var career_appearance:Dictionary={}
var identity_draft:Dictionary={}
var career_loaded:=false
var venue_select:OptionButton
var home_energy:=85
var identity_from_slot:=false
var live_screen:Control
const Lab=preload("res://hero/lab.gd")
const Gesture=preload("res://hero/gesture.gd")
const Catalog=preload("res://hero/scenario_catalog.gd")
const WorldLab=preload("res://world/world_lab.gd")
var world
const MatchLab=preload("res://match/match_lab.gd")
const Sim=preload("res://match/engine.gd")
const Moment=preload("res://match/moment.gd")
var match_options:={"country":[0,0],"ids":["",""],"slot":0,"home_style":-1,"away_style":-1,"rate":1,"energy":100,"seed":42}
const Season=preload("res://career/season.gd")
const CareerUI=preload("res://career/panel.gd")
const CareerWorld=preload("res://world/football_world.gd")
var life:Season
var section:="Club"
var match_run:Sim
var career_moment:=false
var work:=1
var shop_index:=0
var market:=0
var speed:=1
func career_page(key:String)->void:
	section=key
	_show("career")

func load_life()->void:
	if world==null:world=CareerWorld.new()
	life=Season.new(world,career_slot,career_appearance.name)
	work=1;shop_index=0;market=0

func enter_pitch()->void:
	if in_moment or life.game==null or life.game.pending.is_empty():return
	career_moment=true;in_moment=true
	lab.play_fixture(Moment.build(life.game))
	_show("lab")

var in_moment:=false
var continue_match:Button
var world_selection:={"country":0,"tier":0,"club":0,"player":0,"tab":0}
const AnimationLab=preload("res://hero/animation_lab.gd")
const MotionPreview=preload("res://hero/motion_preview.gd")
const Studio=preload("res://hero/scenario_studio.gd")
var studio_catalog=Catalog.new()
var studio_draft:Dictionary=Catalog.preset(0)
var studio_notice:=""
var motion_demo_kind:="RECEIVE"
var motion_demo_speed:=1.0
var motion_identity:=0
var host:Control
var lab:Node3D
var portrait:=false
var page:="opening"
var gesture:Control
var overlay:Control
var top:PanelContainer
var body:Control
var version_label:Label
var ui_theme:Theme
var stats:Label
var report:Label
const BG:=Color("#10241f")
const PANEL:=Color("#1b372f")
const LIGHT:=Color("#f5f1df")
const GOLD:=Color("#f1d996")
const MUTED:=Color("#b1c3ad")
const BURG:=Color("#6a3549")

func _ready()->void:
	layout_direction=Control.LAYOUT_DIRECTION_LTR
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter=Control.MOUSE_FILTER_IGNORE
	studio_catalog.load_saved()
	ui_theme=_theme()
	theme=ui_theme
	lab=Lab.new()
	add_child(lab)
	career_appearance=Appearance.read()
	career_identity=career_appearance.identity;career_hair=career_appearance.hair
	if career_identity!=0 or career_hair!=-1 or career_appearance.silk or career_appearance.cloth!=0 or career_appearance.hair_color!=-1:
		lab.select_career_player(career_identity,career_hair,career_appearance)
	gesture=Gesture.new()
	gesture.lab=lab
	add_child(gesture)
	gesture.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	overlay=Control.new()
	overlay.mouse_filter=Control.MOUSE_FILTER_IGNORE
	add_child(overlay)
	overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_show("opening")

func _style(col:Color,radius:int=11,edge:Color=Color.TRANSPARENT)->StyleBoxFlat:
	var b:=StyleBoxFlat.new()
	b.bg_color=col
	b.corner_radius_top_left=radius;b.corner_radius_top_right=radius
	b.corner_radius_bottom_left=radius;b.corner_radius_bottom_right=radius
	b.border_color=edge
	b.set_border_width_all(1 if edge.a>0.0 else 0)
	b.content_margin_left=16;b.content_margin_right=16
	b.content_margin_top=9;b.content_margin_bottom=9
	return b

func _theme()->Theme:
	var t:=Theme.new()
	t.default_font_size=22
	t.set_color("font_color","Label",LIGHT)
	t.set_color("font_color","Button",LIGHT)
	t.set_color("font_hover_color","Button",Color.WHITE)
	t.set_color("font_pressed_color","Button",BG)
	t.set_color("font_disabled_color","Button",Color("#889a8c"))
	t.set_stylebox("normal","Button",_style(Color("#29483d"),9,Color("#557663")))
	t.set_stylebox("hover","Button",_style(Color("#3a5d4d"),9,Color("#8ca78b")))
	t.set_stylebox("pressed","Button",_style(GOLD,9))
	t.set_stylebox("disabled","Button",_style(Color("#21312a"),9))
	t.set_stylebox("focus","Button",_style(Color.TRANSPARENT,9,GOLD))
	t.set_stylebox("panel","PanelContainer",_style(PANEL,14,Color("#5b7a64")))
	return t

func _label(text_value:String,size_value:int=22,col:Color=LIGHT)->Label:
	var l:=Label.new()
	l.text=text_value
	l.add_theme_font_size_override("font_size",size_value)
	l.add_theme_color_override("font_color",col)
	l.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	l.mouse_filter=Control.MOUSE_FILTER_IGNORE
	return l

func _button(parent:Control,title:String,callback:Callable,primary:bool=false)->Button:
	var b:=Button.new()
	b.text=title
	b.custom_minimum_size.y=50 if portrait else 46
	b.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	b.pressed.connect(callback)
	if primary:
		b.add_theme_stylebox_override("normal",_style(GOLD,10))
		b.add_theme_stylebox_override("hover",_style(Color("#fff0bd"),10))
		b.add_theme_color_override("font_color",BG)
		b.add_theme_color_override("font_hover_color",BG)
	parent.add_child(b)
	return b

func _v(parent:Control,gap:int=12)->VBoxContainer:
	var v:=VBoxContainer.new()
	v.add_theme_constant_override("separation",gap)
	v.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	parent.add_child(v)
	return v

func _h(parent:Control,gap:int=9)->HBoxContainer:
	var v:=HBoxContainer.new()
	v.add_theme_constant_override("separation",gap)
	v.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	parent.add_child(v)
	return v

func _card(parent:Control)->VBoxContainer:
	var panel:=PanelContainer.new()
	panel.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	parent.add_child(panel)
	return _v(panel,10)

func change_orientation(value:bool)->void:
	portrait=value
	if is_instance_valid(lab):
		var was_processing:=lab.is_processing()
		var was_physics:=lab.is_physics_processing()
		lab.set_orientation(value)
		# Reflow only the UI. Preserve the existing simulation pause state.
		_show(page)
		if page=="lab":
			lab.set_process(was_processing)
			lab.set_physics_process(was_physics)

func _show(destination:String)->void:
	if is_instance_valid(live_screen) and page=="home":
		home_energy=live_screen.home_preview_energy
	if destination=="home" and career_loaded and life!=null:
		if not life.available or life.d.club=="" or life.game!=null:
			section="Live" if life.game!=null else "Club"
			destination="career"
		else:home_energy=life.d.energy
	page=destination
	lab.director_buttons.clear()
	for child in overlay.get_children():
		overlay.remove_child(child)
		child.queue_free()
	live_screen=null
	lab.visible=destination not in ["opening","home","career","boot_cam","cinematic","material_lab","motion_atelier","football_mind","native_motion"]
	lab.art.visible=lab.visible
	lab.set_active(destination=="lab")
	gesture.visible=destination=="lab"
	if destination in ["cinematic","material_lab","motion_atelier"]:
		var studio=load("res://hero/motion_atelier_lab.gd" if destination=="motion_atelier" else "res://hero/cinematic_studio.gd").new()
		studio.name="CinematicStudio"
		overlay.add_child(studio)
		studio.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		studio.build(self)
		if destination=="material_lab":studio.open_material_lab()
		return
	if destination=="native_motion":
		var native_lab=load("res://hero/native_motion_lab.gd").new()
		native_lab.name="NativeMotionLab"
		overlay.add_child(native_lab)
		native_lab.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		native_lab.build(self)
		return
	if destination=="football_mind":
		var mind=load("res://hero/attack_mind_lab.gd").new()
		mind.name="FootballMind"
		overlay.add_child(mind)
		mind.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		mind.build(self)
		return
	if destination=="boot_cam":
		var boot=load("res://hero/boot_cam_lab.gd").new()
		boot.name="BootCamLab"
		overlay.add_child(boot)
		boot.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		boot.build(self)
		return
	if destination=="career":
		var panel:=CareerUI.new()
		panel.name="Career"
		overlay.add_child(panel)
		panel.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		panel.build(self)
		return
	if destination=="opening":
		var op:=Opening.new();op.portrait=portrait;op.is_main_game=true;op.stadium_tier=lab.stadium.tier
		live_screen=op;overlay.add_child(op);op.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		op.back_requested.connect(func():_show("labs"))
		op.patches_requested.connect(func():_show("patches"))
		op.stadium_requested.connect(_choose_venue)
		op.orientation_requested.connect(func(value:bool):host.set_orientation(value))
		op.career_requested.connect(_career_open)
		return
	if destination=="home":
		var home:=Home.new();home.portrait=portrait;home.identity=career_identity;home.hair_index=career_hair;home.home_preview_energy=home_energy;home.appearance=career_appearance.duplicate(true);home.composition_name=str(career_appearance.get("name","Player")).to_upper();home.stadium_tier=lab.stadium.tier
		if career_loaded and life!=null:home.season=life
		live_screen=home;overlay.add_child(home);home.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		home.back_requested.connect(func():_show("opening"))
		home.action_requested.connect(_home_action)
		home.stadium_requested.connect(_choose_venue)
		return
	var header:=PanelContainer.new()
	header.name="CompactHeader"
	var header_style:=_style(Color("#10251fe8"),0)
	header_style.content_margin_left=12;header_style.content_margin_right=12
	header_style.content_margin_top=5;header_style.content_margin_bottom=5
	header.add_theme_stylebox_override("panel",header_style)
	header.mouse_filter=Control.MOUSE_FILTER_IGNORE
	overlay.add_child(header)
	header.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	header.offset_bottom=98 if portrait else 60
	var hc:=_v(header,3)
	var hr:=_h(hc,8)
	var mark:=_label("HERO",25,GOLD)
	mark.autowrap_mode=TextServer.AUTOWRAP_OFF
	mark.custom_minimum_size.x=84
	hr.add_child(mark)
	version_label=_label("v"+PatchManager._version(),15,MUTED)
	version_label.autowrap_mode=TextServer.AUTOWRAP_OFF
	version_label.custom_minimum_size.x=98
	hr.add_child(version_label)
	venue_select=OptionButton.new()
	venue_select.name="StadiumTier"
	venue_select.custom_minimum_size=Vector2(184 if portrait else 192,42)
	venue_select.add_theme_font_size_override("font_size",17)
	for title in ["1 · ACADEMY","2 · LOCAL","3 · PRO","4 · ELITE"]:venue_select.add_item(title)
	venue_select.select(lab.stadium.tier-1)
	venue_select.item_selected.connect(func(i:int):_choose_venue(i+1))
	venue_select.disabled=in_moment
	hr.add_child(venue_select)
	var spacer:=Control.new()
	spacer.mouse_filter=Control.MOUSE_FILTER_IGNORE
	spacer.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	hr.add_child(spacer)
	var actions:=_h((hc as Control) if portrait else (hr as Control),5)
	actions.custom_minimum_size.x=0
	actions.size_flags_horizontal=Control.SIZE_SHRINK_END
	for spec in [["HOME",func():_show("home")],["LABS",func():_show("labs")],["LANDSCAPE" if portrait else "PORTRAIT",func():host.set_orientation(not portrait)],["PATCHES",func():_show("patches")]]:
		var title:String=spec[0]
		if in_moment and title in ["HOME","LABS","PATCHES"]:continue
		var nav:=_button(actions,title,spec[1],title=="PATCHES" and destination=="patches")
		nav.custom_minimum_size=Vector2(138 if portrait else (126 if title in ["PORTRAIT","LANDSCAPE"] else 104),42)
		nav.size_flags_horizontal=Control.SIZE_SHRINK_CENTER
		nav.add_theme_font_size_override("font_size",17 if portrait else 18)
		nav.clip_text=false
		nav.flat=false
	lab.preview_camera=destination=="art"
	lab.set_active(destination=="lab")
	gesture.visible=destination=="lab"
	lab._camera_fit()
	if destination=="lab":_lab_page();return
	var shade:=ColorRect.new()
	shade.color=Color("#0b201821") if destination=="art" else Color("#0b2018a5")
	shade.mouse_filter=Control.MOUSE_FILTER_IGNORE
	overlay.add_child(shade)
	overlay.move_child(shade,0)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	shade.offset_top=96 if portrait else 62
	var sc:=ScrollContainer.new()
	sc.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_DISABLED
	sc.mouse_filter=Control.MOUSE_FILTER_PASS
	overlay.add_child(sc)
	sc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	sc.offset_top=114 if portrait else 76
	sc.offset_left=18 if portrait else 32
	sc.offset_right=-18 if portrait else -32
	sc.offset_bottom=-18
	if destination=="art":
		if portrait:sc.offset_top=590
		else:sc.anchor_right=0.43;sc.offset_right=-8
	# A centered safe area; scrollable in portrait and for unusually small editor viewports.
	var margin:=MarginContainer.new()
	margin.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	sc.add_child(margin)
	var content:=_v(margin,14)
	if destination=="labs":_opening(content)
	elif destination=="patches":_patches(content)
	elif destination=="art":_art(content)
	elif destination=="assets":_assets(content)
	elif destination=="match":
		var panel:=MatchLab.new()
		panel.name="MatchLab"
		content.add_child(panel)
		panel.build(self)
	elif destination=="world":
		var browser:=WorldLab.new()
		browser.name="WorldLab"
		content.add_child(browser)
		browser.build(self)
	elif destination=="motion":_motion_page(content)
	elif destination=="identity":_identity_page(content)
	elif destination=="studio":
		var studio:=Studio.new()
		content.add_child(studio)
		studio.build(self)

func _career_open(slot:int)->void:
	life=null
	career_slot=slot
	var saved:=Saves.read(slot)
	if saved.status=="ready":
		career_appearance=Appearance.clean(saved.data.career.merged({"name":saved.data.meta.get("name","Player")},true))
		career_identity=career_appearance.identity
		career_hair=career_appearance.hair
		career_loaded=true
		load_life()
		lab.select_career_player(career_identity,career_hair,career_appearance)
		_show("home")
	else:
		career_loaded=false
		identity_draft=Appearance.clean({})
		identity_from_slot=true
		_show("identity")

func _home_action(action:String)->void:
	if career_loaded and life!=null:
		if not life.available:career_page("Club");return
		if life.d.retired:career_page("Record");return
		if action=="Post":
			var d:=life.d
			if d.energy<5:career_page("RECOVERY");return
			d.energy-=5
			var gain:=roundi((38+12*d.fame+15*d.gear[2])/(1.0+d.post_count*0.33))
			d.post_count+=1
			life.audience(gain)
			life.post(life.who,["Back on the grass.","One step closer.","Match week with the squad."][int(d.post_count-1)%3]+"   +%d followers"%gain)
			life.save()
			_show("home")
		elif action=="match":career_page("Season" if life.season_over() else "Match")
		else:career_page(action)
		return
	if action=="match":
		lab.set_mode("director");_show("lab")
	elif action=="TRAINING":
		lab.set_mode("shoot");_show("lab")

func _opening(content:VBoxContainer)->void:
	var layout:Container
	if portrait:layout=_v(content,14)
	else:layout=_h(content,20)
	var lead:=_card(layout)
	lead.add_child(_label("HERO",62 if portrait else 76,GOLD))
	lead.add_child(_label("Flick football engine",28))
	lead.add_child(_label("Independent match moments.\nOne simulation, two screen directions.",20,MUTED))
	var choice:=_h(lead)
	_button(choice,"PORTRAIT",func():host.set_orientation(true),portrait)
	_button(choice,"LANDSCAPE",func():host.set_orientation(false),not portrait)
	lead.add_child(_label("Active: "+("Portrait  •  9:16" if portrait else "Landscape  •  16:9"),18,MUTED))
	_button(lead,"SHOOTING LAB",func():lab.set_mode("shoot");_show("lab"),true)
	_button(lead,"COMBINATION LAB",func():lab.set_mode("combo");_show("lab"),true)
	_button(lead,"DEFENSE LAB",func():lab.set_mode("defense");_show("lab"),true)
	_button(lead,"AERIAL LAB",func():lab.set_mode("aerial");_show("lab"),true)
	_button(lead,"FINISHING LAB",func():lab.set_mode("finish");_show("lab"),true)
	_button(lead,"MOMENTS LAB",func():lab.set_mode("director");_show("lab"),true)
	_button(lead,"SCENARIO STUDIO",func():_show("studio"),true)
	var tools:=_card(layout)
	tools.add_child(_label("Development",24,GOLD))
	_button(tools,"MATCH LAB",func():_show("match"),true)
	_button(tools,"ANIMATION LAB",func():_show("motion"),true)
	_button(tools,"BOOT CAM LAB",func():_show("boot_cam"),true)
	_button(tools,"CINEMATIC STUDIO",func():_show("cinematic"),true)
	_button(tools,"MATERIAL LAB",func():_show("material_lab"),true)
	_button(tools,"MOTION & BOOT ATELIER",func():_show("motion_atelier"),true)
	_button(tools,"NATIVE MOTION LAB",func():_show("native_motion"),true)
	_button(tools,"FOOTBALL MIND",func():_show("football_mind"),true)
	_button(tools,"WORLD LAB",func():_show("world"),true)
	_button(tools,"IDENTITY STUDIO",func():identity_from_slot=false;identity_draft={};_show("identity"))
	_button(tools,"ART & CAMERA LAB",func():_show("art"))
	_button(tools,"SOUND LAB",func():lab.sound.open_lab(null))
	_button(tools,"PATCH MANAGER",func():_show("patches"))
	_button(tools,"ASSET MIGRATION",func():_show("assets"))
	tools.add_child(_label("Explore squads and tactics in World Lab. Match scenarios use HERO.",18,MUTED))

func _lab_page()->void:
	var p:=PanelContainer.new()
	p.add_theme_stylebox_override("panel",_style(Color("#10251fed"),12,Color("#5b7a64")))
	overlay.add_child(p)
	p.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	p.offset_left=12;p.offset_right=-12;p.offset_bottom=-12
	p.offset_top=(-264 if portrait else -218) if lab.mode=="director" else (-209 if portrait else (-169 if lab.mode=="aerial" else -120))
	var col:=_v(p,5)
	var top_row:Container=col
	if not portrait:top_row=_h(col,16)
	stats=_label("",18,GOLD)
	stats.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	top_row.add_child(stats)
	var msg:=_label("",19,LIGHT)
	msg.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	top_row.add_child(msg)
	if in_moment:
		p.offset_top=-186 if portrait else -116
		var choices:=_h(col,5)
		if lab.mode=="director":
			for action in ["PASS","LOFT","SHOT"]:
				var kind:String=action
				lab.director_buttons[kind]=_button(choices,kind,lab.set_director_action.bind(kind))
			lab._refresh_director_buttons()
		var guide:=_button(choices,"GUIDE ✓" if lab.guide_enabled else "GUIDE",func():return)
		guide.pressed.connect(func():
			lab.guide_enabled=not lab.guide_enabled
			guide.text="GUIDE ✓" if lab.guide_enabled else "GUIDE"
			gesture.cancel())
		continue_match=_button(choices,"CONTINUE",finish_moment,true)
		for btn in choices.get_children():btn.add_theme_font_size_override("font_size",16)
		continue_match.custom_minimum_size.x=122
		continue_match.disabled=lab.phase!="RESULT"
		lab.set_ui(msg,stats,gesture)
		update_moment()
		return
	var row:=_h(col,5)
	if lab.mode=="director" and not lab.studio_config.is_empty():
		_button(row,"EDIT SCENARIO",func():_show("studio"),true)
		_button(row,"MOMENTS LAB",func():lab.set_mode("director");_show("lab"))
	else:
		_button(row,"CROSSROADS" if lab.mode=="director" else "ONE TOUCH" if lab.mode=="finish" else ("CHIP" if lab.mode=="aerial" else ("LANE" if lab.mode=="defense" else ("ONE-TWO" if lab.mode=="combo" else "CENTRE"))),func():lab.reset(0);_show("lab"),lab.shot_index==0)
		_button(row,"COUNTER" if lab.mode=="director" else "VOLLEY" if lab.mode=="finish" else ("THROUGH LOB" if lab.mode=="aerial" else ("PRESS" if lab.mode=="defense" else ("LEAD PASS" if lab.mode=="combo" else "ANGLE"))),func():lab.reset(1);_show("lab"),lab.shot_index==1)
		_button(row,"CUTBACK" if lab.mode=="director" else "HEADER" if lab.mode=="finish" else ("CROSS" if lab.mode=="aerial" else ("BLOCK" if lab.mode=="defense" else ("CUTBACK" if lab.mode=="combo" else "DISTANCE"))),func():lab.reset(2);_show("lab"),lab.shot_index==2)
	if lab.mode=="aerial":
		var flight_button:=_button(row,"GROUND" if lab.aerial_ground else "LOFT",func():return)
		flight_button.pressed.connect(func():
			lab.set_aerial_ground(not lab.aerial_ground)
			flight_button.text="GROUND" if lab.aerial_ground else "LOFT")
		lab.aerial_mode_button=flight_button
		lab._refresh_aerial_button()
	if lab.mode=="director":
		var decision:=_h(col,5)
		lab.director_buttons={}
		for action in ["PASS","LOFT","SHOT"]:
			var kind:String=action
			var choice:=_button(decision,"SHOOT" if kind=="SHOT" else kind,func():lab.set_director_action(kind))
			lab.director_buttons[kind]=choice
		lab._refresh_director_buttons()
	var actions:=_h(col,5) if portrait or lab.mode in ["aerial","director"] else row
	_button(actions,"RESET",func():lab.reset(),true)
	var keeper_button:=_button(actions,"GK ON" if lab.keeper_enabled else "GK OFF",func():return)
	keeper_button.pressed.connect(func():
		lab.set_keeper_enabled(not lab.keeper_enabled)
		keeper_button.text="GK ON" if lab.keeper_enabled else "GK OFF")
	var guide_button:=_button(actions,"GUIDE ON" if lab.guide_enabled else "GUIDE OFF",func():return)
	guide_button.pressed.connect(func():
		lab.guide_enabled=not lab.guide_enabled
		guide_button.text="GUIDE ON" if lab.guide_enabled else "GUIDE OFF"
		gesture.cancel()
		if lab.accepts_input():lab.set_feedback(lab.instruction()))
	if lab.mode in ["defense","aerial","finish","director"]:
		var defense_button:=_button(actions,"DEF ON" if lab.defense_enabled else "DEF OFF",func():return)
		defense_button.pressed.connect(func():
			lab.set_defense_enabled(not lab.defense_enabled)
			defense_button.text="DEF ON" if lab.defense_enabled else "DEF OFF")
	_button(actions,"ART / CAM",func():_show("art"))
	lab.set_ui(msg,stats,gesture)
	if lab.phase=="RESULT":lab.set_feedback(lab.last_feedback)
	elif lab.phase!="READY":lab.set_feedback(lab.phase)

func _patches(content:VBoxContainer)->void:
	var card:=_card(content)
	card.add_child(_label("PATCH MANAGER",35,GOLD))
	card.add_child(_label("HERO source patches only",19,MUTED))
	var msg:=_label("",20,LIGHT)
	msg.custom_minimum_size.y=100
	card.add_child(msg)
	_button(card,"SELECT PATCH (.ZIP)",func():PatchManager.choose_file(),true)
	var install:=_button(card,"INSTALL PATCH",func():PatchManager._install())
	var restore:=_button(card,"RESTORE LAST BACKUP",func():PatchManager._restore())
	PatchManager.connect_page(msg,install,restore)
	_button(card,"BACK",func():_show("opening"))

func _weather_camera(panel:VBoxContainer)->void:
	panel.add_child(_label("TIME & WEATHER",20,GOLD))
	var presets:=OptionButton.new()
	presets.name="WeatherPreset"
	presets.custom_minimum_size.y=46
	for title in lab.Weather.TITLES:presets.add_item(title)
	presets.select(lab.weather.preset)
	panel.add_child(presets)
	var sliders:Dictionary={}
	for spec in [["rain","Rain"],["wind","Wind"],["flood","Floodlights"]]:
		var key:String=spec[0]
		sliders[key]=_art_slider(panel,spec[1]+" %",0,100,roundf(lab.weather.get(key)*100.0),func(v:float):
			lab.weather.set(key,v*0.01)
			lab._apply_palette())
		sliders[key].name=key
	presets.item_selected.connect(func(index:int):
		lab.set_weather(index)
		for field in sliders:
			var slider:HSlider=sliders[field]
			slider.set_value_no_signal(roundf(lab.weather.get(field)*100.0))
			var line:Label=slider.get_meta("caption")
			line.text=str(slider.get_meta("label"))+"  %d"%roundi(slider.value))
	var shadows:=CheckButton.new()
	shadows.text="Dynamic shadows"
	shadows.button_pressed=lab.weather.shadows
	panel.add_child(shadows)
	shadows.toggled.connect(func(value:bool):lab.weather.shadows=value;lab._apply_palette())
	var human:=CheckButton.new()
	human.name="HumanCamera"
	human.text="Human Camera"
	human.button_pressed=lab.operator.enabled
	panel.add_child(human)
	human.toggled.connect(func(value:bool):lab.operator.enabled=value;lab._camera_fit())
	panel.add_child(_label("The view locks while you draw a flick.",16,MUTED))
	_art_slider(panel,"Camera motion %",0,100,roundf(lab.operator.intensity*100),func(v:float):lab.operator.intensity=v*0.01;lab._camera_fit())
	_art_slider(panel,"Response %",0,100,roundf(lab.operator.response*100),func(v:float):lab.operator.response=v*0.01)
	var follow:=CheckButton.new()
	follow.text="Follow ball after shot"
	follow.button_pressed=lab.camera_follow
	panel.add_child(follow)
	follow.toggled.connect(func(v:bool):lab.camera_follow=v)

func _art(content:VBoxContainer)->void:
	var panel:=_card(content)
	panel.add_child(_label("ENVIRONMENT ART LAB",27,GOLD))
	var nav:=_h(panel,5)
	_button(nav,"BACK TO MATCH",func():_show("lab"),true)
	var save_button:=_button(nav,"SAVE LOOK",func():return)
	save_button.pressed.connect(func():
		save_button.text="SAVED" if lab.save_look()==OK else "SAVE FAILED")
	_weather_camera(panel)
	panel.add_child(_label("PITCH & PALETTE",20,GOLD))
	var preset:=OptionButton.new()
	for index in lab.Look.ORDER:preset.add_item(lab.Look.LABELS[index],index)
	preset.select(lab.Look.ORDER.find(lab.palette_index));panel.add_child(preset)
	preset.item_selected.connect(func(i:int):lab.set_palette(preset.get_item_id(i));_show("art"))
	_button(panel,"RESET PRESET",func():lab.set_palette(lab.palette_index);_show("art"))
	var colors:Dictionary=lab.Look.colors(lab.palette_index)
	if not colors.is_empty():
		var swatches:=_h(panel,4)
		for key in ["grass_dark","grass_mid","grass_light","line","stone","sky"]:
			var swatch:=ColorRect.new()
			swatch.color=Color(colors[key])
			swatch.custom_minimum_size=Vector2(28,26)
			swatch.size_flags_horizontal=Control.SIZE_EXPAND_FILL
			swatch.mouse_filter=Control.MOUSE_FILTER_IGNORE
			swatches.add_child(swatch)
		
	for i in range(5):
		_art_slider(panel,["Grass hue","Grass saturation","Grass brightness","Mow stripes","Paint variation"][i],lab.Look.LOW[i],lab.Look.HIGH[i],float(lab.palette_values[i]),func(v:float):lab.palette_values[i]=v;lab._apply_palette())
	_art_slider(panel,"Stadium paint",0,100,float(lab.look_state.stadium),func(v:float):lab.change_environment("stadium",v))
	_art_slider(panel,"Line visibility",55,100,float(lab.look_state.markings),func(v:float):lab.change_environment("markings",v))
	for key in ["sky","scenery"]:
		var toggle:=CheckButton.new()
		toggle.text="Illustrated sky" if key=="sky" else "Distant landscape (academy / local)"
		toggle.button_pressed=bool(lab.look_state[key]);toggle.disabled=colors.is_empty()
		panel.add_child(toggle)
		toggle.toggled.connect(func(on:bool):lab.change_environment(key,on))
	panel.add_child(_label("LIGHT & COLOR",20,GOLD))
	var keys:=["Sun energy","Ambient fill","Warmth","Sun elevation","Kit saturation","Kit brightness","Exposure","Contrast","Color saturation"]
	for i in range(5,14):
		_art_slider(panel,keys[i-5],lab.Look.LOW[i],lab.Look.HIGH[i],float(lab.palette_values[i]),func(v:float):lab.palette_values[i]=v;lab._apply_palette())
	panel.add_child(_label("PLAYER ART",20,GOLD))
	var style_choice:=OptionButton.new()
	for title in ["ORIGINAL","COMIC","PAINTED","ANIME","CEL STUDIO","MTOON","HAND INK","OIL PAINT","HYBRID"]:style_choice.add_item(title)
	style_choice.select(lab.style);panel.add_child(style_choice)
	style_choice.item_selected.connect(func(i:int):lab.set_style(i);_show("art"))
	for i in range(4):
		_art_slider(panel,["Strength","Ink","Palette","Texture"][i],0,100,float(lab.art_values[i]),func(v:float):lab.art_values[i]=v;lab._apply_art())
	panel.add_child(_label("Motion source",19,MUTED))
	var living:=CheckButton.new();living.text="Living Idle & reactions";living.button_pressed=lab.living_enabled;panel.add_child(living)
	living.toggled.connect(lab.set_living_enabled)
	var motion_row:=_h(panel)
	var motion_button:=_button(motion_row,"NATIVE DATA" if lab.native_motion_enabled else "PROCEDURAL",func():return,true)
	motion_button.disabled=lab.phase not in ["READY","RESULT"] or lab.transitioning
	motion_button.pressed.connect(func():
		lab.set_native_motion(not lab.native_motion_enabled)
		motion_button.text="NATIVE DATA" if lab.native_motion_enabled else "PROCEDURAL")
	_button(motion_row,"ANIMATION LAB",func():_show("motion"))
	panel.add_child(_label("Camera distance",19,MUTED))
	var z:=HSlider.new()
	z.min_value=0.72;z.max_value=1.45;z.step=0.01;z.value=lab.zoom
	z.custom_minimum_size.y=34
	panel.add_child(z)
	z.value_changed.connect(func(v:float):lab.zoom=v;lab._camera_fit())
	panel.add_child(_label("Camera angle / height",19,MUTED))
	var t:=HSlider.new()
	t.min_value=-2.1;t.max_value=5.0;t.step=0.1;t.value=lab.tilt
	t.custom_minimum_size.y=34
	panel.add_child(t)
	t.value_changed.connect(func(v:float):lab.tilt=v;lab._camera_fit())
	var stadium:=_h(panel)
	_button(stadium,"ACADEMY",func():_choose_venue(1))
	_button(stadium,"LOCAL",func():_choose_venue(2))
	var stadium2:=_h(panel)
	_button(stadium2,"PRO",func():_choose_venue(3))
	_button(stadium2,"ELITE",func():_choose_venue(4))
	_button(panel,"RETURN TO FLICK LAB",func():_show("lab"),true)

func _art_slider(parent:VBoxContainer,title:String,low:float,high:float,current:float,action:Callable)->HSlider:
	var caption:=_label(title+"  %d"%roundi(current),17,MUTED);parent.add_child(caption)
	var slider:=HSlider.new();slider.min_value=low;slider.max_value=high;slider.step=1;slider.value=current;slider.custom_minimum_size.y=32;parent.add_child(slider)
	slider.value_changed.connect(func(v:float):caption.text=title+"  %d"%roundi(v);action.call(v))
	slider.set_meta("caption",caption)
	slider.set_meta("label",title)
	return slider

func _identity_page(content:VBoxContainer)->void:
	if identity_draft.is_empty():identity_draft=career_appearance.duplicate(true)
	var editor:=IdentityStudio.new();editor.name="IdentityStudio"
	content.add_child(editor)
	editor.build(self)

func _choose_venue(tier:int)->void:
	lab.set_stadium(tier)
	Appearance.save_tier(tier)
	if is_instance_valid(venue_select):venue_select.select(lab.stadium.tier-1)

func commit_appearance(d:Dictionary)->Error:
	var value:=Appearance.clean(d)
	if value.name.is_empty():value.name="Player"
	if identity_from_slot or career_loaded:
		# Do not discard existing career progress when modifying appearance.
		var stored:=Saves.read(career_slot)
		var meta:Dictionary=stored.data.meta.duplicate(true) if stored.status=="ready" else {}
		var data:Dictionary=stored.data.career.duplicate(true) if stored.status=="ready" else {"prototype":true}
		meta["name"]=value.name
		data.merge(value,true)
		var e:=Saves.write(career_slot,meta,data)
		if e!=OK:return e
		career_loaded=true
		identity_from_slot=false
	var err:=Appearance.save(value)
	if err!=OK:return err
	career_appearance=value
	if career_loaded:load_life()
	career_identity=value.identity
	career_hair=value.hair
	lab.select_career_player(career_identity,career_hair,value)
	return OK

func _assets(content:VBoxContainer)->void:
	var panel:=_card(content)
	panel.add_child(_label("Horizon asset transfer",30,GOLD))
	var rows=[
		"ACTIVE  •  Six Wonderkids and seven Mint choices on the Horizon rig",
		"ACTIVE  •  586 original native animations + 21 original home mocap clips",
		"ACTIVE  •  Four original stadium layouts and living crowd",
		"ACTIVE  •  Original opening and Essential / Glass home",
		"ACTIVE  •  Art Lab in gameplay, home and opening",
		"ACTIVE  •  Match weather, floodlights, Human Camera and adjustable ready poses",
		"ACTIVE  •  HERO scenario and flick physics independent of Rhythm",
		"ACTIVE  •  World Lab · Horizon DNA, coaches and tactics with the New Glory club catalog",
		"PREVIEW  •  Career progression and Hype logic not coupled yet"
	]
	for s in rows:panel.add_child(_label(s,20,MUTED))
	_button(panel,"BACK",func():_show("opening"))

func _motion_page(content:VBoxContainer)->void:
	var editor:=AnimationLab.new()
	editor.name="AnimationLab"
	content.add_child(editor)
	editor.build(self)

func next_chance(to_end:bool=false)->void:
	if match_run==null or in_moment:return
	if to_end:match_run.simulate()
	else:
		while not match_run.finished and match_run.pending.is_empty():
			match_run.advance()
			if match_run.minute==45:break
	_show("match")

func sim_moment(token:int)->void:
	if not in_moment and match_run!=null and match_run.resolve(token):
		if match_run.minute==45:_show("match")
		else:next_chance()

func play_match_moment()->void:
	if in_moment or match_run==null or match_run.pending.is_empty():return
	in_moment=true
	lab.play_fixture(Moment.build(match_run))
	_show("lab")

func update_moment()->void:
	if not in_moment or lab.phase!="RESULT":return
	continue_match.disabled=false
	var outcome:String=lab.saved_result if lab.saved_result!="" else "OUT"
	if lab.last_feedback!=outcome:lab.set_feedback(outcome)
	lab._refresh_director_buttons()

func finish_moment()->void:
	if not in_moment or lab.phase!="RESULT":return
	var moment_report:={"result":lab.saved_result if lab.saved_result!="" else "OUT","branch":lab.director.actions.duplicate(true) if lab.mode=="director" else []}
	if career_moment:
		if not life.settle(lab.fixture.token,moment_report):return
		in_moment=false;career_moment=false
		lab.leave_fixture()
		career_page("Live")
		return
	if not match_run.resolve(lab.fixture.token,moment_report):return
	in_moment=false
	lab.leave_fixture()
	if match_run.minute==45:_show("match")
	else:next_chance()

func _process(dt:float)->void:
	if in_moment:update_moment()
	if page=="art" and is_instance_valid(lab):lab.process_art_preview(dt)
