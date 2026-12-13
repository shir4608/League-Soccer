extends Control
const MODEL = preload("res://assets/player_normalized.glb")
const PREVIEW = preload("res://assets/player_preview.glb")
const CLIPS = preload("res://assets/clips.glb")
const KIT_COLORS = [Color("#168451"),Color("#214c8d"),Color("#a92c3d"),Color("#ddd9d1")]
var stage: Node3D
var actor: Node3D
var model: Node3D
var preview: Node3D
var source: Node3D
var target_sk: Skeleton3D
var source_sk: Skeleton3D
var anim: AnimationPlayer
var cam: Camera3D
var info: Label
var clip_button: Button
var kit_materials: Array[StandardMaterial3D] = []
var pairs: Array[Vector2i] = []
var clips: PackedStringArray = []
var clip_index: int = -1
var kit_index: int = 0
var style_index: int = 0
var angle: float = 0.0
var spin: bool = true
var close_up: bool = false
var bounds: AABB
var loaded_ok: bool = false
var skin_materials: Array[StandardMaterial3D] = []
var skin_original: Array[Color] = []

func _ready() -> void:
    layout_direction=Control.LAYOUT_DIRECTION_LTR
    var margin := MarginContainer.new()
    margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    for side in ["left","right","top","bottom"]:
        margin.add_theme_constant_override("margin_"+side,12)
    add_child(margin)
    var col := VBoxContainer.new()
    margin.add_child(col)
    var title := Label.new()
    title.text="HORIZON / CHARACTER FOUNDRY 0.5.1"
    title.add_theme_font_size_override("font_size",22)
    col.add_child(title)
    var viewport_box := SubViewportContainer.new()
    viewport_box.stretch=true
    viewport_box.size_flags_vertical=Control.SIZE_EXPAND_FILL
    col.add_child(viewport_box)
    var viewport := SubViewport.new()
    viewport.own_world_3d=true
    viewport.render_target_update_mode=SubViewport.UPDATE_ALWAYS
    viewport_box.add_child(viewport)
    stage=Node3D.new()
    viewport.add_child(stage)
    var env := WorldEnvironment.new()
    env.environment=Environment.new()
    env.environment.background_mode=Environment.BG_COLOR
    env.environment.background_color=Color("#17242c")
    env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    env.environment.ambient_light_color=Color("#d8e7ff")
    env.environment.ambient_light_energy=0.65
    stage.add_child(env)
    add_light(Vector3(-3,4,4),Color("#fff0db"),2.1)
    add_light(Vector3(3,2,2),Color("#c6deff"),0.85)
    add_light(Vector3(0,3,-4),Color("#fff3df"),1.45)
    var floor_mesh := MeshInstance3D.new()
    var disk := CylinderMesh.new()
    disk.top_radius=1.2
    disk.bottom_radius=1.2
    disk.height=0.07
    floor_mesh.mesh=disk
    var floor_mat := StandardMaterial3D.new()
    floor_mat.albedo_color=Color("#293b42")
    floor_mat.roughness=0.9
    floor_mesh.material_override=floor_mat
    floor_mesh.position.y=-0.036
    stage.add_child(floor_mesh)
    actor=Node3D.new()
    stage.add_child(actor)
    model=MODEL.instantiate() as Node3D
    actor.add_child(model)
    model.visible=false
    preview=PREVIEW.instantiate() as Node3D
    actor.add_child(preview)
    source=CLIPS.instantiate() as Node3D
    source.visible=false
    stage.add_child(source)
    target_sk=find_skeleton(model)
    source_sk=find_skeleton(source)
    anim=find_anim(source)
    # The baked preview is already upright and centered in scene coordinates.
    # Never recenter the animated rig with raw bind-space mesh AABBs.
    bounds=measure(preview)
    if bounds.size.y>0.01:
        preview.position-=Vector3(bounds.get_center().x,bounds.position.y,bounds.get_center().z)
    print("RIG RAW BOUNDS (diagnostic only) ",measure(model))
    prepare_materials(model)
    prepare_materials(preview)
    set_kit(0)
    if source_sk!=null and target_sk!=null:
        for i in range(target_sk.get_bone_count()):
            var j: int=source_sk.find_bone(target_sk.get_bone_name(i))
            if j>=0:
                pairs.append(Vector2i(i,j))
    if anim!=null:
        clips=anim.get_animation_list()
        anim.stop()
    cam=Camera3D.new()
    cam.fov=35.0
    stage.add_child(cam)
    cam.current=true
    info=Label.new()
    info.add_theme_font_size_override("font_size",14)
    col.add_child(info)
    var controls := HBoxContainer.new()
    col.add_child(controls)
    add_button(controls,"ROTATE / HOLD",func(): spin=not spin)
    add_button(controls,"FACE / FULL",func(): close_up=not close_up)
    add_button(controls,"KIT COLOR",func(): set_kit((kit_index+1)%KIT_COLORS.size()))
    add_button(controls,"ART LOOK",cycle_style)
    clip_button=add_button(controls,"NEXT MOTION",next_motion)
    add_button(controls,"REST",rest_pose)
    loaded_ok=target_sk!=null and source_sk!=null and pairs.size()>=13 and not kit_materials.is_empty() and not clips.is_empty() and bounds.size.y>1.2 and bounds.size.y<2.5 and bounds.size.y>bounds.size.z
    if not loaded_ok:
        push_error("FOUNDRY VALIDATION FAILED: rig / kit / animations")
    print("FOUNDRY_VALIDATION ",loaded_ok," pairs=",pairs.size()," clips=",clips.size()," kit=",kit_materials.size()," bounds=",bounds)
    refresh()
    update_camera()
    if "--smoke" in OS.get_cmdline_user_args():
        next_motion()
    if "--capture" in OS.get_cmdline_user_args():
        spin=false
        actor.rotation.y=0.0
        await get_tree().create_timer(0.8).timeout
        await RenderingServer.frame_post_draw
        var out_dir: String=ProjectSettings.globalize_path("res://").path_join("..")
        get_viewport().get_texture().get_image().save_png(out_dir.path_join("foundry-rest.png"))
        close_up=true
        update_camera()
        await get_tree().create_timer(0.5).timeout
        await RenderingServer.frame_post_draw
        get_viewport().get_texture().get_image().save_png(out_dir.path_join("foundry-face.png"))
        close_up=false
        next_motion()
        await get_tree().create_timer(0.5).timeout
        await RenderingServer.frame_post_draw
        get_viewport().get_texture().get_image().save_png(out_dir.path_join("foundry-motion.png"))
        get_tree().quit()

