extends RefCounted
const PROJECT_ID="horizon.character_foundry"
const BASE="0.5.2"
const ACTIVE="user://foundry_art_active.json"
const BACKUP="user://foundry_art_backup.json"
const DEFAULTS=[{"name":"A / NATURAL","skin":"#fff4e9","hair":"#e5d8cd","eye":"#ffffff","roughness":0.61,"head_width":1,"jaw_width":1,"hair_top":1,"hair_side":1,"kit":"#168451","trim":"#dce9de","pattern":0},{"name":"B / ATHLETIC","skin":"#fce1c6","hair":"#a49b92","eye":"#edf6ff","roughness":0.73,"head_width":0.97,"jaw_width":1.04,"hair_top":1.17,"hair_side":0.88,"kit":"#11764b","trim":"#bde7cd","pattern":1},{"name":"C / SIGNATURE","skin":"#ffe5d8","hair":"#cbb6a3","eye":"#e7f1e2","roughness":0.83,"head_width":1.055,"jaw_width":0.94,"hair_top":1.31,"hair_side":0.84,"kit":"#227856","trim":"#d9ed99","pattern":2}]
const LIMITS={"roughness":Vector2(0.2,1.0),"head_width":Vector2(0.9,1.1),"jaw_width":Vector2(0.9,1.1),"hair_top":Vector2(0.8,1.4),"hair_side":Vector2(0.75,1.15)}

func valid_styles(v: Variant) -> bool:
    if not v is Array or v.size()!=3:
        return false
    for item in v:
        if not item is Dictionary:
            return false
        if not item.get("name") is String or str(item.name).length()>32 or str(item.name).is_empty():
            return false
        for k in ["skin","hair","eye","kit","trim"]:
            if not item.get(k) is String or str(item[k]).length()!=7 or not str(item[k]).begins_with("#") or not Color.html_is_valid(item[k]):
                return false
        for k in LIMITS:
            var x: Variant=item.get(k)
            if not (x is float or x is int) or not is_finite(float(x)) or float(x)<LIMITS[k].x or float(x)>LIMITS[k].y:
                return false
        var pattern: Variant=item.get("pattern")
        if not (pattern is int or pattern is float) or not float(pattern) in [0.0,1.0,2.0]:
            return false
    return true

func read_record(path: String) -> Dictionary:
    if not FileAccess.file_exists(path):
        return {}
    var f:=FileAccess.open(path,FileAccess.READ)
    if f==null or f.get_length()>65536:
        return {}
    var v: Variant=JSON.parse_string(f.get_as_text())
    if v is Dictionary and v.get("project")==PROJECT_ID and v.get("base")==BASE and v.get("revision") is int and int(v.revision)>=0 and valid_styles(v.get("styles")):
        return v
    # JSON numbers may be floats in Godot.
    if v is Dictionary and v.get("project")==PROJECT_ID and v.get("base")==BASE and v.get("revision") is float and float(v.revision)==floorf(float(v.revision)) and float(v.revision)>=0 and float(v.revision)<1000000 and valid_styles(v.get("styles")):
        return v
    return {}

func current() -> Dictionary:
    var v:=read_record(ACTIVE)
    return {"project":PROJECT_ID,"base":BASE,"revision":0,"styles":DEFAULTS.duplicate(true)} if v.is_empty() else v

func write_record(path: String,v: Dictionary) -> bool:
    var temp: String=path+".tmp"
    var f:=FileAccess.open(temp,FileAccess.WRITE)
    if f==null:
        return false
    f.store_string(JSON.stringify(v))
    f.flush()
    f.close()
    return DirAccess.rename_absolute(ProjectSettings.globalize_path(temp),ProjectSettings.globalize_path(path))==OK

func install(path: String) -> String:
    var f:=FileAccess.open(path,FileAccess.READ)
    if f==null:
        return "Cannot open patch ZIP"
    if f.get_length()>131072:
        return "Patch too large (art data only)"
    f.close()
    var z:=ZIPReader.new()
    if z.open(path)!=OK:
        return "Invalid ZIP"
    var names:=z.get_files()
    if names.size()!=1 or not names.has("patch.json"):
        z.close()
        return "Expected one file: patch.json"
    var raw:=z.read_file("patch.json")
    z.close()
    if raw.size()>65536:
        return "Invalid manifest size"
    var v: Variant=JSON.parse_string(raw.get_string_from_utf8())
    if not v is Dictionary or v.get("project")!=PROJECT_ID or v.get("base")!=BASE:
        return "Wrong project or base version"
    if not valid_styles(v.get("styles")):
        return "Invalid art settings"
    var rev: Variant=v.get("revision")
    if not (rev is int or rev is float) or not is_finite(float(rev)) or float(rev)!=floorf(float(rev)) or float(rev)>=1000000:
        return "Invalid revision"
    var old:=current()
    if int(rev)<=int(old.revision):
        return "Patch must be newer than active revision"
    if not write_record(BACKUP,old):
        return "Backup failed; no changes"
    if not write_record(ACTIVE,{"project":PROJECT_ID,"base":BASE,"revision":int(rev),"styles":v.styles}):
        return "Install failed; no changes"
    return "Installed art revision "+str(int(rev))

func rollback() -> String:
    var old:=read_record(BACKUP)
    if old.is_empty():
        return "No backup available"
    if not write_record(ACTIVE,old):
        return "Rollback failed"
    return "Restored revision "+str(int(old.revision))
