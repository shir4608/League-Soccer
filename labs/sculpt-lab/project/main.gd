extends Control
const Sculpt = preload("res://sculpt/editor.gd")
var sculpt=Sculpt.new()
const Gallery = preload("res://gallery.gd")
var gallery: Node3D
const PatchStore = preload("res://art_patch.gd")
const ORIGINAL = preload("res://assets/sculpt_body.glb")
const MOTIONS = [
    ["IDLE","movement/idle/000_idlelevel1"],
    ["JOG","ballcontrol/walk/000"],
    ["SPRINT","movement/sprint/000_idlelevel1"],
    ["PASS","pass/idle/000"],
    ["SHOT","shot/idle/020"]
]
var stage: Node3D
var actor: Node3D
var model: Node3D
var skeleton: Skeleton3D
var player: AnimationPlayer
var camera: Camera3D
var info: Label
var chooser: OptionButton
var shader: Shader
var surface_records: Array[Dictionary]=[]
var motion_names: PackedStringArray=[]
var motion_index: int=0
var style_index: int=0
var original_look: bool=true
var patch_store=PatchStore.new()
var art: Array=[]
var revision: int=0
var patch_panel: AcceptDialog
var patch_path: LineEdit
var patch_status: Label
var file_picker: FileDialog
var close_up: bool=false
var spin: bool=false
var yaw: float=0.0
var height: float=1.75
var ground_y: float=0.0
var center: Vector3=Vector3.ZERO
var shadow: MeshInstance3D
var ankle_l: int=-1
var ankle_r: int=-1
var neck: int=-1
var root_id: int=-1
var ready_ok: bool=false
var paused: bool=false
var speed: float=1.0

