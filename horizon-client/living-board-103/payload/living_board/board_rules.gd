extends RefCounted
## Original rules for a standalone tactical football experiment.
const W:=15
const H:=9
const MAX_TURNS:=60
const DIRECTIONS: Array[Vector2i]=[Vector2i(1,0),Vector2i(1,-1),Vector2i(0,-1),Vector2i(-1,0),Vector2i(-1,1),Vector2i(0,1)]
var players:Array[Dictionary]=[]
var ball_owner:int=9
var side:int=0
var turn:int=0
var score:Array[int]=[0,0]
var logs:Array[String]=[]
var dice:Array[int]=[]
var rng:=RandomNumberGenerator.new()
var seed_value:int=0
var ended:bool=false

func reset(value:int=1)->void:
	seed_value=value
	rng.seed=value
	turn=0; side=0; score=[0,0]; ended=false; logs=[]; dice=[]
	_kickoff(0)
	logs.append("Kickoff — Blue attack")

func _kickoff(team:int)->void:
	players.clear()
	var formation:Array[Vector2i]=[Vector2i(1,4),Vector2i(3,1),Vector2i(3,3),Vector2i(3,5),Vector2i(3,7),Vector2i(5,2),Vector2i(5,4),Vector2i(5,6),Vector2i(6,1),Vector2i(7,4),Vector2i(6,7)]
	for t in 2:
		for i in 11:
			var pos:Vector2i=formation[i]
			if t==1: pos=Vector2i(W-1-pos.x,H-1-pos.y)
			if i==9 and t!=team: pos.x=8 if t==1 else 6
			players.append({"id":t*11+i,"team":t,"pos":pos,"pace":2+int(i%3==2 or i==9),"tech":2+i%3,"power":2+(i+1)%3,"tackle":4 if i>=1 and i<=4 else 2,"keeper":i==0})
	# Center cannot contain both strikers.
	ball_owner=team*11+9
	side=team

func inside(p:Vector2i)->bool:
	return p.x>=0 and p.x<W and p.y>=0 and p.y<H

func axial(p:Vector2i)->Vector2i:
	return Vector2i(p.x,p.y-int((p.x-(p.x&1))/2.0))

func offset(a:Vector2i)->Vector2i:
	return Vector2i(a.x,a.y+int((a.x-(a.x&1))/2.0))

func distance(a:Vector2i,b:Vector2i)->int:
	var d:=axial(a)-axial(b)
	return maxi(absi(d.x),maxi(absi(d.y),absi(d.x+d.y)))

func at(p:Vector2i)->int:
	for pl in players:
		if pl.pos==p:return pl.id
	return -1

func reachable(id:int)->Array[Vector2i]:
	var out:Array[Vector2i]=[]
	if id<0 or id>=22:return out
	var start:Vector2i=players[id].pos
	var limit:int=players[id].pace if id!=ball_owner else maxi(1,players[id].pace-1)
	var seen:Dictionary={start:0}
	var queue:Array[Vector2i]=[start]
	while not queue.is_empty():
		var p:Vector2i=queue.pop_front()
		var depth:int=seen[p]
		if depth>=limit:continue
		for dir in DIRECTIONS:
			var q:=offset(axial(p)+dir)
			if inside(q) and not seen.has(q) and at(q)==-1:
				seen[q]=depth+1;out.append(q);queue.append(q)
	return out

func pressure(p:Vector2i,team:int)->int:
	var n:=0
	for pl in players:
		if pl.team!=team and distance(p,pl.pos)<=1:n+=1
	return n

func pass_block(id:int,target:int)->int:
	var a:Vector2=Vector2(players[id].pos)
	var b:Vector2=Vector2(players[target].pos)
	var n:=0
	for pl in players:
		if pl.team==players[id].team:continue
		var p:Vector2=Vector2(pl.pos)
		var along:float=(p-a).dot(b-a)/maxf(1.0,(b-a).length_squared())
		if along>0.08 and along<0.92 and p.distance_to(a+(b-a)*along)<0.72:n+=1
	return n

func legal(id:int)->Array[Dictionary]:
	var moves:Array[Dictionary]=[]
	if ended or id<0 or id>=players.size() or players[id].team!=side:return moves
	for p in reachable(id):moves.append({"kind":"move","id":id,"pos":p})
	if id==ball_owner:
		for pl in players:
			if pl.team==side and pl.id!=id and distance(players[id].pos,pl.pos)<=7:
				moves.append({"kind":"pass","id":id,"target":pl.id})
		var p:Vector2i=players[id].pos
		if (W-1-p.x if side==0 else p.x)<=5:moves.append({"kind":"shoot","id":id})
	elif players[ball_owner].team!=side and distance(players[id].pos,players[ball_owner].pos)<=1:
		moves.append({"kind":"tackle","id":id})
	moves.append({"kind":"wait","id":id})
	return moves

func _roll()->int:
	var n:=rng.randi_range(1,6)
	dice.append(n)
	return n

