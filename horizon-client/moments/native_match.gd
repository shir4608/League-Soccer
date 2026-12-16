extends Node
## Single-session adapter for the tested First Kickoff 0.2.2 GDExtension.
## Engine owns simulation. No generated positions or UDP in this route.
signal snapshot(packet: Dictionary)
signal touch_sent(seq: int, direction: Vector2, mask: int, mode: int, evolution: bool)
var probe: Object
var latest: Dictionary = {}
var inspection: Dictionary = {}
var message := "READY"
var trace: Array[String] = []
var root_dir := ""
var pending := "user://native_reunion_pending"
var busy := false
var attempted := false
var stopping := false
var ended := false
var cancelled := false
var previous_interrupted := false
var prepare_start := 0
var native_start := 0
var first_snapshot := 0
var last_seq := -1
var poll := 0.0
var last_raw := ""
var check := 0.0
var count := 0
var rate := 0.0
var elapsed_prepare := 0
var files_done := 0
var files_total := 0
var exit_requested := false
const EXTENSION_PATH := "res://bin/probe.gdextension"
const NATIVE_FILES := [EXTENSION_PATH, "res://bin/libembedded_probe_h39.so", "res://bin/libhz39.so", "res://native_runtime.zip"]
var load_diagnostics: Dictionary = {}
var motion_requested := 0
var motion_ack := -1
var motion_pose_protocol := 0
var motion_pose_last := -1
var motion_pose_count := 0
var motion_pose_hz := 0.0
var motion_read_count := 0
var motion_read_hz := 0.0
var motion_read_us := 0.0
var motion_json_us := 0.0
var motion_native_frame_us := -1
var motion_native_pose_us := -1
var motion_error := ""
var feel_match_minutes := 6
var feel_fast_input := true
var feel_udp: PacketPeerUDP
var feel_token := ""
var feel_local_seen := 0
var feel_local_seen_at := -10000
var feel_udp_sent := 0
var touch_mode := 1
# One requested layout per native process. Always write 0 for a normal match.
var moment_requested := 0

func select_moment(id: int) -> bool:
	if busy or attempted or exit_requested: return false
	if id < 0 or id > 4: return false
	moment_requested=id
	return true

func _prepare_moment() -> bool:
	var f := FileAccess.open(root_dir.path_join("horizon_moment.txt"),FileAccess.WRITE)
	if f==null: return false
	f.store_string(str(moment_requested)+"\n")
	var err := f.get_error()
	f.close()
	return err==OK


func _prepare_feel() -> bool:
	var duration := FileAccess.open(root_dir.path_join("horizon_match_minutes.txt"),FileAccess.WRITE)
	if duration==null: return false
	duration.store_string(str(feel_match_minutes)+"\n")
	duration.close()
	var endpoint := root_dir.path_join("horizon_input_endpoint.txt")
	if FileAccess.file_exists(endpoint): DirAccess.remove_absolute(endpoint)
	feel_udp=null
	feel_token=""
	if not feel_fast_input: return true
	var token := Crypto.new().generate_random_bytes(16).hex_encode()
	if token.length()!=32: return true
	var port := randi_range(49152,65535)
	var peer := PacketPeerUDP.new()
	if peer.connect_to_host("127.0.0.1",port)!=OK: return true
	var config := FileAccess.open(endpoint,FileAccess.WRITE)
	if config==null: return true
	config.store_string("%d %s\n" % [port,token])
	config.close()
	feel_udp=peer
	feel_token=token
	return true

func feel_route_status() -> String:
	if not feel_fast_input: return "FILE / SELECTED"
	if int(latest.get("feel_input_route",0))==1 and Time.get_ticks_msec()-feel_local_seen_at<300:
		return "LOCAL UDP / NATIVE ACK"
	return "FILE / FALLBACK"
var evolution_enabled := true
var touch_seq := 0
var touch_error := ""
var touch_writes := 0
var touch_last_sent := -1
var touch_swipe := false
var team_switch_request := 0
# Fluid I / II / III live settings
var fluid_enabled := true
var fluid_flow_enabled := true
var fluid_collective_enabled := true
var feel_gameplay_enabled := true

func set_feel_gameplay_enabled(value: bool) -> void:
	feel_gameplay_enabled=value
	if attempted and busy and not stopping: send_touch(Vector2.ZERO,0)