func _ready() -> void:
    layout_direction=Control.LAYOUT_DIRECTION_LTR
    reload_art()
    var margin:=MarginContainer.new()
    margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    for side in ["left","right","top","bottom"]:
        margin.add_theme_constant_override("margin_"+side,12)
    add_child(margin)
    var layout:=HBoxContainer.new()
    margin.add_child(layout)
    var col:=VBoxContainer.new()
    col.size_flags_horizontal=Control.SIZE_EXPAND_FILL
    layout.add_child(col)
    var title:=Label.new()
    title.text="HORIZON / SCULPT LAB 0.5.7"
    title.add_theme_font_size_override("font_size",22)
    col.add_child(title)
    var vb:=SubViewportContainer.new()
    vb.stretch=true
    vb.size_flags_vertical=Control.SIZE_EXPAND_FILL
    col.add_child(vb)
    var vp:=SubViewport.new()
    vp.own_world_3d=true
    vp.render_target_update_mode=SubViewport.UPDATE_ALWAYS
    vb.add_child(vp)
    stage=Node3D.new()
    vp.add_child(stage)
    var we:=WorldEnvironment.new()
    var env:=Environment.new()
    env.background_mode=Environment.BG_COLOR
    env.background_color=Color("#1a2931")
    env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color=Color("#c6d4df")
    env.ambient_light_energy=0.9
    we.environment=env
    stage.add_child(we)
    add_light(Vector3(-45,-35,0),Color("#fff1dc"),1.5)
    add_light(Vector3(-20,145,0),Color("#d6e7ff"),0.55)
    actor=Node3D.new()
    stage.add_child(actor)
    model=ORIGINAL.instantiate() as Node3D
    actor.add_child(model)
    scan(model)
    camera=Camera3D.new()
    camera.fov=36.0
    camera.near=0.015
    camera.far=300.0
    stage.add_child(camera)
    camera.current=true
    info=Label.new()
    info.add_theme_font_size_override("font_size",14)
    col.add_child(info)
    var row:=HBoxContainer.new()
    col.add_child(row)
    add_button(row,"ORIGINAL",func(): original_look=true; apply_look())
    add_button(row,"GREEN",func(): compare_style(0))
    add_button(row,"BLUE",func(): compare_style(1))
    add_button(row,"BURGUNDY",func(): compare_style(2))
    add_button(row,"FACE / FULL",func(): close_up=not close_up; update_camera(1.0))
    var row2:=HBoxContainer.new()
    col.add_child(row2)
    chooser=OptionButton.new()
    chooser.size_flags_horizontal=Control.SIZE_EXPAND_FILL
    chooser.fit_to_longest_item=false
    for entry in MOTIONS:
        chooser.add_item(entry[0])
    row2.add_child(chooser)
    chooser.item_selected.connect(play_motion)
    add_button(row2,"PAUSE / PLAY",toggle_pause)
    add_button(row2,"SPEED",cycle_speed)
    add_button(row2,"ORBIT",func(): spin=not spin)
    add_button(row2,"ROTATE",func(): yaw+=PI/4.0; update_camera(1.0))
    add_button(row2,"PATCH",show_patch)
    setup_patch_dialog()
    if skeleton==null or player==null:
        push_error("ORIGINAL_VALIDATION FAILED: missing embedded rig or animations")
        return
    for entry in MOTIONS:
        motion_names.append(resolve_clip(entry[1]))
    for name in motion_names:
        if name.is_empty():
            push_error("ORIGINAL_VALIDATION FAILED: missing original motion")
            return
    ankle_l=skeleton.find_bone("left_ankle")
    ankle_r=skeleton.find_bone("right_ankle")
    neck=skeleton.find_bone("neck")
    root_id=skeleton.find_bone("body")
    if mini(mini(ankle_l,ankle_r),mini(neck,root_id))<0:
        push_error("ORIGINAL_VALIDATION FAILED: missing pose anchors")
        return
    build_shader()
    prepare_surfaces(model)
    ready_ok=not surface_records.is_empty() and skeleton.get_bone_count()>=13
    if not ready_ok:
        push_error("ORIGINAL_VALIDATION FAILED: surfaces")
        return
    play_motion(0)
    player.advance(0.0)
    skeleton.force_update_all_bone_transforms()
    frame_idle()
    make_shadow()
    gallery=Gallery.new()
    stage.add_child(gallery)
    if not gallery.setup(skeleton,model,col):
        push_error("GALLERY_VALIDATION FAILED")
        ready_ok=false
        return
    apply_look()
    if not sculpt.setup(model,layout):
        push_error("SCULPT_UI_VALIDATION FAILED")
        ready_ok=false
        return
    update_camera(1.0)
    print("ORIGINAL_VALIDATION true bones=",skeleton.get_bone_count()," clips=",player.get_animation_list().size()," selected=",motion_names," surfaces=",surface_records.size()," height=",height," ground=",ground_y)
    if "--smoke" in OS.get_cmdline_user_args():
        for i in range(3):
            compare_style(i)
        for i in range(motion_names.size()):
            play_motion(i)
            player.advance(0.1)
            if player.assigned_animation!=motion_names[i]:
                push_error("MOTION_VALIDATION FAILED")
        play_motion(0)
        print("MOTION_VALIDATION true")
        if not sculpt.smoke():
            push_error("SCULPT_UI_VALIDATION FAILED: profile and A/B")
        else:
            print("SCULPT_SMOKE true")
    if "--capture" in OS.get_cmdline_user_args():
        close_up=true
        sculpt.compare=true
        sculpt.refresh()
        update_camera(1.0)
        await get_tree().create_timer(0.5).timeout
        await RenderingServer.frame_post_draw
        get_viewport().get_texture().get_image().save_png(ProjectSettings.globalize_path("res://").path_join("../sculpt-original.png"))
        sculpt.compare=false
        sculpt.refresh()
        await get_tree().create_timer(0.5).timeout
        await RenderingServer.frame_post_draw
        get_viewport().get_texture().get_image().save_png(ProjectSettings.globalize_path("res://").path_join("../sculpt-edited.png"))
        get_tree().quit()

