extends Control
var probe: Object
var status: Label
var start: Button
var stop: Button
var frame: Dictionary = {}
var report: Dictionary = {}
var last_seq: int = -1
var updates: int = 0
var rate: int = 0
var poll_clock: float = 0.0
var measure_clock: float = 0.0
var exit_requested: bool = false
var root_dir: String = ""
var message: String = "READY / single-session diagnostic"
var launch_requested := false
var stage_trace: Array[String] = []
var extracted_count := 0
var archive_count := 0
var prepare_started_ms := 0
var pending_file := "user://native_attempt_pending"
var recovered_crash := false

func _ready() -> void:
    layout_direction = Control.LAYOUT_DIRECTION_LTR
    root_dir = ProjectSettings.globalize_path("user://kickoff_v022")
    var margin := MarginContainer.new()
    margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    for side in ["left","right","top","bottom"]:
        margin.add_theme_constant_override("margin_"+side,12)
    add_child(margin)
    var col := VBoxContainer.new()
    margin.add_child(col)
    status = Label.new()
    status.add_theme_font_size_override("font_size",17)
    col.add_child(status)
    var space := Control.new()
    space.size_flags_vertical = Control.SIZE_EXPAND_FILL
    col.add_child(space)
    var buttons := HBoxContainer.new()
    col.add_child(buttons)
    start = Button.new()
    start.text = "START MATCH"
    start.custom_minimum_size.y = 52
    start.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    start.action_mode = BaseButton.ACTION_MODE_BUTTON_PRESS
    start.pressed.connect(begin_match)
    buttons.add_child(start)
    stop = Button.new()
    stop.text = "STOP"
    stop.disabled = true
    stop.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    stop.pressed.connect(request_stop)
    buttons.add_child(stop)
    var copy := Button.new()
    copy.text = "COPY REPORT"
    copy.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    copy.pressed.connect(copy_report)
    buttons.add_child(copy)
    if ClassDB.class_exists("EmbeddedProbe"):
        probe = ClassDB.instantiate("EmbeddedProbe")
        report = probe.call("inspect")
    start.disabled = not (report.get("run_symbol",false) and report.get("stop_symbol",false) and report.get("snapshot_symbol",false))
    if start.disabled:
        message = "LOAD FAILED / copy report"
    refresh_status()
    if not start.disabled:
        if FileAccess.file_exists(pending_file):
            recovered_crash = true
            set_stage("PREVIOUS NATIVE SESSION INTERRUPTED / COPY REPORT before retry")
        else:
            set_stage("READY / automatic kickoff in 2 seconds")
            get_tree().create_timer(2.0).timeout.connect(begin_match)

func set_stage(value: String) -> void:
    message = value
    stage_trace.append(str(Time.get_ticks_msec())+" "+value)
    var f := FileAccess.open("user://kickoff_trace.txt",FileAccess.WRITE)
    if f != null:
        f.store_string("\n".join(stage_trace))
        f.close()
    refresh_status()

func begin_match() -> void:
    if launch_requested or start.disabled or exit_requested:
        return
    launch_requested = true
    recovered_crash = false
    prepare_started_ms = Time.get_ticks_msec()
    start.disabled = true
    set_stage("START RECEIVED / preparing assets")
    await get_tree().process_frame
    var error: String = await extract_runtime()
    if error != "":
        set_stage(error)
        launch_requested = false
        start.disabled = false
        return
    set_stage("ASSETS READY / calling native worker")
    var pending := FileAccess.open(pending_file,FileAccess.WRITE)
    if pending == null:
        set_stage("ERROR: cannot write crash marker")
        return
    pending.store_string(str(Time.get_ticks_msec()))
    pending.close()
    if probe.call("start_match",root_dir):
        stop.disabled = false
        set_stage("STARTING / waiting for native kickoff")
    else:
        set_stage("ERROR: native start rejected")

func extract_runtime() -> String:
    var marker := root_dir.path_join(".ready-v02")
    if FileAccess.file_exists(marker) and FileAccess.file_exists(root_dir.path_join("databases/default/database.sqlite")):
        return ""
    var zip := ZIPReader.new()
    set_stage("COPYING archive to local storage (sequential)")
    var source := FileAccess.open("res://runtime.zip",FileAccess.READ)
    var local := FileAccess.open("user://runtime-local.zip",FileAccess.WRITE)
    if source == null or local == null:
        return "ERROR: could not copy runtime archive"
    var total := source.get_length()
    var copied := 0
    while copied < total:
        var chunk := source.get_buffer(mini(1048576,total-copied))
        if chunk.is_empty():
            return "ERROR: incomplete archive copy"
        local.store_buffer(chunk)
        if local.get_error() != OK:
            return "ERROR: archive copy write failed"
        copied += chunk.size()
        message = "COPY ARCHIVE %d%%" % int(100.0*copied/maxi(total,1))
        refresh_status()
        await get_tree().process_frame
        if Time.get_ticks_msec()-prepare_started_ms > 120000:
            return "ERROR: preparation exceeded 120 seconds"
    source.close()
    local.close()
    set_stage("OPENING local runtime.zip")
    var zip_error := zip.open("user://runtime-local.zip")
    if zip_error != OK:
        return "ERROR: runtime archive open code "+str(zip_error)
    var names := zip.get_files()
    archive_count = names.size()
    extracted_count = 0
    for name in names:
        if name.begins_with("/") or name.split("/").has(".."):
            zip.close()
            return "ERROR: invalid archive path"
        if name.ends_with("/"):
            continue
        var dest := root_dir.path_join(name)
        if DirAccess.make_dir_recursive_absolute(dest.get_base_dir()) != OK:
            zip.close()
            return "ERROR: cannot create runtime folder"
        var file := FileAccess.open(dest,FileAccess.WRITE)
        if file == null:
            zip.close()
            return "ERROR: cannot write "+name
        var bytes := zip.read_file(name)
        file.store_buffer(bytes)
        var write_error := file.get_error()
        file.close()
        if write_error != OK:
            zip.close()
            return "ERROR: write code "+str(write_error)+" "+name
        extracted_count += 1
        if Time.get_ticks_msec()-prepare_started_ms > 120000:
            zip.close()
            return "ERROR: preparation exceeded 120 seconds"
        if extracted_count % 16 == 0:
            message = "EXTRACTING %d / %d" % [extracted_count,archive_count]
            refresh_status()
            await get_tree().process_frame
    zip.close()
    DirAccess.remove_absolute(ProjectSettings.globalize_path("user://runtime-local.zip"))
    for required in ["football.config","databases/default/database.sqlite","media/objects/helpers/green.png","media/shaders/noise.png","media/fonts/alegreya/AlegreyaSansSC-ExtraBold.ttf"]:
        if not FileAccess.file_exists(root_dir.path_join(required)):
            return "ERROR: missing "+required
    var ready_file := FileAccess.open(marker,FileAccess.WRITE)
    if ready_file == null:
        return "ERROR: cannot write marker"
    ready_file.store_string("v02")
    ready_file.close()
    return ""

