extends RefCounted
const DNA=preload("res://sculpt/character_dna.gd")
const PROFILE="user://sculpt_profile.json"
const ACTIVE="user://sculpt_dna_active.json"
const BACKUP="user://sculpt_dna_backup.json"
const PROJECT="horizon.sculpt_lab"
const BASE="0.5.7"
var dna=DNA.new()
var meshes: Array[MeshInstance3D]=[]
var sliders: Dictionary={}
var labels: Dictionary={}
var compare: bool=false
var syncing: bool=false
var status: Label
var revision: int=0
var panel: VBoxContainer
var path: LineEdit
var picker: FileDialog
var dlg: AcceptDialog
func find_mesh(n: Node) -> void:
    if n is MeshInstance3D and n.mesh is ArrayMesh:
        if (n.mesh as ArrayMesh).get_blend_shape_count()>0:
            meshes.append(n)
    for child in n.get_children():
        find_mesh(child)
func setup(model: Node3D, parent: Control) -> bool:
    if not dna.setup():
        return false
    find_mesh(model)
    if meshes.is_empty():
        return false
    for mesh in meshes:
        if not dna.apply_to(mesh):
            return false
    panel=VBoxContainer.new()
    panel.custom_minimum_size.x=318
    parent.add_child(panel)
    var heading:=Label.new()
    heading.text="SCULPT / ART DIRECTION"
    panel.add_child(heading)
    var sc:=ScrollContainer.new()
    sc.size_flags_vertical=Control.SIZE_EXPAND_FILL
    sc.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_DISABLED
    panel.add_child(sc)
    var controls:=VBoxContainer.new()
    controls.size_flags_horizontal=Control.SIZE_EXPAND_FILL
    sc.add_child(controls)
    for id in dna.rules:
        var rule: Dictionary=dna.rules[id]
        var label:=Label.new()
        controls.add_child(label)
        labels[id]=label
        var slider:=HSlider.new()
        slider.min_value=float(rule.min)
        slider.max_value=float(rule.max)
        slider.step=0.005
        slider.custom_minimum_size.y=25
        slider.size_flags_horizontal=Control.SIZE_EXPAND_FILL
        controls.add_child(slider)
        sliders[id]=slider
        slider.value_changed.connect(on_change.bind(str(id)))
    var r:=HBoxContainer.new()
    panel.add_child(r)
    button(r,"HORIZON",func(): dna.apply_direction(); compare=false; refresh())
    button(r,"RESET",func(): dna.reset_original(); compare=false; refresh())
    button(r,"A / B",func(): compare=not compare; refresh())
    var r2:=HBoxContainer.new()
    panel.add_child(r2)
    button(r2,"UNDO",func(): dna.undo(); refresh())
    button(r2,"REDO",func(): dna.redo(); refresh())
    button(r2,"SAVE",save)
    button(r2,"LOAD",restore)
    var r3:=HBoxContainer.new()
    panel.add_child(r3)
    button(r3,"DNA PATCH",show_patch)
    status=Label.new()
    status.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
    status.add_theme_font_size_override("font_size",12)
    panel.add_child(status)
    setup_patch(parent)
    var active: Dictionary=read_record(ACTIVE)
    if not active.is_empty():
        dna.replace(active.values)
        revision=int(active.revision)
    else:
        dna.apply_direction()
    refresh()
    print("SCULPT_UI_VALIDATION true meshes=",meshes.size()," channels=",dna.rules.size())
    return true
func button(row: HBoxContainer, title: String, cb: Callable) -> void:
    var b:=Button.new()
    b.text=title
    b.custom_minimum_size.y=35
    b.size_flags_horizontal=Control.SIZE_EXPAND_FILL
    row.add_child(b)
    b.pressed.connect(cb)
func on_change(v: float,id: String) -> void:
    if syncing:
        return
    dna.set_channel(id,v)
    compare=false
    refresh()
func refresh() -> void:
    syncing=true
    for id in sliders:
        var v: float=float(dna.values[id])
        sliders[id].set_value_no_signal(v)
        labels[id].text="%s  %+.1f%%" % [dna.rules[id].label,v*100.0]
    syncing=false
    for mesh in meshes:
        dna.apply_to(mesh,compare)
    if status!=null:
        status.text=("ORIGINAL GEOMETRY" if compare else "EDITED GEOMETRY")+" / DNA r"+str(revision)
func save() -> void:
    status.text="Profile saved" if dna.save_profile(PROFILE) else "Save failed"
func restore() -> void:
    if dna.load_profile(PROFILE):
        compare=false
        refresh()
    else:
        status.text="No valid saved profile"