func add_light(rot: Vector3,tint: Color,power: float) -> void:
    var light:=DirectionalLight3D.new()
    light.rotation_degrees=rot
    light.light_color=tint
    light.light_energy=power
    stage.add_child(light)

func add_button(row: HBoxContainer,label: String,callback: Callable) -> Button:
    var b:=Button.new()
    b.text=label
    b.custom_minimum_size.y=44
    b.size_flags_horizontal=Control.SIZE_EXPAND_FILL
    row.add_child(b)
    b.pressed.connect(callback)
    return b

func scan(n: Node) -> void:
    if n is Skeleton3D and skeleton==null:
        skeleton=n as Skeleton3D
    if n is AnimationPlayer and player==null:
        player=n as AnimationPlayer
    for child in n.get_children():
        scan(child)

func normalized_name(value: String) -> String:
    var regex:=RegEx.new()
    regex.compile("[^a-z0-9]")
    return regex.sub(value.to_lower(),"",true)

func resolve_clip(wanted: String) -> String:
    if player.has_animation(wanted):
        return wanted
    var key:=normalized_name(wanted)
    for name in player.get_animation_list():
        if normalized_name(name)==key:
            return name
    for name in player.get_animation_list():
        if normalized_name(name).ends_with(key):
            return name
    print("Missing clip ",wanted," available=",player.get_animation_list())
    return ""

func anchor(id: int) -> Vector3:
    return skeleton.global_transform*skeleton.get_bone_global_pose(id).origin

func frame_idle() -> void:
    var feet: Vector3=(anchor(ankle_l)+anchor(ankle_r))*0.5
    var top: Vector3=anchor(neck)
    # Use the actual original animated rig, not a raw bind-space AABB.
    height=clampf((top.y-feet.y)*1.31,1.3,2.3)
    ground_y=minf(anchor(ankle_l).y,anchor(ankle_r).y)-0.085
    center=Vector3(feet.x,ground_y+height*0.51,feet.z)
    print("IDLE_ANCHORS feet=",feet," neck=",top," height=",height)

func make_shadow() -> void:
    shadow=MeshInstance3D.new()
    var disk:=CylinderMesh.new()
    disk.top_radius=0.38
    disk.bottom_radius=0.38
    disk.height=0.008
    disk.radial_segments=32
    shadow.mesh=disk
    var mat:=StandardMaterial3D.new()
    mat.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
    mat.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
    mat.albedo_color=Color(0.015,0.025,0.03,0.36)
    shadow.material_override=mat
    shadow.scale=Vector3(1.1,1.0,0.72)
    stage.add_child(shadow)
    shadow.position=Vector3(center.x,ground_y,center.z)

func play_motion(index: int) -> void:
    if not ready_ok or index<0 or index>=motion_names.size():
        return
    motion_index=index
    chooser.select(index)
    var name: String=motion_names[index]
    var clip: Animation=player.get_animation(name)
    clip.loop_mode=Animation.LOOP_LINEAR
    player.speed_scale=speed
    player.play(name,0.15)
    paused=false
    refresh()

func toggle_pause() -> void:
    if not ready_ok:
        return
    if player.is_playing():
        player.pause()
        paused=true
    else:
        player.play()
        paused=false
    refresh()

func cycle_speed() -> void:
    if not ready_ok:
        return
    speed=0.5 if speed==1.0 else (0.25 if speed==0.5 else 1.0)
    player.speed_scale=speed
    refresh()

