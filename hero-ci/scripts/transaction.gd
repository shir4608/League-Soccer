extends SceneTree
var failures:=0
func _initialize():call_deferred("run")
func check(ok:bool,why:String)->void:
	if not ok:failures+=1;printerr("FAIL ",why)
func run()->void:
	var args:=OS.get_cmdline_user_args()
	if args.size()!=1:quit(2);return
	var path:String=args[0]
	var game=load("res://main.tscn").instantiate();root.add_child(game);await process_frame
	game.app._show("patches");await process_frame
	var pm:Node=root.get_node("PatchManager")
	var before:=FileAccess.get_sha256("res://hero/app.gd")
	check(pm._version()=="0.0.23","base version")
	check(not ("error" in pm._inspect(path)),"manifest acceptance")
	pm._select(path);pm._install()
	check(pm._version()=="0.0.24","installed version")
	check(FileAccess.file_exists("res://hero/native_motion_lab.gd"),"lab installed")
	check(FileAccess.get_sha256("res://hero/app.gd")!=before,"route installed")
	pm._restore()
	check(pm._version()=="0.0.23","rollback version")
	check(not FileAccess.file_exists("res://hero/native_motion_lab.gd"),"lab removed")
	check(FileAccess.get_sha256("res://hero/app.gd")==before,"app restored verbatim")
	game.queue_free();await process_frame
	print("PATCH TRANSACTION failures ",failures);quit(0 if failures==0 else 1)