var fluid_collective_values: Array[int] = [65,55]
var fluid_values: Array[int] = [75,25,350]

func set_fluid_enabled(value: bool) -> void:
	fluid_enabled=value
	if attempted and busy and not stopping: send_touch(Vector2.ZERO,0)

func set_fluid_flow_enabled(value: bool) -> void:
	fluid_flow_enabled=value
	if attempted and busy and not stopping: send_touch(Vector2.ZERO,0)

func set_fluid_collective_enabled(value: bool) -> void:
	fluid_collective_enabled=value
	if attempted and busy and not stopping: send_touch(Vector2.ZERO,0)

func set_fluid_collective_value(index: int, value: int) -> void:
	if index<0 or index>=fluid_collective_values.size(): return
	fluid_collective_values[index]=clampi(value,0,100)
	if attempted and busy and not stopping: send_touch(Vector2.ZERO,0)

func set_fluid_value(index: int, value: int) -> void:
	if index<0 or index>=fluid_values.size(): return
	fluid_values[index]=clampi(value,[0,5,150][index],[100,60,700][index])
	if attempted and busy and not stopping: send_touch(Vector2.ZERO,0)

# Lab only: away-side defensive behavior, independent of match difficulty.
var defense_lab_enabled := true
var defense_values: Array[int] = [65,65,0,180]

func set_defense_lab_value(index: int, value: int) -> void:
	if index<0 or index>=defense_values.size(): return
	defense_values[index]=value
	if attempted and busy and not stopping: send_touch(Vector2.ZERO,0)

func set_defense_lab_enabled(value: bool) -> void:
	defense_lab_enabled=value
	if attempted and busy and not stopping: send_touch(Vector2.ZERO,0)
var match_difficulty := -1.0
var tactic_presets: Array[int] = [-1,-1]
var tactic_orders: Array = [[2,2,2,1,1,1,1,1,2,2,2,2],[2,2,2,1,1,1,1,1,2,2,2,2]]

func touch_supported() -> bool:
	return native_revision() in ["1.0.98","1.0.100"] and available()

func _write_touch(direction: Vector2, mask: int, swipe: bool = false) -> bool:
	var path := root_dir.path_join("horizon_touch.txt")
	var temp := path + ".tmp"
	touch_seq += 1
	# Engine XY pitch: Godot X / -Z, so screen down is negative engine Y.
	var d := direction.limit_length(1.0)
	var packet := "%d %d %.6f %.6f %d %d %d %.3f %d %d" % [touch_seq,touch_mode,d.x,-d.y,mask,1 if evolution_enabled else 0,1 if swipe else 0,match_difficulty,tactic_presets[0],tactic_presets[1]]
	for orders in tactic_orders:
		for value in orders: packet += " %d" % int(value)
	packet += " %d" % team_switch_request
	packet += " %d" % (1 if defense_lab_enabled else 0)
	for value in defense_values: packet += " %d" % value
	# Playground protocol slots reserved; mode is always zero.
	packet += " 0 0"
	packet += " %d %d %d %d %d" % [1 if fluid_enabled else 0,fluid_values[0],fluid_values[1],fluid_values[2],1 if fluid_flow_enabled else 0]
	packet += " %d %d %d" % [1 if fluid_collective_enabled else 0,fluid_collective_values[0],fluid_collective_values[1]]
	packet += " %d" % (1 if feel_gameplay_enabled else 0)
	var now := Time.get_ticks_msec()
	var accepted := int(latest.get("feel_input_local_accepted",0))
	if accepted>feel_local_seen:
		feel_local_seen=accepted
		feel_local_seen_at=now
	var local_ok := false
	if attempted and feel_fast_input and feel_udp!=null and not feel_token.is_empty():
		local_ok=feel_udp.put_packet((feel_token+" "+packet).to_utf8_buffer())==OK
		if local_ok: feel_udp_sent+=1
	# Do not suppress the file path until real native acknowledgement arrives.
	if local_ok and now-feel_local_seen_at<200:
		touch_last_sent=touch_seq
		touch_error=""
		touch_swipe=swipe
		touch_sent.emit(touch_seq,d,mask,touch_mode,evolution_enabled)
		return true
	var f := FileAccess.open(temp,FileAccess.WRITE)
	if f==null:
		touch_error="Touch control file open failed"
		return false
	f.store_string(packet+"\n")
	var err := f.get_error()
	f.close()
	if err != OK or DirAccess.rename_absolute(temp,path) != OK:
		touch_error = "Touch control file replace failed"
		return false
	touch_last_sent = touch_seq
	touch_writes += 1
	touch_error = ""
	touch_swipe=swipe
	touch_sent.emit(touch_seq,d,mask,touch_mode,evolution_enabled)
	return true