func request_stop() -> void:
    if probe != null:
        probe.call("stop_match")
    stop.disabled = true
    message = "STOP REQUESTED / waiting for scheduler"

func _notification(what: int) -> void:
    if what == NOTIFICATION_WM_CLOSE_REQUEST:
        exit_requested = true
        if stop != null:
            request_stop()
        if probe == null:
            get_tree().quit()
    if what == NOTIFICATION_APPLICATION_PAUSED and probe != null and not stop.disabled:
        request_stop()

func _process(delta: float) -> void:
    if probe == null:
        return
    poll_clock += delta
    measure_clock += delta
    if poll_clock >= 0.04:
        poll_clock = 0.0
        var raw: String = probe.call("read_snapshot")
        if not raw.is_empty():
            var parsed = JSON.parse_string(raw)
            if parsed is Dictionary and int(parsed.get("seq",-1)) != last_seq:
                frame = parsed
                last_seq = int(parsed.get("seq",-1))
                updates += 1
                if not stop.disabled:
                    message = "LIVE / direct memory"
                queue_redraw()
    if measure_clock >= 1.0:
        rate = roundi(updates/measure_clock)
        updates = 0
        measure_clock = 0.0
        report = probe.call("inspect")
        var state: int = report.get("state",0)
        if state >= 2:
            if FileAccess.file_exists(pending_file):
                DirAccess.remove_absolute(ProjectSettings.globalize_path(pending_file))
            message = "STOPPED / reopen app for another session" if state == 2 else "ENGINE ERROR / copy report"
            stop.disabled = true
        refresh_status()
        if exit_requested and state != 1:
            get_tree().quit()

func refresh_status() -> void:
    status.text = "HORIZON / FIRST KICKOFF 0.2.2 | "+message+"\n"
    status.text += "Players: %d | Score: %s | Match ms: %d | Samples/s: %d | FPS: %d | RSS: %.1f MiB" % [frame.get("players",[]).size(),str(frame.get("score",[0,0])),int(frame.get("match_ms",0)),rate,Engine.get_frames_per_second(),float(report.get("process_rss_kb",0))/1024.0]

func copy_report() -> void:
    if probe != null:
        report = probe.call("inspect")
    var payload := report.duplicate()
    payload["previous_session_interrupted"] = recovered_crash
    payload["elapsed_preparation_ms"] = Time.get_ticks_msec()-prepare_started_ms if prepare_started_ms > 0 else 0
    payload["last_seq"] = last_seq
    payload["match_ms"] = frame.get("match_ms",0)
    payload["players"] = frame.get("players",[]).size()
    payload["samples_per_second"] = rate
    payload["message"] = message
    payload["launch_requested"] = launch_requested
    payload["archive_count"] = archive_count
    payload["extracted_count"] = extracted_count
    payload["stage_trace"] = stage_trace
    var log_path := root_dir.path_join("log.txt")
    if FileAccess.file_exists(log_path):
        var f := FileAccess.open(log_path,FileAccess.READ)
        if f != null:
            f.seek(maxi(0,f.get_length()-12000))
            payload["native_log_tail"] = f.get_buffer(12000).get_string_from_utf8()
    DisplayServer.clipboard_set(JSON.stringify(payload,"\t"))

func _draw() -> void:
    var pitch := Rect2(Vector2(24,80),Vector2(maxf(1,size.x-48),maxf(1,size.y-155)))
    draw_rect(pitch,Color("#174936"))
    draw_rect(pitch,Color("#a9c7b4"),false,2)
    draw_line(Vector2(pitch.get_center().x,pitch.position.y),Vector2(pitch.get_center().x,pitch.end.y),Color("#a9c7b4"),2)
    draw_arc(pitch.get_center(),pitch.size.y*0.13,0,TAU,48,Color("#a9c7b4"),2)
    for player in frame.get("players",[]):
        var point: Array = player.get("pos",[0,0,0])
        draw_circle(to_pitch(point,pitch),6.0,Color("#53b7ff") if int(player.get("team",0))==0 else Color("#ff855f"))
    if frame.has("ball"):
        draw_circle(to_pitch(frame["ball"].get("pos",[0,0,0]),pitch),4.0,Color.WHITE)

func to_pitch(point: Array,pitch: Rect2) -> Vector2:
    return pitch.position + Vector2(clampf(float(point[0])/110.0+0.5,0,1)*pitch.size.x,clampf(float(point[1])/72.0+0.5,0,1)*pitch.size.y)