func setup_patch(parent: Control) -> void:
    dlg=AcceptDialog.new()
    dlg.title="CHARACTER DNA PATCH MANAGER"
    dlg.ok_button_text="CLOSE"
    parent.add_child(dlg)
    var content:=VBoxContainer.new()
    dlg.add_child(content)
    path=LineEdit.new()
    path.placeholder_text="/storage/emulated/0/Download/dna.zip"
    content.add_child(path)
    var r:=HBoxContainer.new()
    content.add_child(r)
    picker=FileDialog.new()
    picker.access=FileDialog.ACCESS_FILESYSTEM
    picker.file_mode=FileDialog.FILE_MODE_OPEN_FILE
    picker.add_filter("*.zip","DNA ZIP")
    picker.use_native_dialog=true
    parent.add_child(picker)
    picker.file_selected.connect(func(p: String): path.text=p)
    button(r,"SELECT ZIP",func(): picker.popup_centered_ratio(0.8))
    button(r,"INSTALL",install)
    button(r,"ROLLBACK",rollback)
func show_patch() -> void:
    dlg.dialog_text="Base 0.5.7 / Active DNA revision "+str(revision)
    dlg.popup_centered(Vector2i(620,190))
func valid_record(d: Variant) -> bool:
    if not d is Dictionary or d.get("project")!=PROJECT or d.get("base")!=BASE or d.get("schema")!=1:
        return false
    var v: Variant=d.get("revision")
    if not (v is int or v is float) or not is_finite(float(v)) or float(v)!=floorf(float(v)) or float(v)<0 or float(v)>1000000:
        return false
    return d.get("values") is Dictionary and dna.validated(d.values)
func read_record(file: String) -> Dictionary:
    var f:=FileAccess.open(file,FileAccess.READ)
    if f==null or f.get_length()>16384:
        return {}
    var d: Variant=JSON.parse_string(f.get_as_text())
    return d if valid_record(d) else {}
func write_record(file: String,d: Dictionary) -> bool:
    var f:=FileAccess.open(file+".tmp",FileAccess.WRITE)
    if f==null:
        return false
    f.store_string(JSON.stringify(d))
    f.flush()
    f.close()
    return DirAccess.rename_absolute(ProjectSettings.globalize_path(file+".tmp"),ProjectSettings.globalize_path(file))==OK
func install() -> void:
    var f:=FileAccess.open(path.text.strip_edges(),FileAccess.READ)
    if f==null or f.get_length()>65536:
        dlg.dialog_text="Invalid ZIP or size"
        return
    f.close()
    var zip:=ZIPReader.new()
    if zip.open(path.text.strip_edges())!=OK:
        dlg.dialog_text="Cannot open ZIP"
        return
    if zip.get_files().size()!=1 or not zip.file_exists("patch.json"):
        zip.close()
        dlg.dialog_text="Expected only patch.json"
        return
    var raw:=zip.read_file("patch.json")
    zip.close()
    if raw.size()>16384:
        dlg.dialog_text="Invalid manifest"
        return
    var d: Variant=JSON.parse_string(raw.get_string_from_utf8())
    if not valid_record(d):
        dlg.dialog_text="Wrong project, base or DNA values"
        return
    if int(d.revision)<=revision:
        dlg.dialog_text="Revision must increase"
        return
    var old: Dictionary={"project":PROJECT,"base":BASE,"schema":1,"revision":revision,"values":dna.values.duplicate()}
    if not write_record(BACKUP,old) or not write_record(ACTIVE,d):
        dlg.dialog_text="Save failed; not applied"
        return
    dna.replace(d.values)
    revision=int(d.revision)
    compare=false
    refresh()
    dlg.dialog_text="Installed revision "+str(revision)
func rollback() -> void:
    var d: Dictionary=read_record(BACKUP)
    if d.is_empty() or not write_record(ACTIVE,d):
        dlg.dialog_text="No valid backup"
        return
    dna.replace(d.values)
    revision=int(d.revision)
    compare=false
    refresh()
    dlg.dialog_text="Restored revision "+str(revision)
func smoke() -> bool:
    dna.reset_original()
    refresh()
    for mesh in meshes:
        for i in range(mesh.get_blend_shape_count()):
            if absf(mesh.get_blend_shape_value(i))>0.00001:
                return false
    dna.apply_direction()
    refresh()
    var nonzero: bool=false
    for mesh in meshes:
        for i in range(mesh.get_blend_shape_count()):
            nonzero=nonzero or absf(mesh.get_blend_shape_value(i))>0.00001
    if not nonzero:
        return false
    var saved: String=dna.encode()
    dna.reset_original()
    if not dna.decode(saved):
        return false
    if not dna.undo() or not dna.redo():
        return false
    compare=true
    refresh()
    for mesh in meshes:
        for i in range(mesh.get_blend_shape_count()):
            if absf(mesh.get_blend_shape_value(i))>0.00001:
                return false
    compare=false
    refresh()
    return true