func send_touch(direction: Vector2, mask: int, swipe: bool = false) -> bool:
	if not touch_supported() or not attempted or not busy or stopping or ended: return false
	return _write_touch(direction,mask,swipe)

func set_touch_mode(value: int) -> void:
	touch_mode = clampi(value,0,2)
	if attempted and busy and not stopping: send_touch(Vector2.ZERO,0)


func set_evolution(value: bool) -> void:
	evolution_enabled=value
	if attempted and busy and not stopping: send_touch(Vector2.ZERO,0)

func native_revision() -> String:
	var descriptor := FileAccess.get_file_as_string(EXTENSION_PATH)
	if descriptor.contains("libh100.so"): return "1.0.100"
	if descriptor.contains("libhz98.so"): return "1.0.98"
	if descriptor.contains("libhz53.so"): return "1.0.53"
	if descriptor.contains("libhz43.so"): return "1.0.43"
	return "1.0.39"

func motion_supported() -> bool:
	return native_revision() in ["1.0.53", "1.0.98", "1.0.100"] and available()

func _write_motion_mode() -> bool:
	var path := root_dir.path_join("horizon_motion_hz.txt")
	var temp := path+".tmp"
	var f := FileAccess.open(temp,FileAccess.WRITE)
	if f == null:
		motion_error = "Cannot write native cadence control"
		return false
	f.store_string(str(motion_requested)+"\n")
	var err := f.get_error()
	f.close()
	if err != OK or DirAccess.rename_absolute(temp,path) != OK:
		motion_error = "Cannot replace native cadence control"
		return false
	motion_error = ""
	return true

func set_motion_hz(value: int) -> bool:
	if not value in [0,30,60,100] or not motion_supported(): return false
	var old := motion_requested
	motion_requested = value
	# Before the runtime is extracted the request is applied by begin().
	if attempted and busy and not _write_motion_mode():
		motion_requested = old
		return false
	return true

func motion_report() -> Dictionary:
	return {"requested_hz":motion_requested,"acknowledged_hz":motion_ack,"protocol":motion_pose_protocol,"pose_hz_wall":motion_pose_hz,"poll_hz_wall":motion_read_hz,"read_us_ema":motion_read_us,"json_us_ema":motion_json_us,"native_frame_us":motion_native_frame_us,"native_pose_us":motion_native_pose_us,"error":motion_error,"native_revision":native_revision()}


func inspect_native_files() -> Dictionary:
	var result := {}
	var paths := NATIVE_FILES
	if native_revision() == "1.0.100":
		paths = [EXTENSION_PATH,"res://bin/libembedded_probe_h100.so","res://bin/libh100.so","res://native_runtime.zip"]
	elif native_revision() == "1.0.98":
		paths = [EXTENSION_PATH,"res://bin/libembedded_probe_h98.so","res://bin/libhz98.so","res://native_runtime.zip"]
	elif native_revision() == "1.0.53":
		paths = [EXTENSION_PATH,"res://bin/libembedded_probe_h53.so","res://bin/libhz53.so","res://native_runtime.zip"]
	elif native_revision() == "1.0.43":
		paths = [EXTENSION_PATH,"res://bin/libembedded_probe_h43.so","res://bin/libhz43.so","res://native_runtime.zip"]
	for path in paths:
		var info := {"exists":FileAccess.file_exists(path),"size":-1}
		if info.exists:
			var f := FileAccess.open(path, FileAccess.READ)
			if f != null:
				info.size = f.get_length()
				f.close()
		result[path] = info
	return result