func build_shader() -> void:
    shader=Shader.new()
    shader.code="""shader_type spatial;
render_mode cull_disabled;
uniform sampler2D base_tex : source_color, filter_linear_mipmap, hint_default_white;
uniform vec4 base_color : source_color=vec4(1.0);
uniform vec4 kit_color : source_color=vec4(1.0);
uniform vec4 skin_tint : source_color=vec4(1.0);
uniform vec4 hair_tint : source_color=vec4(1.0);
uniform bool use_vertex=false;
uniform bool hair_surface=false;
uniform float cloth_roughness=0.8;
void fragment(){
    vec4 base=texture(base_tex,UV)*base_color;
    if(use_vertex){base*=COLOR;}
    float hi=max(max(base.r,base.g),base.b);
    float lo=min(min(base.r,base.g),base.b);
    float kit=smoothstep(0.50,0.80,lo)*(1.0-smoothstep(0.06,0.19,hi-lo));
    float skin=smoothstep(0.03,0.13,base.r-base.b)*smoothstep(0.0,0.05,base.r-base.g)*(1.0-smoothstep(0.28,0.45,base.r-base.b));
    vec3 c=mix(base.rgb,base.rgb*skin_tint.rgb,skin*0.65);
    c=mix(c,kit_color.rgb*hi,kit);
    if(hair_surface){c=base.rgb*hair_tint.rgb;}
    ALBEDO=c;
    ROUGHNESS=mix(0.75,cloth_roughness,kit);
}
"""
func prepare_surfaces(n: Node) -> void:
    if n is MeshInstance3D:
        var mesh_node:=n as MeshInstance3D
        if mesh_node.mesh!=null:
            mesh_node.extra_cull_margin=3.0
            for i in range(mesh_node.mesh.get_surface_count()):
                var original: Material=mesh_node.get_active_material(i)
                if not original is StandardMaterial3D:
                    continue
                var std:=original as StandardMaterial3D
                # Preserve alpha-cut or transparent original surfaces.
                if std.transparency!=BaseMaterial3D.TRANSPARENCY_DISABLED:
                    continue
                var sm:=ShaderMaterial.new()
                sm.shader=shader
                sm.set_shader_parameter("base_color",std.albedo_color)
                sm.set_shader_parameter("use_vertex",std.vertex_color_use_as_albedo)
                if std.albedo_texture!=null:
                    sm.set_shader_parameter("base_tex",std.albedo_texture)
                var key: String=(str(mesh_node.name)+" "+std.resource_name).to_lower()
                sm.set_shader_parameter("hair_surface","hair" in key)
                surface_records.append({"node":mesh_node,"surface":i,"original":original,"style":sm})
    for child in n.get_children():
        prepare_surfaces(child)

func reload_art() -> void:
    var record: Dictionary=patch_store.current()
    art=record.styles
    revision=int(record.revision)

func compare_style(index: int) -> void:
    style_index=index
    original_look=false
    apply_look()

func apply_look() -> void:
    var settings: Dictionary=art[style_index]
    for record in surface_records:
        var sm: ShaderMaterial=record.style
        sm.set_shader_parameter("kit_color",Color(settings.kit))
        sm.set_shader_parameter("skin_tint",Color(settings.skin))
        sm.set_shader_parameter("hair_tint",Color(settings.hair))
        sm.set_shader_parameter("cloth_roughness",float(settings.roughness))
        var mesh_node: MeshInstance3D=record.node
        mesh_node.set_surface_override_material(int(record.surface),record.original if original_look else sm)
    if gallery!=null:
        gallery.update_look()
    refresh()

func refresh() -> void:
    if info==null:
        return
    var label: String="UNMODIFIED ORIGINAL" if original_look else str(art[style_index].name)
    var motion: String=MOTIONS[motion_index][0]
    info.text="%s | %s | %.2fx%s | Original skeleton / Art r%d" % [label,motion,speed," PAUSED" if paused else "",revision]

