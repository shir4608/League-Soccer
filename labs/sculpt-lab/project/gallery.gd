extends Node3D
const HAIR=["bald","short01","short02","medium01","medium02","long01"]
const COLORS=["black","brown","darkblonde","blonde","red"]
const SHOES=["shoe.jpg","shoe_dark.jpg","shoe_light.jpg"]
const DIR="res://assets/gallery/"
var sk: Skeleton3D
var neck: int
var mesh: MeshInstance3D
var mat: StandardMaterial3D
var correction: Basis
var index: int=0
var color: int=0
var height_offset: float=0.0
var turn: float=0.0
var active: bool=false
var meshes: Array[Mesh]=[]
var textures: Array[Texture2D]=[]
var hair_surfaces: Array[Dictionary]=[]
var skin_surfaces: Array[Dictionary]=[]
var shoe_surfaces: Array[Dictionary]=[]
var skin_index: int=0
var shoe_index: int=0
var label: Label
var sample: TextureRect
var hidden: StandardMaterial3D
func setup(skeleton: Skeleton3D, model: Node3D, controls: VBoxContainer) -> bool:
    sk=skeleton
    neck=sk.find_bone("neck")
    if neck<0:
        return false
    correction=Basis.IDENTITY
    for name in HAIR:
        var asset:=load(DIR+"hair_"+name+".obj") as Mesh
        if asset==null:
            return false
        meshes.append(asset)
    for name in COLORS:
        var asset:=load(DIR+"color_"+name+".png") as Texture2D
        if asset==null:
            return false
        textures.append(asset)
    mesh=MeshInstance3D.new()
    add_child(mesh)
    mat=StandardMaterial3D.new()
    mat.roughness=0.85
    mat.cull_mode=BaseMaterial3D.CULL_DISABLED
    mesh.material_override=mat
    hidden=StandardMaterial3D.new()
    hidden.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
    hidden.albedo_color=Color(1,1,1,0)
    scan(model)
    if skin_surfaces.is_empty() or shoe_surfaces.is_empty():
        push_error("GALLERY_VALIDATION FAILED: native material mapping")
        return false
    active=true
    index=1
    var row:=HBoxContainer.new()
    controls.add_child(row)
    button(row,"HAIR",func(): index=(index+1)%HAIR.size() if active else 1; active=true; update_look())
    button(row,"COLOR",func(): color=(color+1)%COLORS.size(); active=true; update_look())
    button(row,"SKIN",func(): skin_index=(skin_index+1)%5; update_look())
    button(row,"BOOTS",func(): shoe_index=(shoe_index+1)%4; update_look())
    button(row,"UP",func(): height_offset=clampf(height_offset+0.015,-0.15,0.15))
    button(row,"DOWN",func(): height_offset=clampf(height_offset-0.015,-0.15,0.15))
    button(row,"TURN",func(): turn+=PI/2.0)
    button(row,"RESET",reset)
    label=Label.new()
    label.add_theme_font_size_override("font_size",12)
    controls.add_child(label)
    update_look()
    print("GALLERY_VALIDATION true hair=",meshes.size()," colors=",textures.size()," mapped skin/shoe/hair=",skin_surfaces.size(),"/",shoe_surfaces.size(),"/",hair_surfaces.size())
    return true
func button(row: HBoxContainer, title: String, cb: Callable) -> void:
    var b:=Button.new()
    b.text=title
    b.size_flags_horizontal=Control.SIZE_EXPAND_FILL
    row.add_child(b)
    b.pressed.connect(cb)
func scan(n: Node) -> void:
    if n is MeshInstance3D and n.mesh!=null:
        for i in range(n.mesh.get_surface_count()):
            var original: Material=n.get_active_material(i)
            if original is StandardMaterial3D:
                var key: String=(str(n.name)+" "+original.resource_name).to_lower()
                var rec: Dictionary={"node":n,"slot":i,"original":original}
                if "hair" in key:
                    hair_surfaces.append(rec)
                elif "skin" in key:
                    skin_surfaces.append(rec)
                elif "shoe" in key or "boot" in key:
                    shoe_surfaces.append(rec)
    for child in n.get_children():
        scan(child)
func reset() -> void:
    active=true
    index=1
    skin_index=0
    shoe_index=0
    height_offset=0.0
    turn=0.0
    update_look()
func update_look() -> void:
    mesh.mesh=meshes[index]
    mat.albedo_texture=textures[color]
    mesh.visible=active and index!=0
    for rec in hair_surfaces:
        rec.node.set_surface_override_material(rec.slot,hidden if active else rec.original)
    apply_texture(skin_surfaces,DIR+"skin0"+str(skin_index)+".png" if skin_index>0 else "")
    apply_texture(shoe_surfaces,DIR+SHOES[shoe_index-1] if shoe_index>0 else "")
    label.text="HAIR: "+(HAIR[index] if active else "original")+" / "+COLORS[color]+" | SKIN "+str(skin_index)+" | BOOTS "+str(shoe_index)+" | mapped "+str(skin_surfaces.size())+"/"+str(shoe_surfaces.size())+"/"+str(hair_surfaces.size())
func apply_texture(records: Array[Dictionary],path: String) -> void:
    for rec in records:
        var use: Material=rec.original
        if not path.is_empty():
            var copy: StandardMaterial3D=rec.original.duplicate()
            copy.albedo_texture=load(path) as Texture2D
            copy.albedo_color=Color.WHITE
            copy.vertex_color_use_as_albedo=false
            use=copy
        rec.node.set_surface_override_material(rec.slot,use)
func _process(_delta: float) -> void:
    if sk==null or mesh==null:
        return
    var pose: Transform3D=sk.global_transform*sk.get_bone_global_pose(neck)
    var r: Basis=pose.basis.orthonormalized()*correction
    global_transform=Transform3D(r*Basis(Vector3.UP,turn),pose.origin+r*Vector3(0,height_offset,0))