func initialize_probe() -> void:
	load_diagnostics = {"platform":OS.get_name(), "arm64":OS.has_feature("arm64"), "editor_feature":OS.has_feature("editor"), "debug_build":OS.is_debug_build(), "project_path":ProjectSettings.globalize_path("res://"), "loader_revision":native_revision(), "expected_core_soname":("libh100.so" if native_revision()=="1.0.100" else "libhz%s.so" % native_revision().get_slice(".",2)), "files":inspect_native_files(), "class_before":ClassDB.class_exists("EmbeddedProbe"), "extensions_before":Array(GDExtensionManager.get_loaded_extensions()), "load_result":-1, "load_status":"NOT_ATTEMPTED"}
	# Avoid loading twice, and never attempt Android ELF loading on desktop.
	if OS.get_name() == "Android" and not ClassDB.class_exists("EmbeddedProbe") and FileAccess.file_exists(EXTENSION_PATH):
		var code := GDExtensionManager.load_extension(EXTENSION_PATH)
		load_diagnostics.load_result = code
		var labels := ["OK", "FAILED", "ALREADY_LOADED", "NOT_LOADED", "NEEDS_RESTART"]
		load_diagnostics.load_status = labels[code] if code >= 0 and code < labels.size() else str(code)
	load_diagnostics["class_after"] = ClassDB.class_exists("EmbeddedProbe")
	load_diagnostics["extensions_after"] = Array(GDExtensionManager.get_loaded_extensions())
	if ClassDB.class_exists("EmbeddedProbe"):
		probe = ClassDB.instantiate("EmbeddedProbe")
		if probe != null:
			inspection = probe.call("inspect")
	if available():
		message = "Previous session interrupted — COPY REPORT or START MATCH" if previous_interrupted else "READY — First Kickoff 0.2.2"
	elif OS.get_name() != "Android":
		message = "NATIVE ANDROID ARM64 ONLY — COPY REPORT"
	elif probe != null:
		message = "NATIVE PROBE LOADED / ENGINE SYMBOLS MISSING — COPY REPORT"
	elif not FileAccess.file_exists(EXTENSION_PATH):
		message = "NATIVE EXTENSION DESCRIPTOR MISSING — COPY REPORT"
	elif int(load_diagnostics.load_result) == GDExtensionManager.LOAD_STATUS_NEEDS_RESTART:
		message = "NATIVE EXTENSION REQUIRES FULL EDITOR RESTART — COPY REPORT"
	else:
		message = "NATIVE LOAD " + str(load_diagnostics.load_status) + " / COPY REPORT"


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	root_dir = ProjectSettings.globalize_path("user://horizon_native_v022")
	previous_interrupted = FileAccess.file_exists(pending)
	initialize_probe()

func available() -> bool:
	return probe != null and inspection.get("run_symbol",false) and inspection.get("stop_symbol",false) and inspection.get("snapshot_symbol",false)

func stage(value: String) -> void:
	message = value
	trace.append("%d %s" % [Time.get_ticks_msec(),value])
	var f := FileAccess.open("user://native_reunion_trace.txt",FileAccess.WRITE)
	if f != null: f.store_string("\n".join(trace))

func begin() -> void:
	if not available() or busy or attempted or exit_requested: return
	busy = true
	get_tree().auto_accept_quit = false
	cancelled = false
	ended = false
	stopping = false
	latest.clear()
	last_seq = -1
	prepare_start = Time.get_ticks_msec()
	stage("PREPARING ORIGINAL ENGINE ASSETS")
	await get_tree().process_frame
	var error: String = await extract_runtime()
	elapsed_prepare = Time.get_ticks_msec()-prepare_start
	if not error.is_empty() or cancelled:
		busy = false
		get_tree().auto_accept_quit = true
		if exit_requested: get_tree().quit()
		stage("PREPARATION CANCELLED" if cancelled else error)
		return
	# Always initialize control before the native thread starts; stale requests
	# from a previous session must not silently enable the experimental mode.
	if motion_supported() and not _write_motion_mode():
		busy = false
		get_tree().auto_accept_quit = true
		stage("ERROR: "+motion_error)
		return
	if not _prepare_moment():
		busy=false
		get_tree().auto_accept_quit=true
		stage("ERROR: cannot save Moments selection")
		return
	if not _prepare_feel():
		busy=false
		get_tree().auto_accept_quit=true
		stage("ERROR: cannot save match duration")
		return
	if touch_supported() and not _write_touch(Vector2.ZERO,0):
		busy = false
		get_tree().auto_accept_quit = true
		stage("ERROR: "+touch_error)
		return
	var f := FileAccess.open(pending,FileAccess.WRITE)
	if f == null:
		busy = false
		get_tree().auto_accept_quit = true
		stage("ERROR: cannot write session marker")
		return
	f.store_string(str(Time.get_ticks_msec()))
	f.close()
	attempted = true # native core explicitly permits ONE run per process
	previous_interrupted = false
	native_start = Time.get_ticks_msec()
	stage("STARTING ORIGINAL LEAGUE-SOCCER / WAITING FOR KICKOFF")
	if not bool(probe.call("start_match",root_dir)):
		busy = false
		get_tree().auto_accept_quit = true
		ended = true
		stage("NATIVE START REJECTED — COPY REPORT; reopen Godot game")

