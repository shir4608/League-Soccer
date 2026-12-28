extends SceneTree
var failures:=0
func check(ok:bool,message:String)->void:
	if not ok:failures+=1;printerr("FAIL ",message)
func _initialize()->void:
	call_deferred("run")
func run()->void:
	await process_frame
	var pm=get_root().get_node("SourcePatchManager")
	var original:=FileAccess.get_file_as_bytes("res://foundation.gd")
	var zip:=ProjectSettings.globalize_path("res://../deliverables/Horizon-1.0.103-Living-Board-Foundation-Patch.zip")
	var result:Dictionary=pm._inspect(zip)
	check(not result.has("error"),"manager inspect "+str(result.get("error","OK")))
	pm.selected=zip
	pm._install()
	check(pm._version()=="1.0.103","version installed")
	check(FileAccess.file_exists("res://living_board/board_rules.gd"),"rules installed")
	var foundation=load("res://foundation.tscn").instantiate()
	root.add_child(foundation)
	await process_frame
	foundation.open_area("res://living_board/board_lab.gd")
	await process_frame
	check(is_instance_valid(foundation.active),"lab opens")
	if is_instance_valid(foundation.active):
		var lab=foundation.active
		check(lab.rules.players.size()==22,"22 players")
		lab._team_action()
		check(lab.rules.turn>=2,"team action plays")
		lab._toggle_mode()
		lab._simple("wait")
		await process_frame
		foundation.close_area()
		await process_frame
		check(foundation.active==null and foundation.home.visible,"back returns to foundation")
	foundation.queue_free()
	await process_frame
	check(pm._restore_files(),"rollback")
	check(pm._version()=="1.0.102.45","version restored")
	check(original==FileAccess.get_file_as_bytes("res://foundation.gd"),"original foundation restored")
	check(not FileAccess.file_exists("res://living_board/board_rules.gd"),"new rules removed")
	print("INSTALL AND UI TEST failures=",failures)
	quit(failures)
