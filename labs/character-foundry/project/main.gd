extends Control
const MODEL = preload("res://assets/player_normalized.glb")
const PREVIEW = preload("res://assets/player_preview.glb")
const CLIPS = preload("res://assets/clips.glb")
const PatchStore = preload("res://art_patch.gd")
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
var spin: bool = false
var patch_store=PatchStore.new()
var art: Array = []
var revision: int=0
var art_meshes: Array[Dictionary]=[]
var hair_materials: Array[StandardMaterial3D]=[]
var hair_original: Array[Color]=[]
var eye_materials: Array[StandardMaterial3D]=[]
var eye_original: Array[Color]=[]
var patch_panel: AcceptDialog
var patch_path: LineEdit
var patch_status: Label
var file_picker: FileDialog
var custom_kit: bool=false
var close_up: bool = false
var bounds: AABB
var loaded_ok: bool = false
var skin_materials: Array[StandardMaterial3D] = []
var skin_original: Array[Color] = []

func _ready() -> void:
    layout_direction=Control.LAYOUT_DIRECTION_LTR
    reload_art()
    var margin := MarginContainer.new()
    margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    for side in ["left","right","top","bottom"]:
        margin.add_theme_constant_override("margin_"+side,12)
    add_child(margin)
    var col := VBoxContainer.new()
    margin.add_child(col)
    var title := Label.new()
    title.text="HORIZON / ARTISTIC IDENTITY 0.5.2"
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
    collect_art_meshes(preview)
    apply_style(0)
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
    add_button(controls,"A / NATURAL",func(): compare_style(0))
    add_button(controls,"B / ATHLETIC",func(): compare_style(1))
    add_button(controls,"C / SIGNATURE",func(): compare_style(2))
    add_button(controls,"FACE / FULL",func(): close_up=not close_up)
    var tools := HBoxContainer.new()
    col.add_child(tools)
    add_button(tools,"ROTATE / HOLD",func(): spin=not spin)
    add_button(tools,"FRONT",func(): spin=false; angle=0.0; actor.rotation.y=0.0)
    add_button(tools,"KIT COLOR",func(): custom_kit=true; set_kit((kit_index+1)%KIT_COLORS.size()))
    clip_button=add_button(tools,"RIG TEST",next_motion)
    add_button(tools,"REST",rest_pose)
    add_button(tools,"PATCH MANAGER",show_patch)
    setup_patch_dialog()
    loaded_ok=target_sk!=null and source_sk!=null and pairs.size()>=13 and not kit_materials.is_empty() and not clips.is_empty() and bounds.size.y>1.2 and bounds.size.y<2.5 and bounds.size.y>bounds.size.z
    if not loaded_ok:
        push_error("FOUNDRY VALIDATION FAILED: rig / kit / animations")
    print("FOUNDRY_VALIDATION ",loaded_ok," pairs=",pairs.size()," clips=",clips.size()," kit=",kit_materials.size()," bounds=",bounds)
    refresh()
    update_camera()
    if "--smoke" in OS.get_cmdline_user_args():
        for i in range(3):
            compare_style(i)
        compare_style(0)
        print("ART_PRESETS_OK meshes=",art_meshes.size())
        next_motion()
    if "--capture" in OS.get_cmdline_user_args():
        spin=false
        actor.rotation.y=0.0
        await get_tree().create_timer(0.8).timeout
        await RenderingServer.frame_post_draw
        var out_dir: String=ProjectSettings.globalize_path("res://").path_join("..")
        get_viewport().get_texture().get_image().save_png(out_dir.path_join("foundry-rest.png"))
        for i in range(3):
            compare_style(i)
            close_up=false
            update_camera()
            await get_tree().create_timer(0.35).timeout
            await RenderingServer.frame_post_draw
            get_viewport().get_texture().get_image().save_png(out_dir.path_join("foundry-style-"+str(i+1)+"-body.png"))
            close_up=true
            update_camera()
            await get_tree().create_timer(0.35).timeout
            await RenderingServer.frame_post_draw
            get_viewport().get_texture().get_image().save_png(out_dir.path_join("foundry-style-"+str(i+1)+"-face.png"))
        close_up=false
        compare_style(0)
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
            elif key=="eye":
                eye_materials.append(mat)
                eye_original.append(mat.albedo_color)
            elif key in ["hair","brows","lashes"]:
                if key=="hair":
                    hair_materials.append(mat)
                    hair_original.append(mat.albedo_color)
                mat.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
                mat.alpha_scissor_threshold=0.25 if key=="hair" else 0.45
                mat.cull_mode=BaseMaterial3D.CULL_DISABLED
            m.set_surface_override_material(i,mat)
    for c in n.get_children():
        prepare_materials(c)