func extract_runtime() -> String:
	var marker := root_dir.path_join(".ready-v022-reunion")
	if FileAccess.file_exists(marker) and FileAccess.file_exists(root_dir.path_join("databases/default/database.sqlite")) and FileAccess.file_exists(root_dir.path_join("football.config")):
		return ""
	var source := FileAccess.open("res://native_runtime.zip",FileAccess.READ)
	var target := FileAccess.open("user://horizon_native_runtime_local.zip",FileAccess.WRITE)
	if source == null or target == null: return "ERROR: cannot copy native_runtime.zip"
	var total := source.get_length()
	var copied := 0
	while copied < total:
		if cancelled: return "CANCELLED"
		var chunk := source.get_buffer(mini(1048576,total-copied))
		if chunk.is_empty(): return "ERROR: incomplete native runtime archive"
		target.store_buffer(chunk)
		if target.get_error() != OK: return "ERROR: writing native runtime archive"
		copied += chunk.size()
		message = "COPYING RUNTIME %d%%" % int(100.0*copied/maxi(total,1))
		await get_tree().process_frame
		if Time.get_ticks_msec()-prepare_start > 180000: return "ERROR: runtime copy exceeded 180s"
	source.close()
	target.close()
	var zip := ZIPReader.new()
	if zip.open("user://horizon_native_runtime_local.zip") != OK: return "ERROR: cannot open runtime copy"
	var names := zip.get_files()
	files_total = names.size()
	files_done = 0
	for name in names:
		if cancelled:
			zip.close()
			return "CANCELLED"
		if name.begins_with("/") or name.contains("\\") or name.contains(":") or name.split("/").has(".."):
			zip.close()
			return "ERROR: invalid runtime archive path"
		if name.ends_with("/"): continue
		var dest := root_dir.path_join(name)
		if DirAccess.make_dir_recursive_absolute(dest.get_base_dir()) != OK:
			zip.close()
			return "ERROR: cannot create runtime directory"
		var out := FileAccess.open(dest,FileAccess.WRITE)
		if out == null:
			zip.close()
			return "ERROR: cannot write "+name
		out.store_buffer(zip.read_file(name))
		var err := out.get_error()
		out.close()
		if err != OK:
			zip.close()
			return "ERROR: writing "+name
		files_done += 1
		if files_done % 8 == 0:
			message = "EXTRACTING RUNTIME %d/%d" % [files_done,files_total]
			await get_tree().process_frame
		if Time.get_ticks_msec()-prepare_start > 180000:
			zip.close()
			return "ERROR: extraction exceeded 180s"
	zip.close()
	DirAccess.remove_absolute(ProjectSettings.globalize_path("user://horizon_native_runtime_local.zip"))
	for required in ["football.config","databases/default/database.sqlite","media/objects/helpers/green.png","media/shaders/noise.png","media/fonts/alegreya/AlegreyaSansSC-ExtraBold.ttf"]:
		if not FileAccess.file_exists(root_dir.path_join(required)): return "ERROR: missing runtime file "+required
	var ready := FileAccess.open(marker,FileAccess.WRITE)
	if ready == null: return "ERROR: cannot mark runtime ready"
	ready.store_string("original-0.2.2")
	ready.close()
	return ""

func request_stop() -> void:
	if busy and not attempted:
		cancelled = true
		stage("CANCELLING PREPARATION")
	elif busy and attempted and not stopping and probe != null:
		if touch_supported(): send_touch(Vector2.ZERO,0)
		stopping = true
		probe.call("stop_match")
		stage("STOP REQUESTED / waiting for native scheduler")

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_PAUSED:
		request_stop()
	if what == NOTIFICATION_WM_CLOSE_REQUEST and busy:
		exit_requested = true
		request_stop()

