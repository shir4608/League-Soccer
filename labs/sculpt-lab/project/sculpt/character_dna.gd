extends RefCounted
# Compact DNA: only validated values, not duplicated geometry.
const SCHEMA_PATH="res://sculpt/art_direction.json"
const BASE="gameplayfootball-fullbody-v1"
var rules: Dictionary={}
var values: Dictionary={}
var undo_stack: Array[Dictionary]=[]
var redo_stack: Array[Dictionary]=[]
const HISTORY_LIMIT=48

func setup() -> bool:
    var doc: Variant=JSON.parse_string(FileAccess.get_file_as_string(SCHEMA_PATH))
    if not doc is Dictionary or doc.get("base")!=BASE or doc.get("schema")!=1:
        return false
    for p in doc.parameters:
        rules[p.id]=p
        values[p.id]=0.0
    return not rules.is_empty()

func validated(input: Dictionary) -> bool:
    if input.size()!=rules.size():
        return false
    for id in rules:
        var v: Variant=input.get(id)
        if not (v is float or v is int):
            return false
        if not is_finite(float(v)) or float(v)<float(rules[id].min) or float(v)>float(rules[id].max):
            return false
    return true

func replace(input: Dictionary) -> bool:
    if not validated(input):
        return false
    if values==input:
        return true
    undo_stack.append(values.duplicate(true))
    if undo_stack.size()>HISTORY_LIMIT:
        undo_stack.pop_front()
    redo_stack.clear()
    values=input.duplicate(true)
    return true

func set_channel(id: String,value: float) -> bool:
    if not rules.has(id):
        return false
    var next: Dictionary=values.duplicate()
    next[id]=value
    return replace(next)

func reset_original() -> bool:
    var next: Dictionary={}
    for id in rules:
        next[id]=0.0
    return replace(next)

func apply_direction() -> bool:
    var next: Dictionary={}
    for id in rules:
        next[id]=float(rules[id].default)
    return replace(next)

func undo() -> bool:
    if undo_stack.is_empty():
        return false
    redo_stack.append(values.duplicate(true))
    values=undo_stack.pop_back()
    return true

func redo() -> bool:
    if redo_stack.is_empty():
        return false
    undo_stack.append(values.duplicate(true))
    values=redo_stack.pop_back()
    return true

func encode() -> String:
    return JSON.stringify({"schema":1,"base":BASE,"values":values})

func decode(raw: String) -> bool:
    if raw.length()>16384:
        return false
    var d: Variant=JSON.parse_string(raw)
    if not d is Dictionary or d.get("schema")!=1 or d.get("base")!=BASE or not d.get("values") is Dictionary:
        return false
    return replace(d.values)

func save_profile(path: String) -> bool:
    var f:=FileAccess.open(path+".tmp",FileAccess.WRITE)
    if f==null:
        return false
    f.store_string(encode())
    f.flush()
    f.close()
    return DirAccess.rename_absolute(ProjectSettings.globalize_path(path+".tmp"),ProjectSettings.globalize_path(path))==OK

func load_profile(path: String) -> bool:
    var f:=FileAccess.open(path,FileAccess.READ)
    if f==null or f.get_length()>16384:
        return false
    return decode(f.get_as_text())

# Apply positive/negative blend shape targets baked from the original mesh.
# The source mesh stays immutable and animation tracks stay untouched.
func apply_to(mesh: MeshInstance3D, original: bool=false) -> bool:
    if not mesh.mesh is ArrayMesh:
        return false
    var m:=mesh.mesh as ArrayMesh
    for id in rules:
        var pos: int=-1
        var neg: int=-1
        if pos<0 or neg<0:
            for i in range(m.get_blend_shape_count()):
                if str(m.get_blend_shape_name(i))==id+"_plus":
                    pos=i
                elif str(m.get_blend_shape_name(i))==id+"_minus":
                    neg=i
        if pos<0 or neg<0:
            return false
    for i in range(m.get_blend_shape_count()):
        var name: String=str(m.get_blend_shape_name(i))
        var id: String=name.trim_suffix("_plus").trim_suffix("_minus")
        if not rules.has(id):
            continue
        var v: float=0.0 if original else float(values[id])
        var amount: float=maxf(0.0,v)/float(rules[id].max) if name.ends_with("_plus") else maxf(0.0,-v)/absf(float(rules[id].min))
        mesh.set_blend_shape_value(i,amount)
    return true
