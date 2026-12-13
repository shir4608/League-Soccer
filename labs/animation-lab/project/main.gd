extends Control
var probe: Object
var pose_view: Node3D
var pose_status: Label
var replay_button: Button
const PoseView = preload("res://pose_view.gd")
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
var baseline_rss: int = 0
var peak_rss: int = 0
var stopped_rss: int = 0
var launch_ms: int = 0
var first_frame_ms: int = 0
var last_frame_ms: int = 0
var stop_ms: int = 0
var stopped_ms: int = 0
var first_sim_ms: int = 0
var last_sim_ms: int = 0
var received_frames: int = 0
var missed_samples: int = 0
var background_events: int = 0
var prepare_elapsed_ms: int = 0
var telemetry: Array = []
var previous_report: Dictionary = {}
var observed_state: int = 0
var last_checkpoint_ms: int = 0
var saved_report_path := "user://stability-report.json"
var end_button: Button
var test_finished := false
var cpu_previous_ticks: int = -1
var cpu_previous_ms: int = 0
var cpu_ticks_per_second: float = -1.0
var session_start_ms: int = 0

func _ready() -> void:
    layout_direction = Control.LAYOUT_DIRECTION_LTR
    root_dir = ProjectSettings.globalize_path("user://pose_v041")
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
    var viewport_box := SubViewportContainer.new()
    viewport_box.stretch = true
    viewport_box.size_flags_vertical = Control.SIZE_EXPAND_FILL
    col.add_child(viewport_box)
    var viewport := SubViewport.new()
    viewport.own_world_3d = true
    viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
    viewport_box.add_child(viewport)
    pose_view = PoseView.new()
    viewport.add_child(pose_view)
    pose_status = Label.new()
    pose_status.add_theme_font_size_override("font_size",15)
    col.add_child(pose_status)
    var controls := HBoxContainer.new()
    col.add_child(controls)
    for item in [["PREV PLAYER",-1],["NEAREST BALL",0],["NEXT PLAYER",1]]:
        var select_button := Button.new()
        select_button.text=str(item[0])
        select_button.custom_minimum_size.y=42
        select_button.size_flags_horizontal=Control.SIZE_EXPAND_FILL
        select_button.pressed.connect(pose_view.choose_player.bind(int(item[1])))
        controls.add_child(select_button)
    replay_button=Button.new()
    replay_button.text="REPLAY 0.25x"
    replay_button.custom_minimum_size.y=42
    replay_button.size_flags_horizontal=Control.SIZE_EXPAND_FILL
    replay_button.pressed.connect(pose_view.toggle_replay)
    controls.add_child(replay_button)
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
    var camera_button := Button.new()
    camera_button.text = "CAMERA"
    camera_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    camera_button.pressed.connect(pose_view.cycle_camera)
    buttons.add_child(camera_button)
    var copy := Button.new()
    copy.text = "COPY REPORT"
    copy.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    copy.pressed.connect(copy_report)
    buttons.add_child(copy)
    end_button = Button.new()
    end_button.text = "EXIT / REOPEN"
    end_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    end_button.disabled = true
    end_button.pressed.connect(func(): get_tree().quit())
    buttons.add_child(end_button)
    if FileAccess.file_exists(saved_report_path):
        var prev = JSON.parse_string(FileAccess.get_file_as_string(saved_report_path))
        if prev is Dictionary:
            previous_report = prev
    if ClassDB.class_exists("EmbeddedProbe"):
        probe = ClassDB.instantiate("EmbeddedProbe")
        report = probe.call("inspect")
        baseline_rss = int(report.get("process_rss_kb",0))
        peak_rss = baseline_rss
    start.disabled = not (report.get("run_symbol",false) and report.get("stop_symbol",false) and report.get("snapshot_symbol",false) and report.get("pose_symbol",false))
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
    prepare_elapsed_ms = Time.get_ticks_msec()-prepare_started_ms
    set_stage("ASSETS READY / calling native worker")
    var pending := FileAccess.open(pending_file,FileAccess.WRITE)
    if pending == null:
        set_stage("ERROR: cannot write crash marker")
        return
    pending.store_string(str(Time.get_ticks_msec()))
    pending.close()
    launch_ms = Time.get_ticks_msec()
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
    if stop_ms != 0 or probe == null:
        return
    report = probe.call("inspect")
    if int(report.get("state",0)) != 1:
        return
    stop_ms = Time.get_ticks_msec()
    probe.call("stop_match")
    stop.disabled = true
    set_stage("STOP REQUESTED / waiting for scheduler")
    save_report()