func _process(delta: float) -> void:
	if probe == null or not attempted or ended: return
	poll += delta
	check += delta
	# Original retains the prior 16 ms poll gate. High mode polls once per
	# rendered frame; effective wall-clock frequency cannot exceed render FPS.
	if poll >= 0.016 or motion_requested != 0 or motion_ack > 0:
		poll = fmod(poll,0.016)
		var read_start := Time.get_ticks_usec()
		var raw: String = probe.call("read_snapshot")
		motion_read_us = lerpf(motion_read_us,float(Time.get_ticks_usec()-read_start),0.15)
		motion_read_count += 1
		if not raw.is_empty() and raw != last_raw:
			last_raw = raw
			var json_start := Time.get_ticks_usec()
			var parsed: Variant = JSON.parse_string(raw)
			motion_json_us = lerpf(motion_json_us,float(Time.get_ticks_usec()-json_start),0.15)
			if parsed is Dictionary and int(parsed.get("schema",0)) == 1 and parsed.get("players",[]) is Array and parsed.get("players",[]).size() == 22:
				motion_ack = int(parsed.get("hz_mode",-1))
				motion_native_frame_us = int(parsed.get("hz_frame_us",-1))
				motion_native_pose_us = int(parsed.get("hz_pose_us",-1))
				motion_pose_protocol = int(parsed.get("pose_v",0))
				var pose_stamp := int(parsed.get("pose_ms",-1))
				var new_pose := pose_stamp > motion_pose_last
				if new_pose:
					motion_pose_last = pose_stamp
					motion_pose_count += 1
				var seq := int(parsed.get("seq",-1))
				if seq > last_seq:
					last_seq = seq
					latest = parsed
					count += 1
					if first_snapshot == 0:
						first_snapshot = Time.get_ticks_msec()
						stage("LIVE NATIVE FOOTBALL / 22 PLAYERS")
					snapshot.emit(latest)
				elif seq == last_seq and new_pose and (motion_requested != 0 or motion_ack > 0):
					# A new pose can arrive independently of a world-state snapshot.
					latest = parsed
					snapshot.emit(latest)
	if check >= 1.0:
		rate = float(count)/check
		motion_pose_hz = float(motion_pose_count)/check
		motion_read_hz = float(motion_read_count)/check
		motion_pose_count = 0
		motion_read_count = 0
		count = 0
		check = 0.0
		inspection = probe.call("inspect")
		var state := int(inspection.get("state",0))
		if state >= 2:
			busy = false
			get_tree().auto_accept_quit = true
			ended = true
			stopping = false
			if FileAccess.file_exists(pending): DirAccess.remove_absolute(ProjectSettings.globalize_path(pending))
			stage("STOPPED — restart game process for another match" if state == 2 else "NATIVE ENGINE ERROR — COPY REPORT")
			if exit_requested: get_tree().quit()