func update_camera(weight: float) -> void:
    if not ready_ok:
        return
    var root: Vector3=anchor(root_id)
    var target:=Vector3(root.x,ground_y+height*0.51,root.z)
    if close_up:
        var head: Vector3=anchor(neck)
        target=head+Vector3(0,height*0.085,0)
    center=center.lerp(target,weight)
    var radius: float=height*0.45 if close_up else height*1.75
    var direction:=Vector3(sin(yaw)*cos(0.12),sin(0.12),cos(yaw)*cos(0.12))
    camera.position=center+direction*radius
    camera.look_at(center,Vector3.UP)
    if shadow!=null:
        shadow.position=Vector3(root.x,ground_y,root.z)

func _process(delta: float) -> void:
    if not ready_ok:
        return
    if spin:
        yaw+=delta*0.50
    update_camera(1.0-exp(-delta*12.0))

func capture() -> void:
    var out_dir: String=ProjectSettings.globalize_path("res://").path_join("..")
    for i in range(3):
        compare_style(i)
        play_motion(0)
        close_up=false
        await get_tree().create_timer(0.6).timeout
        await RenderingServer.frame_post_draw
        get_viewport().get_texture().get_image().save_png(out_dir.path_join("foundry-style-"+str(i+1)+"-body.png"))
        if i==0:
            get_viewport().get_texture().get_image().save_png(out_dir.path_join("foundry-rest.png"))
        close_up=true
        update_camera(1.0)
        await get_tree().create_timer(0.5).timeout
        await RenderingServer.frame_post_draw
        get_viewport().get_texture().get_image().save_png(out_dir.path_join("foundry-style-"+str(i+1)+"-face.png"))
    close_up=true
    for i in range(6):
        gallery.active=true
        gallery.index=i
        gallery.update_look()
        update_camera(1.0)
        await get_tree().create_timer(0.25).timeout
        await RenderingServer.frame_post_draw
        get_viewport().get_texture().get_image().save_png(out_dir.path_join("foundry-hair-"+str(i)+".png"))
    gallery.reset()
    compare_style(0)
    close_up=false
    play_motion(2)
    await get_tree().create_timer(0.6).timeout
    await RenderingServer.frame_post_draw
    get_viewport().get_texture().get_image().save_png(out_dir.path_join("foundry-motion.png"))
    get_tree().quit()

func setup_patch_dialog() -> void:
    patch_panel=AcceptDialog.new()
    patch_panel.title="PATCH MANAGER / ART DATA"
    patch_panel.ok_button_text="CLOSE"
    add_child(patch_panel)
    var content:=VBoxContainer.new()
    patch_panel.add_child(content)
    patch_status=Label.new()
    patch_status.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
    content.add_child(patch_status)
    patch_path=LineEdit.new()
    patch_path.placeholder_text="/storage/emulated/0/Download/patch.zip"
    content.add_child(patch_path)
    var row:=HBoxContainer.new()
    content.add_child(row)
    add_button(row,"SELECT ZIP",func(): file_picker.popup_centered_ratio(0.85))
    add_button(row,"INSTALL",install_art_patch)
    add_button(row,"ROLLBACK",rollback_art_patch)
    file_picker=FileDialog.new()
    file_picker.access=FileDialog.ACCESS_FILESYSTEM
    file_picker.file_mode=FileDialog.FILE_MODE_OPEN_FILE
    file_picker.add_filter("*.zip","Art patch ZIP")
    file_picker.use_native_dialog=true
    add_child(file_picker)
    file_picker.file_selected.connect(func(path: String): patch_path.text=path)

func show_patch() -> void:
    patch_status.text="Running 0.5.7 / Art revision "+str(revision)+"\nAppearance ZIP only. Backup before install. No executable scripts."
    patch_panel.popup_centered(Vector2i(650,220))

func install_art_patch() -> void:
    var result: String=patch_store.install(patch_path.text.strip_edges())
    reload_art()
    compare_style(style_index)
    patch_status.text=result+" / Active revision "+str(revision)

func rollback_art_patch() -> void:
    var result: String=patch_store.rollback()
    reload_art()
    compare_style(style_index)
    patch_status.text=result+" / Active revision "+str(revision)

