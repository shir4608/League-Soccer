extends Control

var output: RichTextLabel
var last_report := ""
var probe: Object

func _ready() -> void:
    var margin := MarginContainer.new()
    margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    for edge in ["left", "right", "top", "bottom"]:
        margin.add_theme_constant_override("margin_" + edge, 24)
    add_child(margin)
    var column := VBoxContainer.new()
    column.add_theme_constant_override("separation", 12)
    margin.add_child(column)
    var title := Label.new()
    title.text = "HORIZON / EMBEDDED CORE 0.1"
    title.add_theme_font_size_override("font_size", 29)
    column.add_child(title)
    var sub := Label.new()
    sub.text = "Build #6 library | Load-only test | No external engine"
    sub.add_theme_font_size_override("font_size", 18)
    column.add_child(sub)
    output = RichTextLabel.new()
    output.bbcode_enabled = true
    output.size_flags_vertical = Control.SIZE_EXPAND_FILL
    output.add_theme_font_size_override("normal_font_size", 19)
    column.add_child(output)
    var buttons := HBoxContainer.new()
    column.add_child(buttons)
    var retry := Button.new()
    retry.text = "RUN LOAD TEST"
    retry.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    retry.custom_minimum_size.y = 56
    retry.pressed.connect(run_probe)
    buttons.add_child(retry)
    var copy := Button.new()
    copy.text = "COPY REPORT"
    copy.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    copy.pressed.connect(func(): DisplayServer.clipboard_set(last_report))
    buttons.add_child(copy)
    run_probe.call_deferred()

func run_probe() -> void:
    var r: Dictionary = {"loaded": false, "error": "EmbeddedProbe not registered"}
    if ClassDB.class_exists("EmbeddedProbe"):
        if probe == null:
            probe = ClassDB.instantiate("EmbeddedProbe")
        if probe != null:
            r = probe.call("inspect")
    var ok: bool = r.get("loaded", false) and r.get("snapshot_symbol", false) and r.get("entry_symbol", false) and r.get("jni_symbol", false) and r.get("snapshot_bytes", -1) == 0
    last_report = JSON.stringify(r, "  ")
    output.clear()
    output.append_text("[color=%s][b]%s[/b][/color]\n" % ["#7be2a1" if ok else "#ff947e", "LOAD PASS" if ok else "LOAD FAILED"])
    output.add_text(last_report + "\n\nSimulation intentionally NOT started. Stop the external companion before testing.")
    print("EMBEDDED_CORE_REPORT ", last_report)
