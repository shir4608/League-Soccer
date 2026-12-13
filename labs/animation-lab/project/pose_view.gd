extends Node3D
# Actual native world bone transforms; no guessed clips or synthetic players.
const NAMES := ["body","middle","neck","left_shoulder","left_elbow","right_shoulder","right_elbow","left_thigh","left_knee","left_ankle","right_thigh","right_knee","right_ankle"]
const PARENTS := [-1,0,1,1,3,1,5,0,7,8,0,10,11]
const ANGLES := [0.0,0.0,0.0,-10.0,6.0,10.0,-6.0,-2.0,2.0,0.0,2.0,-2.0,0.0]
const AXIS := Quaternion(Vector3.RIGHT,-PI/2.0)
var actors: Dictionary = {}
var pool: Array[Dictionary] = []
var stamp: int = -1
var frames_received: int = 0
var invalid_frames: int = 0
var posed_players: int = 0
var bone_count: int = 0
var camera: Camera3D
var ball: MeshInstance3D
var camera_mode := 0
var ball_target := Vector3.ZERO
var last_pose_ms := 0
var ready_models := false
var model_error := ""
var materials: Array[Material] = []
var native_rest: Array[Quaternion] = []
var cam_focus := Vector3.ZERO
# Bounded visual history only. Native time and simulation are never paused.
const HISTORY_LIMIT: int = 110
var history: Array[Dictionary] = []
var replay: Array[Dictionary] = []
var replay_cursor: int = 0
var replay_clock: float = 0.0
var replay_count: int = 0
var replay_speed: float = 0.25
var selected_id: int = -1
var focus_name: String = ""
var player_names: Dictionary = {}
var live_ball: Vector3 = Vector3.ZERO
var replay_ball_from: Vector3 = Vector3.ZERO
var replay_ball_to: Vector3 = Vector3.ZERO
var live_blend_ms: float = 50.0
var replay_blend: float = 0.0
var shadow_mesh: CylinderMesh
var shadow_material: StandardMaterial3D
var latest_ball_stamp: int = -1
var pose_ball_delta_ms: int = 0
var camera_reset: bool = true


func _ready() -> void:
    var world := WorldEnvironment.new()
    var env := Environment.new()
    env.background_mode = Environment.BG_COLOR
    env.background_color = Color("273d46")
    env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color = Color("e2e7db")
    env.ambient_light_energy = 0.85
    world.environment = env
    add_child(world)
    var sun := DirectionalLight3D.new()
    sun.rotation_degrees = Vector3(-58,-28,0)
    sun.light_energy = 1.15
    add_child(sun)
    var grass := [mat(Color("437746")),mat(Color("518650"))]
    for i in range(10):
        block(Vector3(-49.5+11.0*i,-0.055,0),Vector3(11,0.1,72),grass[i%2])
    var white := mat(Color("e4e5d5"))
    line(Vector2(-55,-36),Vector2(55,-36),white)
    line(Vector2(-55,36),Vector2(55,36),white)
    line(Vector2(-55,-36),Vector2(-55,36),white)
    line(Vector2(55,-36),Vector2(55,36),white)
    line(Vector2(0,-36),Vector2(0,36),white)
    for i in range(48):
        var a := TAU*i/48.0
        var b := TAU*(i+1)/48.0
        line(Vector2(cos(a),sin(a))*9.15,Vector2(cos(b),sin(b))*9.15,white)
    for side in [-1,1]:
        var x: float = 55.0*float(side)
        for box_size in [Vector2(16.5,20.16),Vector2(5.5,9.16)]:
            var inside: float = x-side*box_size.x
            line(Vector2(x,-box_size.y),Vector2(inside,-box_size.y),white)
            line(Vector2(inside,-box_size.y),Vector2(inside,box_size.y),white)
            line(Vector2(inside,box_size.y),Vector2(x,box_size.y),white)
        for z in [-3.66,3.66]:
            block(Vector3(x,1.22,z),Vector3(0.12,2.44,0.12),white)
        block(Vector3(x,2.44,0),Vector3(0.12,0.12,7.44),white)
    camera = Camera3D.new()
    camera.fov = 44
    camera.far = 250
    add_child(camera)
    camera.current = true
    ball = MeshInstance3D.new()
    var sphere := SphereMesh.new()
    sphere.radius = 0.11
    sphere.height = 0.22
    sphere.radial_segments = 12
    sphere.rings = 6
    ball.mesh = sphere
    ball.material_override = white
    add_child(ball)
    ball.visible = false
    for i in range(NAMES.size()):
        var local := Quaternion(Vector3.UP,deg_to_rad(ANGLES[i]))
        var parent: int = PARENTS[i]
        native_rest.append(local if parent<0 else native_rest[parent]*local)
    shadow_mesh = CylinderMesh.new()
    shadow_mesh.top_radius = 0.33
    shadow_mesh.bottom_radius = 0.33
    shadow_mesh.height = 0.008
    shadow_mesh.radial_segments = 16
    shadow_material = StandardMaterial3D.new()
    shadow_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
    shadow_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
    shadow_material.albedo_color = Color(0.025,0.055,0.035,0.37)
    call_deferred("load_models")