func _notification(what: int) -> void:
    if what == NOTIFICATION_WM_CLOSE_REQUEST:
        exit_requested = true
        if stop != null:
            request_stop()
        if probe == null:
            get_tree().quit()
    if what == NOTIFICATION_APPLICATION_PAUSED and probe != null and stop != null:
        background_events += 1
        if not stop.disabled:
            request_stop()
        save_report()

func _process(delta: float) -> void:
    if probe == null:
        return
    poll_clock += delta
    measure_clock += delta
    if poll_clock >= 0.04 and not test_finished:
        poll_clock = 0.0
        var raw: String = probe.call("read_snapshot")
        if not raw.is_empty():
            var parsed = JSON.parse_string(raw)
            if parsed is Dictionary and int(parsed.get("seq",-1)) != last_seq:
                var seq := int(parsed.get("seq",-1))
                if last_seq >= 0 and seq > last_seq+1:
                    missed_samples += seq-last_seq-1
                frame = parsed
                last_seq = seq
                var now := Time.get_ticks_msec()
                last_frame_ms = now
                last_sim_ms = int(frame.get("sim_ms",0))
                if first_frame_ms == 0:
                    first_frame_ms = now
                    first_sim_ms = last_sim_ms
                    set_stage("LIVE / first native snapshot")
                received_frames += 1
                updates += 1
                if not stop.disabled:
                    message = "LIVE / direct memory"
                pose_view.accept_snapshot(frame)
        pose_view.accept_pose(probe.call("read_pose"))
    if measure_clock >= 1.0:
        rate = roundi(updates/measure_clock)
        updates = 0
        measure_clock = 0.0
        report = probe.call("inspect")
        var state: int = report.get("state",0)
        var rss := int(report.get("process_rss_kb",0))
        peak_rss = maxi(peak_rss,rss)
        var now := Time.get_ticks_msec()
        var cpu_ticks := int(report.get("process_cpu_us",-1))
        if cpu_previous_ticks >= 0 and cpu_ticks >= cpu_previous_ticks and now > cpu_previous_ms:
            cpu_ticks_per_second = float(cpu_ticks-cpu_previous_ticks)/float(now-cpu_previous_ms)/10.0
        cpu_previous_ticks = cpu_ticks
        cpu_previous_ms = now
        if state == 1:
            telemetry.append({"elapsed_ms":now-launch_ms,"rss_kb":rss,"fps":Engine.get_frames_per_second(),"samples_per_second":rate,"process_cpu_percent":cpu_ticks_per_second,"sim_ms":last_sim_ms})
            if telemetry.size() > 180:
                telemetry.pop_front()
            if first_frame_ms != 0 and stop_ms == 0:
                if now-first_frame_ms >= 90000:
                    request_stop()
                elif now-last_frame_ms > 5000:
                    message = "WARNING / no fresh snapshot for 5 seconds"
            elif stop_ms != 0 and now-stop_ms > 15000:
                message = "STOP STILL PENDING / COPY REPORT"
            elif first_frame_ms == 0 and launch_ms != 0 and now-launch_ms > 45000:
                message = "STARTUP STILL PENDING / COPY REPORT"
            if now-last_checkpoint_ms >= 5000:
                last_checkpoint_ms = now
                save_report()
        if state >= 2:
            if not test_finished:
                stopped_ms = now
                stopped_rss = rss
                test_finished = true
                if state == 2 and FileAccess.file_exists(pending_file):
                    DirAccess.remove_absolute(ProjectSettings.globalize_path(pending_file))
                set_stage("STOPPED / exit and reopen for next test" if state == 2 else "ENGINE ERROR / copy report")
            stopped_rss = rss
            end_button.disabled = false
            stop.disabled = true
            if observed_state != state or now-last_checkpoint_ms >= 5000:
                last_checkpoint_ms = now
                save_report()
        observed_state = state
        refresh_status()
        if exit_requested and state != 1:
            get_tree().quit()