func add_light(at: Vector3,tint: Color,power: float) -> void:
    var light := OmniLight3D.new()
    light.light_color=tint
    light.light_energy=power
    light.omni_range=10.0
    light.position=at
    stage.add_child(light)

func add_button(row: HBoxContainer,label: String,callback: Callable) -> Button:
    var b := Button.new()
    b.text=label
    b.custom_minimum_size.y=46
    b.size_flags_horizontal=Control.SIZE_EXPAND_FILL
    row.add_child(b)
    b.pressed.connect(callback)
    return b

func find_skeleton(n: Node) -> Skeleton3D:
    if n is Skeleton3D:
        return n as Skeleton3D
    for c in n.get_children():
        var result := find_skeleton(c)
        if result!=null:
            return result
    return null

func find_anim(n: Node) -> AnimationPlayer:
    if n is AnimationPlayer:
        return n as AnimationPlayer
    for c in n.get_children():
        var result := find_anim(c)
        if result!=null:
            return result
    return null

func measure(n: Node) -> AABB:
    var result := AABB()
    var found: bool=false
    if n is MeshInstance3D:
        var mesh_node := n as MeshInstance3D
        result=mesh_node.global_transform*mesh_node.get_aabb()
        found=true
    for c in n.get_children():
        var child_box := measure(c)
        if child_box.size.length_squared()>0.0:
            result=result.merge(child_box) if found else child_box
            found=true
    return result

