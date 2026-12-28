extends SceneTree
const R=preload("res://living_board/board_rules.gd")
var failures:=0
func check(p:bool,msg:String)->void:
	if not p:failures+=1;printerr("FAIL ",msg)
func invariants(r)->void:
	var seen:Dictionary={}
	for p in r.players:
		check(r.inside(p.pos),"in bounds")
		check(not seen.has(p.pos),"no overlaps")
		seen[p.pos]=true
	check(r.ball_owner>=0 and r.ball_owner<22,"valid owner")
	check(r.players.size()==22,"22 players")
	for d in r.dice:check(d>=1 and d<=6,"valid die")
func _initialize()->void:
	var total_goals:int=0
	var actions:Dictionary={}
	var scores:Array=[]
	for seed in range(1,41):
		var r=R.new();r.reset(seed)
		invariants(r)
		check(not r.perform({"kind":"move","id":9,"pos":Vector2i(-1,-1)}),"illegal move rejected")
		check(r.turn==0,"invalid action no time")
		while not r.ended:
			var a:Dictionary=r.choose_ai(seed%3)
			check(not a.is_empty(),"AI action")
			if a.is_empty():break
			actions[a.kind]=actions.get(a.kind,0)+1
			var before:int=r.turn
			check(r.perform(a),"legal action accepted")
			check(r.turn==before+1,"turn advances once")
			invariants(r)
		check(r.turn==60,"full time")
		check(r.legal(9).is_empty(),"no moves after full time")
		total_goals+=r.score[0]+r.score[1]
		scores.append(r.score)
	var a=R.new();a.reset(711)
	var b=R.new();b.reset(711)
	for i in 60:
		var ma:Dictionary=a.choose_ai(1)
		var mb:Dictionary=b.choose_ai(1)
		check(ma==mb,"deterministic AI")
		a.perform(ma);b.perform(mb)
		check(a.dice==b.dice and a.ball_owner==b.ball_owner and a.score==b.score,"seed repeatability")
	print("RULES: 40 matches, 2400 actions, goals=",total_goals," actions=",actions," failures=",failures)
	quit(failures)