func _record(s:String)->void:
	logs.append(s)
	if logs.size()>20:logs.pop_front()

func perform(action:Dictionary)->bool:
	var id:int=int(action.get("id",-1))
	if not legal(id).has(action):return false
	dice.clear()
	var team:int=side
	var pl:Dictionary=players[id]
	var desc:String=("Blue" if team==0 else "Red")+" #%d: "%(id%11+1)
	var kickoff:bool=false
	match action.kind:
		"move":
			var p:Vector2i=action.pos
			if id==ball_owner and pressure(p,team)>0:
				var rivals:=_near(p,1-team)
				var r:int=rivals[0]
				var dr:int=int(pl.tech)+_roll()
				var tk:int=int(players[r].tackle)+_roll()
				if tk>=dr:
					ball_owner=r
					_record(desc+"dribble lost %d–%d"%[dr,tk])
				else:_record(desc+"dribble won %d–%d"%[dr,tk])
			else:_record(desc+"moves")
			pl.pos=p
		"pass":
			var target:int=action.target
			var blocks:=pass_block(id,target)
			var roll:=_roll()
			var threshold:=2+blocks*2+pressure(players[target].pos,team)
			var total:int=int(pl.tech)+roll
			if total>=threshold:
				ball_owner=target;_record(desc+"pass to #%d (%d vs %d)"%[target%11+1,total,threshold])
			else:
				ball_owner=_near(players[target].pos,1-team)[0];_record(desc+"intercepted (%d vs %d)"%[total,threshold])
		"tackle":
			var dr:int=int(players[ball_owner].tech)+_roll()
			var tk:int=int(pl.tackle)+_roll()
			if tk>dr:ball_owner=id;_record(desc+"tackle won %d–%d"%[tk,dr])
			else:_record(desc+"tackle failed %d–%d"%[tk,dr])
		"shoot":
			var p:Vector2i=pl.pos
			var gap:int=W-1-p.x if team==0 else p.x
			var shot:int=int(pl.power)+_roll()
			var save:int=2+_roll()+maxi(0,gap-2)+absi(p.y-4)+pressure(p,team)
			if shot>save:
				score[team]+=1;_record(desc+"GOAL! %d–%d"%[shot,save]);_kickoff(1-team);kickoff=true
			else:
				ball_owner=(1-team)*11;_record(desc+"saved %d–%d"%[shot,save])
		"wait":_record(desc+"holds position")
	turn+=1
	ended=turn>=MAX_TURNS
	if not kickoff:side=1-team
	return true

func _near(p:Vector2i,team:int)->Array[int]:
	var ids:Array[int]=[]
	for pl in players:
		if pl.team==team:ids.append(pl.id)
	ids.sort_custom(func(a:int,b:int)->bool:return distance(p,players[a].pos)<distance(p,players[b].pos))
	return ids

func all_actions(team:int)->Array[Dictionary]:
	var out:Array[Dictionary]=[]
	if side!=team:return out
	for pl in players:
		if pl.team==team:out.append_array(legal(pl.id))
	return out

func progress(p:Vector2i,team:int)->float:
	return p.x if team==0 else W-1-p.x

func evaluate(a:Dictionary,level:int)->float:
	var id:int=a.id
	var p:Vector2i=players[id].pos
	var team:int=side
	var b:Vector2i=players[ball_owner].pos
	var own:bool=players[ball_owner].team==team
	var val:float=-3
	match a.kind:
		"wait":val=-2
		"move":
			var q:Vector2i=a.pos
			if id==ball_owner:val=3+(progress(q,team)-progress(p,team))*1.5-pressure(q,team)*(1+level)
			elif own:val=0.5+(progress(q,team)-progress(p,team))*0.6+maxi(0,4-distance(q,b))*0.5-pressure(q,team)*level*0.5
			else:val=1+(distance(p,b)-distance(q,b))*1.7
			if players[id].keeper:val-=10
		"pass":
			var q:Vector2i=players[a.target].pos
			val=2+(progress(q,team)-progress(p,team))*1.2-pass_block(id,a.target)*(1+level)-pressure(q,team)*level*0.7
		"shoot":
			val=5+(progress(p,team)-10)*1.7-absi(p.y-4)-pressure(p,team)*level
		"tackle":val=5+(int(players[id].tackle)-int(players[ball_owner].tech))*level
	return val

func choose_ai(level:int=1,only_id:int=-1,exclude_id:int=-1)->Dictionary:
	var options:Array[Dictionary]=all_actions(side) if only_id<0 else legal(only_id)
	var best:Dictionary={}
	var value:float=-INF
	for a in options:
		if a.id==exclude_id:continue
		# Difficulty modifies risk awareness and candidate scoring, not the dice.
		var v:float=evaluate(a,level)
		if level==0:v+=sin(float(a.id*19+turn*7+a.hash()%13))*2.8
		if v>value:value=v;best=a
	return best