func prepare_materials(n: Node) -> void:
    if n is MeshInstance3D:
        var m := n as MeshInstance3D
        m.extra_cull_margin=3.0
        for i in range(m.mesh.get_surface_count()):
            var old: Material=m.get_active_material(i)
            if not old is StandardMaterial3D:
                continue
            var mat := old.duplicate() as StandardMaterial3D
            var key: String=old.resource_name.to_lower()
            if key=="glove":
                mat.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
                mat.albedo_color=Color(1,1,1,0)
                mat.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
            elif key=="kit":
                kit_materials.append(mat)
                mat.vertex_color_use_as_albedo=true
                mat.albedo_color=Color.WHITE
                mat.roughness=0.8
            elif key=="skin":
                skin_materials.append(mat)
                skin_original.append(mat.albedo_color)
            elif key in ["hair","brows","lashes"]:
                mat.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
                mat.alpha_scissor_threshold=0.25 if key=="hair" else 0.45
                mat.cull_mode=BaseMaterial3D.CULL_DISABLED
            m.set_surface_override_material(i,mat)
    for c in n.get_children():
        prepare_materials(c)

func set_kit(index: int) -> void:
    kit_index=index
    var color: Color=KIT_COLORS[index]
    var img := Image.create(256,256,false,Image.FORMAT_RGBA8)
    img.fill(Color("#927265"))
    for y in range(256):
        var v: float=float(y)/256.0
        var base: Color=color
        if v>=0.397 and v<0.567:
            base=Color("#202a30")
        elif v>=0.567 and v<0.760:
            base=color.darkened(0.15)
        elif v>=0.760:
            base=Color("#927265")
        for x in range(256):
            var shade: float=0.97+0.03*cos(float(x)*PI/32.0) if v<0.397 else 1.0
            img.set_pixel(x,y,base*Color(shade,shade,shade,1))
    var tex := ImageTexture.create_from_image(img)
    for mat in kit_materials:
        mat.albedo_texture=tex
        mat.albedo_color=Color.WHITE

func cycle_style() -> void:
    style_index=(style_index+1)%2
    for i in range(skin_materials.size()):
        skin_materials[i].roughness=0.57 if style_index==0 else 0.82
        skin_materials[i].albedo_color=skin_original[i] if style_index==0 else skin_original[i]*Color(1.0,0.96,0.92)
        skin_materials[i].normal_enabled=style_index==0 and skin_materials[i].normal_texture!=null
    refresh()

func next_motion() -> void:
    if clips.is_empty() or anim==null:
        return
    clip_index=(clip_index+1)%clips.size()
    if clips[clip_index]=="RESET" and clips.size()>1:
        clip_index=(clip_index+1)%clips.size()
    model.visible=true
    preview.visible=false
    anim.play(clips[clip_index])
    refresh()

func rest_pose() -> void:
    clip_index=-1
    model.visible=false
    preview.visible=true
    if anim!=null:
        anim.stop()
    if target_sk!=null:
        target_sk.reset_bone_poses()
    refresh()

func refresh() -> void:
    if info!=null:
        var motion: String="BAKED REST" if clip_index<0 else "EXPERIMENTAL RIG: "+clips[clip_index]
        info.text="MAKEHUMAN BASE / %d mapped bones / %d clips / %s / %s" % [pairs.size(),clips.size(),motion,"NATURAL" if style_index==0 else "SOFT"]
        if not loaded_ok:
            info.text+=" / CHECK IMPORT"

func update_camera() -> void:
    var height: float=maxf(0.5,bounds.size.y)
    var aim: float=height*0.88 if close_up else height*0.51
    var radius: float=height*0.58 if close_up else height*2.05
    cam.position=Vector3(0,aim+height*0.04,radius)
    cam.look_at(Vector3(0,aim,0),Vector3.UP)

func _process(delta: float) -> void:
    if not loaded_ok:
        return
    if spin:
        angle+=delta*0.48
        actor.rotation.y=angle
    if clip_index>=0 and anim!=null:
        if not anim.is_playing():
            anim.play(clips[clip_index])
        for pair in pairs:
            var source_rest: Quaternion=source_sk.get_bone_rest(pair.y).basis.orthonormalized().get_rotation_quaternion()
            var target_rest: Quaternion=target_sk.get_bone_rest(pair.x).basis.orthonormalized().get_rotation_quaternion()
            var motion: Quaternion=source_rest.inverse()*source_sk.get_bone_pose_rotation(pair.y)
            target_sk.set_bone_pose_rotation(pair.x,(target_rest*motion).normalized())
    update_camera()