func mat(c: Color) -> StandardMaterial3D:
    var m := StandardMaterial3D.new()
    m.albedo_color = c
    m.roughness = 1.0
    return m

func block(p: Vector3, dims: Vector3, material: Material) -> MeshInstance3D:
    var n := MeshInstance3D.new()
    var mesh := BoxMesh.new()
    mesh.size = dims
    n.mesh = mesh
    n.material_override = material
    add_child(n)
    n.position = p
    return n

func line(a: Vector2,b: Vector2,m: Material) -> void:
    var d := b-a
    var mid := (a+b)*0.5
    var n := block(Vector3(mid.x,0.012,mid.y),Vector3(d.length(),0.02,0.1),m)
    n.rotation.y = -d.angle()

func find_skeleton(n: Node) -> Skeleton3D:
    if n is Skeleton3D:
        return n
    for child in n.get_children():
        var found := find_skeleton(child)
        if found != null:
            return found
    return null

func clear_anim(n: Node) -> void:
    if n is AnimationPlayer:
        n.stop()
        n.active = false
    for child in n.get_children():
        clear_anim(child)

func apply_kit(n: Node, side: int) -> void:
    if n is MeshInstance3D and n.mesh != null:
        for i in range(n.mesh.get_surface_count()):
            var original: Material = (n as MeshInstance3D).get_active_material(i)
            if original is StandardMaterial3D:
                var key := "%s:%s" % [original.get_instance_id(),side]
                if not kit_cache.has(key):
                    var sm := ShaderMaterial.new()
                    sm.shader = kit_shader
                    sm.set_shader_parameter("base_color",original.albedo_color)
                    sm.set_shader_parameter("team_color",Color("de4252") if side==0 else Color("367bd9"))
                    sm.set_shader_parameter("vertex_colors",original.vertex_color_use_as_albedo)
                    if original.albedo_texture != null:
                        sm.set_shader_parameter("base_tex",original.albedo_texture)
                    kit_cache[key] = sm
                n.set_surface_override_material(i,kit_cache[key])
    for child in n.get_children():
        apply_kit(child,side)

var kit_cache: Dictionary = {}
var kit_shader: Shader

func load_models() -> void:
    var asset := load("res://assets/clips.glb") as PackedScene
    if asset == null:
        model_error = "Original GLB import failed"
        return
    kit_shader = Shader.new()
    kit_shader.code = """shader_type spatial;
render_mode cull_disabled;
uniform sampler2D base_tex : source_color, filter_linear_mipmap, hint_default_white;
uniform vec4 base_color : source_color = vec4(1.0);
uniform vec4 team_color : source_color = vec4(1.0);
uniform bool vertex_colors = false;
void fragment() {
    vec4 base = texture(base_tex, UV) * base_color;
    if (vertex_colors) { base *= COLOR; }
    float hi = max(max(base.r,base.g),base.b);
    float lo = min(min(base.r,base.g),base.b);
    float mask = smoothstep(0.50,0.80,lo)*(1.0-smoothstep(0.06,0.19,hi-lo));
    ALBEDO = mix(base.rgb,team_color.rgb*hi,mask);
    ROUGHNESS = 0.92;
}"""
    for i in range(22):
        var actor := Node3D.new()
        add_child(actor)
        var model := asset.instantiate() as Node3D
        actor.add_child(model)
        clear_anim(model)
        var sk := find_skeleton(model)
        if sk == null:
            model_error = "Original model missing skeleton"
            return
        var indices := PackedInt32Array()
        var correction: Array[Quaternion] = []
        for j in range(NAMES.size()):
            var id := sk.find_bone(NAMES[j])
            if id < 0:
                # Some importers prepend the armature name.
                for k in range(sk.get_bone_count()):
                    if sk.get_bone_name(k).to_lower().ends_with(NAMES[j]):
                        id = k
                        break
            if id < 0:
                model_error = "Missing bone: "+NAMES[j]
                return
            indices.append(id)
            var rest_world := (sk.global_basis.orthonormalized()*sk.get_bone_global_rest(id).basis.orthonormalized()).get_rotation_quaternion()
            var nr := AXIS*native_rest[j]*AXIS.inverse()
            correction.append(nr.inverse()*rest_world)
        bone_count = indices.size()
        apply_kit(model,0 if i<11 else 1)
        var shadow := MeshInstance3D.new()
        shadow.mesh = shadow_mesh
        shadow.material_override = shadow_material
        shadow.scale = Vector3(1.15,1.0,0.74)
        actor.add_child(shadow)
        actor.visible = false
        pool.append({"actor":actor,"sk":sk,"ids":indices,"correction":correction,"side":0 if i<11 else 1,"shadow":shadow,"from":[],"to":[],"start":0})
        if i%4==3:
            await get_tree().process_frame
    ready_models = true