func set_kit(index: int) -> void:
    kit_index=index
    var settings: Dictionary=art[style_index]
    var color: Color=KIT_COLORS[index] if custom_kit else Color(settings.kit)
    var trim:=Color(settings.trim)
    var pattern: int=int(settings.pattern)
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
            var c: Color=base*Color(shade,shade,shade,1)
            if v<0.397:
                if pattern==1 and (x<9 or x>246):
                    c=trim
                elif pattern==2:
                    var diagonal: int=posmod(x+y*2,64)
                    if diagonal<5:
                        c=base.lerp(trim,0.22)
                    if x<5 or x>250:
                        c=trim
            elif v>=0.397 and v<0.567 and pattern>0 and (x<5 or x>250):
                c=trim
            img.set_pixel(x,y,c)
    var tex := ImageTexture.create_from_image(img)
    for mat in kit_materials:
        mat.albedo_texture=tex
        mat.albedo_color=Color.WHITE

func reload_art() -> void:
    var record: Dictionary=patch_store.current()
    art=record.styles
    revision=int(record.revision)

func compare_style(index: int) -> void:
    rest_pose()
    spin=false
    angle=0.0
    actor.rotation.y=0.0
    custom_kit=false
    apply_style(index)
    refresh()

func collect_art_meshes(n: Node) -> void:
    if n is MeshInstance3D:
        var m:=n as MeshInstance3D
        if m.mesh is ArrayMesh:
            var key: String=m.name.to_lower()
            if "body" in key or "hair" in key or "eye" in key or "brow" in key or "lash" in key:
                var materials: Array[Material]=[]
                for i in range(m.mesh.get_surface_count()):
                    materials.append(m.get_active_material(i))
                art_meshes.append({"node":m,"mesh":m.mesh,"transform":actor.global_transform.affine_inverse()*m.global_transform,"materials":materials,"hair":"hair" in key})
    for child in n.get_children():
        collect_art_meshes(child)

func apply_style(index: int) -> void:
    style_index=index
    var settings: Dictionary=art[index]
    for i in range(skin_materials.size()):
        skin_materials[i].roughness=float(settings.roughness)
        skin_materials[i].albedo_color=skin_original[i]*Color(settings.skin)
        skin_materials[i].normal_enabled=index!=2 and skin_materials[i].normal_texture!=null
    for i in range(hair_materials.size()):
        hair_materials[i].albedo_color=hair_original[i]*Color(settings.hair)
        hair_materials[i].roughness=0.69+0.08*index
    for i in range(eye_materials.size()):
        eye_materials[i].albedo_color=eye_original[i]*Color(settings.eye)
        eye_materials[i].roughness=0.15
    # Subtle geometry studies on the baked rest mesh only.
    # Never modify the animation skeleton or skin weights in this experiment.
    for item in art_meshes:
        var node: MeshInstance3D=item.node
        var original: ArrayMesh=item.mesh
        var basis_transform: Transform3D=item.transform
        var inverse: Transform3D=basis_transform.affine_inverse()
        if index==0 and float(settings.head_width)==1.0 and float(settings.jaw_width)==1.0 and float(settings.hair_top)==1.0 and float(settings.hair_side)==1.0:
            node.mesh=original
        else:
            var mesh:=ArrayMesh.new()
            for s in range(original.get_surface_count()):
                var arrays: Array=original.surface_get_arrays(s)
                var vertices: PackedVector3Array=arrays[Mesh.ARRAY_VERTEX]
                var h: float=maxf(0.5,bounds.size.y)
                for v in range(vertices.size()):
                    var q: Vector3=basis_transform*vertices[v]
                    var y: float=q.y/h
                    var head: float=smoothstep(0.79,0.87,y)
                    var jaw: float=smoothstep(0.81,0.87,y)*(1.0-smoothstep(0.89,0.94,y))
                    q.x*=lerpf(1.0,float(settings.head_width),head)*lerpf(1.0,float(settings.jaw_width),jaw)
                    if item.hair:
                        var crown: float=smoothstep(0.91,1.0,y)
                        q.y+=maxf(0.0,q.y-h*0.90)*(float(settings.hair_top)-1.0)
                        q.x*=lerpf(float(settings.hair_side),1.0,crown)
                    vertices[v]=inverse*q
                arrays[Mesh.ARRAY_VERTEX]=vertices
                mesh.add_surface_from_arrays(original.surface_get_primitive_type(s),arrays)
                mesh.surface_set_material(s,original.surface_get_material(s))
            node.mesh=mesh
        for s in range(item.materials.size()):
            node.set_surface_override_material(s,item.materials[s])
    set_kit(kit_index)
    refresh()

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
    patch_status.text="Running 0.5.2 / Art revision "+str(revision)+"\nArt-data ZIP only. Backup before install. No executable scripts."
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
        info.text="MAKEHUMAN BASE / %d mapped bones / %d clips / %s / %s" % [pairs.size(),clips.size(),motion,str(art[style_index].name)+" / Art r"+str(revision)]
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