func refresh_status() -> void:
    if pose_status != null:
        pose_status.text = "Pose %d/22 | Bones %d | Invalid %d | %s\n%s" % [pose_view.posed_players,pose_view.bone_count,pose_view.invalid_frames,pose_view.model_error,pose_view.view_status()]
        if replay_button != null:
            replay_button.text = "RETURN LIVE" if not pose_view.replay.is_empty() else "REPLAY 0.25x"
            replay_button.disabled = pose_view.history.size()<12 and pose_view.replay.is_empty()
    status.text = "HORIZON / NATIVE ANIMATION 0.4.1 | "+message+"\n"
    status.text += "Players: %d | Score: %s | Match ms: %d | Samples/s: %d | FPS: %d | RSS: %.1f MiB" % [frame.get("players",[]).size(),str(frame.get("score",[0,0])),int(frame.get("match_ms",0)),rate,Engine.get_frames_per_second(),float(report.get("process_rss_kb",0))/1024.0]
    status.text += "\nPeak RSS: %.1f MiB | Frames: %d | Gaps: %d | Live: %.1fs | Auto-stop at 90s" % [peak_rss/1024.0,received_frames,missed_samples,float(maxi(0,last_frame_ms-first_frame_ms))/1000.0]

func make_report() -> Dictionary:
    var payload := report.duplicate()
    payload["lab_version"] = "0.4.1"
    payload["baseline_rss_kb"] = baseline_rss
    payload["peak_rss_kb"] = peak_rss
    payload["stopped_rss_kb"] = stopped_rss
    payload["preparation_ms"] = prepare_elapsed_ms
    payload["startup_to_first_frame_ms"] = first_frame_ms-launch_ms if first_frame_ms > 0 else -1
    payload["live_observed_ms"] = last_frame_ms-first_frame_ms if first_frame_ms > 0 else 0
    payload["sim_advanced_ms"] = last_sim_ms-first_sim_ms
    payload["stop_duration_ms"] = stopped_ms-stop_ms if stopped_ms > 0 and stop_ms > 0 else -1
    payload["stop_requested"] = stop_ms > 0
    payload["received_frames"] = received_frames
    payload["missed_snapshot_sequences"] = missed_samples
    payload["background_events"] = background_events
    payload["process_cpu_percent_last_interval"] = cpu_ticks_per_second
    payload["telemetry"] = telemetry
    payload["clean_stop"] = test_finished and int(report.get("state",0)) == 2
    payload["previous_test"] = {}
    for key in ["lab_version","clean_stop","peak_rss_kb","stopped_rss_kb","startup_to_first_frame_ms","stop_duration_ms","received_frames","live_observed_ms"]:
        if previous_report.has(key):
            payload["previous_test"][key] = previous_report[key]
    payload["previous_session_interrupted"] = recovered_crash
    payload["elapsed_preparation_ms"] = prepare_elapsed_ms
    payload["profile"] = "native_pose_HZP2_3D"
    payload["pose_frames"] = pose_view.frames_received
    payload["pose_players"] = pose_view.posed_players
    payload["pose_bones"] = pose_view.bone_count
    payload["pose_invalid"] = pose_view.invalid_frames
    payload["model_error"] = pose_view.model_error
    payload["visual_replay_count"] = pose_view.replay_count
    payload["pose_history_frames"] = pose_view.history.size()
    payload["selected_player_id"] = pose_view.selected_id
    payload["pose_ball_stamp_delta_ms"] = pose_view.pose_ball_delta_ms
    payload["native_library_baseline_run"] = 49094616937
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
    return payload

func save_report() -> void:
    var f := FileAccess.open(saved_report_path,FileAccess.WRITE)
    if f != null:
        f.store_string(JSON.stringify(make_report()))
        f.close()

func copy_report() -> void:
    if probe != null:
        report = probe.call("inspect")
    DisplayServer.clipboard_set(JSON.stringify(make_report(),"\t"))