func vec(packet: PackedByteArray, offset: int) -> Vector3:
    return Vector3(packet.decode_s32(offset),packet.decode_s32(offset+8),-packet.decode_s32(offset+4))/1000.0

func accept_pose(packet: PackedByteArray) -> void:
    if not ready_models or packet.is_empty():
        return
    if packet.size()<12 or packet.slice(0,4).get_string_from_ascii()!="HZP2":
        invalid_frames+=1
        return
    var seq := int(packet.decode_u32(4))
    if seq == stamp:
        return
    var count := int(packet[8])
    if count<1 or count>22 or packet[9]!=13 or packet.size()!=12+277*count:
        invalid_frames+=1
        return
    var data: Array[Dictionary] = []
    var seen := {}
    for i in range(count):
        var off := 12+277*i
        var id := int(packet.decode_u32(off))
        var side := int(packet[off+4])
        if side>1 or seen.has(id):
            invalid_frames+=1
            return
        seen[id]=true
        var positions: Array[Vector3] = []
        var rotations: Array[Quaternion] = []
        for j in range(13):
            positions.append(vec(packet,off+17+j*12))
            var qoff := off+173+j*8
            var q := Quaternion(packet.decode_s16(qoff)/32767.0,packet.decode_s16(qoff+2)/32767.0,packet.decode_s16(qoff+4)/32767.0,packet.decode_s16(qoff+6)/32767.0)
            if q.length_squared()<0.5 or q.length_squared()>1.5:
                invalid_frames+=1
                return
            rotations.append((AXIS*q.normalized()*AXIS.inverse()).normalized())
        data.append({"id":id,"side":side,"root":vec(packet,off+5),"positions":positions,"rotations":rotations})
    if stamp >= 0 and seq < stamp:
        history.clear()
        if not replay.is_empty():
            end_replay()
    live_blend_ms = clampf(float(seq-stamp),25.0,180.0) if stamp>=0 else 50.0
    stamp=seq
    frames_received+=1
    posed_players=count
    last_pose_ms=Time.get_ticks_msec()
    if latest_ball_stamp>=0:
        pose_ball_delta_ms=absi(seq-latest_ball_stamp)
    var sample: Dictionary = {"stamp":seq,"data":data,"ball":live_ball}
    history.append(sample)
    if history.size()>HISTORY_LIMIT:
        history.pop_front()
    if replay.is_empty():
        display_sample(sample)

func display_sample(sample: Dictionary, reset: bool = false) -> void:
    var data: Array = sample["data"]
    var seen: Dictionary = {}
    for item in data:
        seen[item.id]=true
    var wall_now := Time.get_ticks_msec()
    for id in actors.keys():
        if not seen.has(id):
            var old: Dictionary = actors[id]
            old.actor.visible=false
            old["from"]=[]
            old["to"]=[]
            actors.erase(id)
    for item in data:
        var id: int = item.id
        if not actors.has(id):
            for slot in pool:
                if slot.side==item.side and not slot.actor.visible:
                    actors[id]=slot
                    slot.actor.visible=true
                    break
        if not actors.has(id):
            continue
        var slot: Dictionary = actors[id]
        var old: Array = slot.to
        slot["from"]=old if not reset and not old.is_empty() else [item.root,item.positions,item.rotations]
        slot["to"]=[item.root,item.positions,item.rotations]
        slot["start"]=wall_now

func accept_snapshot(frame: Dictionary) -> void:
    latest_ball_stamp=int(frame.get("sim_ms",-1))
    if frame.has("ball"):
        var p: Array = frame.ball.get("pos",[0,0,0])
        live_ball=Vector3(float(p[0]),float(p[2]),-float(p[1]))
        if replay.is_empty():
            ball_target=live_ball
        if not ball.visible:
            ball.position=live_ball
            ball.visible=true

func cycle_camera() -> void:
    camera_mode=(camera_mode+1)%4
    camera_reset=true

func choose_player(direction: int) -> void:
    var ids: Array=actors.keys()
    ids.sort()
    if ids.is_empty():
        return
    if direction==0:
        var best: float=INF
        for id in ids:
            var a: Node3D=actors[id].actor
            var distance: float=a.position.distance_squared_to(ball.position)
            if distance<best:
                best=distance
                selected_id=int(id)
    else:
        var index: int=ids.find(selected_id)
        selected_id=int(ids[posmod(index+direction,ids.size())])
    camera_mode=3
    camera_reset=true