func get_report() -> Dictionary:
	if probe != null: inspection = probe.call("inspect")
	var payload := inspection.duplicate()
	payload["moment_requested"] = moment_requested
	payload["moment_id"] = int(latest.get("moment_id",0))
	payload["moment_carrier"] = int(latest.get("moment_carrier",-1))
	payload["motion_sync"] = motion_report()
	payload["touch_control"] = {"requested_mode":touch_mode,"native_mode":latest.get("touch_mode",-1),"ack":latest.get("touch_ack",-1),"sent":touch_last_sent,"writes":touch_writes,"selected":latest.get("touch_player",-1),"protocol":latest.get("touch_v",0),"isolation_active":latest.get("touch_isolated",false),"can_call":latest.get("touch_can_call",false),"isolation_field_present":latest.has("touch_isolated"),"error":touch_error}
	payload["controls_100"] = {"controls_protocol":latest.get("controls_v",0),"tactics_protocol":latest.get("tactics_v",0),"difficulty_requested":match_difficulty,"difficulty_native":latest.get("match_difficulty"),"presets_requested":tactic_presets,"presets_native":latest.get("tactic_presets"),"orders_requested":tactic_orders,"action_button":latest.get("action_button"),"action_power":latest.get("action_power"),"action_swipe":latest.get("action_swipe"),"action_aim":latest.get("action_aim"),"player_stamina":latest.get("player_stamina"),"player_fitness":latest.get("player_fitness")}
	payload["feel"]={"duration_requested":feel_match_minutes,"duration_native":latest.get("feel_match_minutes",0),"clock_ratio":latest.get("feel_clock_ratio",0),"input_route":feel_route_status(),"udp_sent":feel_udp_sent,"udp_accepted":latest.get("feel_input_local_accepted",0),"next_switch":latest.get("feel_next_switch",-1)}
	payload["feel_gameplay"]={"requested":feel_gameplay_enabled,"protocol":latest.get("feel_gameplay_v",0),"active":latest.get("feel_gameplay_active",false)}
	payload["fluid"] = {"requested":fluid_enabled,"values":fluid_values.duplicate(),"protocol":latest.get("fluid_v",0),"active":latest.get("fluid_active",false),"native_values":latest.get("fluid_values",[]),"target":latest.get("fluid_target",-2),"cross":latest.get("fluid_cross",false),"solver_us":latest.get("fluid_solver_us",0),"aim":latest.get("fluid_aim",[])}
	payload["fluid_flow"] = {"requested":fluid_flow_enabled,"protocol":latest.get("fluid_flow_v",0),"active":latest.get("fluid_flow_active",false),"attempts":latest.get("fluid_flow_attempts",0),"selected":latest.get("fluid_flow_selected",0),"select_us":latest.get("fluid_flow_select_us",0)}
	payload["fluid_collective"] = {"requested":fluid_collective_enabled,"values":fluid_collective_values.duplicate(),"protocol":latest.get("fluid_collective_v",0),"active":latest.get("fluid_collective_active",false),"native_values":latest.get("fluid_collective_values",[]),"carrier":latest.get("fluid_collective_carrier",-1),"passer":latest.get("fluid_collective_passer",-1),"roles":latest.get("fluid_collective_ids",[]),"changes":latest.get("fluid_collective_changes",0)}
	payload["defense_lab"] = {"requested":defense_lab_enabled,"requested_values":defense_values.duplicate(),"native_protocol":latest.get("defense_lab_v",0),"active":latest.get("defense_lab_active",false),"native_values":latest.get("defense_lab_values",[])}
	payload["evolution"] = {"requested":evolution_enabled,"active":latest.get("evolution_active",false),"protocol":latest.get("evolution_v",0),"tempo":latest.get("rhythm_tempo",[]),"phase":latest.get("rhythm_phase",[]),"opportunity":latest.get("rhythm_opportunity",[]),"shot_charging":latest.get("shot_charging",false),"shot_charge":latest.get("shot_charge",0.0)}
	var recorder := get_node_or_null("/root/FlightRecorder")
	if recorder != null: payload["flight_recorder"] = recorder.summary()
	payload["native_load_diagnostics"] = load_diagnostics.duplicate(true)
	payload["native_files_now"] = inspect_native_files()
	var log_path := "user://logs/godot.log"
	if FileAccess.file_exists(log_path):
		var log := FileAccess.open(log_path, FileAccess.READ)
		if log != null:
			log.seek(maxi(0, log.get_length()-16000))
			payload["godot_log_tail"] = log.get_buffer(16000).get_string_from_utf8()
	payload.merge({"message":message,"previous_session_interrupted":previous_interrupted,"attempted":attempted,"busy":busy,"ended":ended,"players":latest.get("players",[]).size(),"last_seq":last_seq,"match_ms":latest.get("match_ms",0),"samples_per_second":rate,"elapsed_preparation_ms":elapsed_prepare,"native_start_to_first_snapshot_ms":first_snapshot-native_start if first_snapshot > 0 else -1,"runtime_files":files_done,"runtime_total":files_total,"stage_trace":trace,"godot":Engine.get_version_info().string,"platform":OS.get_name()},true)
	var path := root_dir.path_join("log.txt")
	if FileAccess.file_exists(path):
		var f := FileAccess.open(path,FileAccess.READ)
		if f != null:
			f.seek(maxi(0,f.get_length()-12000))
			payload["native_log_tail"] = f.get_buffer(12000).get_string_from_utf8()
	return payload