func toggle_replay() -> void:
    if not replay.is_empty():
        end_replay()
        return
    if history.size()<12:
        return
    # Freeze the last four seconds of accepted native pose samples.
    var cutoff: int=int(history.back()["stamp"])-4000
    for sample in history:
        if int(sample["stamp"])>=cutoff:
            replay.append(sample)
    if replay.size()<2:
        replay.clear()
        return
    replay_count+=1
    replay_cursor=1
    replay_clock=float(replay[0]["stamp"])
    replay_blend=0.0
    display_sample(replay[0],true)
    display_sample(replay[1])
    replay_ball_from=replay[0]["ball"]
    replay_ball_to=replay[1]["ball"]
    ball.position=replay_ball_from
    if not actors.has(selected_id):
        choose_player(0)
    camera_mode=3
    camera_reset=true

func end_replay() -> void:
    replay.clear()
    replay_cursor=0
    if not history.is_empty():
        display_sample(history.back(),true)
    ball_target=live_ball
    ball.position=live_ball
    camera_reset=true

func replay_step(delta: float) -> void:
    replay_clock+=delta*1000.0*replay_speed
    if replay_clock>=float(replay.back()["stamp"]):
        end_replay()
        return
    while replay_cursor+1<replay.size() and replay_clock>=float(replay[replay_cursor]["stamp"]):
        replay_cursor+=1
        display_sample(replay[replay_cursor])
        replay_ball_from=replay[replay_cursor-1]["ball"]
        replay_ball_to=replay[replay_cursor]["ball"]
    var before: float=float(replay[replay_cursor-1]["stamp"])
    var after: float=float(replay[replay_cursor]["stamp"])
    replay_blend=clampf((replay_clock-before)/maxf(1.0,after-before),0.0,1.0)

func view_status() -> String:
    var mode_names: Array[String]=["BROADCAST","LOW TV","FULL PITCH","PLAYER CLOSE-UP"]
    var selection: String="P"+str(selected_id) if selected_id>=0 else "AUTO"
    var playback: String="LIVE" if replay.is_empty() else "REPLAY 0.25x (engine stays live)"
    return mode_names[camera_mode]+" | "+selection+" | "+playback+" | Buffer "+str(history.size())

func _process(delta: float) -> void:
    if camera==null:
        return
    if not replay.is_empty():
        replay_step(delta)
    var now := Time.get_ticks_msec()
    for slot in actors.values():
        var target: Array=slot.to
        var previous: Array=slot.from
        if target.is_empty():
            continue
        var alpha: float = replay_blend if not replay.is_empty() else clampf(float(now-int(slot.start))/live_blend_ms,0,1)
        var actor: Node3D=slot.actor
        var sk: Skeleton3D=slot.sk
        var root: Vector3=previous[0].lerp(target[0],alpha)
        actor.position=root
        var shadow: MeshInstance3D=slot.shadow
        shadow.position=Vector3(0,0.018-root.y,0)
        var inverse := sk.global_transform.affine_inverse()
        var inv_rot := sk.global_basis.orthonormalized().get_rotation_quaternion().inverse()
        for j in range(13):
            var p: Vector3=previous[1][j].lerp(target[1][j],alpha)
            var q: Quaternion=previous[2][j].slerp(target[2][j],alpha)*slot.correction[j]
            var local := Transform3D(Basis(inv_rot*q),inverse*p)
            sk.set_bone_global_pose_override(slot.ids[j],local,1.0,true)
    if replay.is_empty():
        ball.position=ball.position.lerp(ball_target,1.0-exp(-delta*18.0))
    else:
        ball.position=replay_ball_from.lerp(replay_ball_to,replay_blend)
    var focus := Vector3(ball.position.x,0,ball.position.z)
    var eye := Vector3(0,23,29)
    var aim_height: float=0.6
    if camera_mode==1:
        eye=Vector3(0,12,17)
    elif camera_mode==2:
        eye=Vector3(0,49,60)
        focus=Vector3.ZERO
    elif camera_mode==3:
        if not actors.has(selected_id) and not actors.is_empty():
            choose_player(0)
        if actors.has(selected_id):
            var followed: Node3D=actors[selected_id].actor
            focus=Vector3(followed.position.x,0,followed.position.z)
        eye=Vector3(3.7,2.15,5.8)
        aim_height=0.92
    if camera_reset:
        cam_focus=focus
        camera_reset=false
    else:
        cam_focus=cam_focus.lerp(focus,1.0-exp(-delta*9.0))
    camera.position=cam_focus+eye
    camera.look_at(cam_focus+Vector3(0,aim_height,0),Vector3.UP)
