#!/usr/bin/env python3
"""Shooting Freedom A/B on Build 29. Fixed original pitch and pace model.
Desktop CPU research only; no Android or human input validation."""
import argparse, gzip, json, math, os, pathlib, statistics, subprocess, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def edit(path, a, b):
    p=ROOT/path
    s=p.read_text()
    assert s.count(a)==1,(path,a,s.count(a))
    p.write_text(s.replace(a,b,1))

def prepare():
    os.chdir(ROOT)
    # Desktop GL and executable remain intact; adapt only anchors required by
    # the same embedded preparation sequence used in the Android build.
    edit("src/main.cpp","int main(int argc, const char** argv) {","static int LeagueMain(int argc, const char** argv) {")
    edit("CMakeLists.txt",'  add_executable(gameplayfootball \${CORE_SOURCES} \${CORE_HEADERS})'.replace("\\$","$"),
         '  add_executable(gameplayfootball \${CORE_SOURCES} \${CORE_HEADERS})\n  set_target_properties(gameplayfootball PROPERTIES OUTPUT_NAME main)'.replace("\\$","$"))
    for name in ("live_bridge","pose_bridge","embedded_kickoff","embedded_recovery","horizon_touch","horizon_career_isolation","horizon_evolution","horizon_controls","horizon_tactics"):
        subprocess.run(["python3",f"scripts/prepare_{name}.py"],check=True)
    p=ROOT/"src/main.cpp"
    with p.open("a") as f:
        f.write('\nint main(int argc, const char** argv) { return football_embedded_run(std::getenv("HZ_RESEARCH_DIR")); }\n')
    edit("src/main.cpp","  config->LoadFile(configFile.c_str());",
         '''  config->LoadFile(configFile.c_str());
  if (std::getenv("HZ_RESEARCH_DIR")) {
    config->SetBool("quick_start", true);
    config->SetBool("menu_smoke_test_full_match", true);
    config->Set("match_duration_minutes", 15.0f);
  }''')
    edit("src/menu/menutask.cpp",'#include <algorithm>','#include <algorithm>\n#include <cstdlib>')
    edit("src/menu/menutask.cpp","    queuedFixture->teamID1 = \"3\";",
         '    if (std::getenv("HZ_RESEARCH_DIR")) queuedFixture->sides.clear();\n    queuedFixture->teamID1 = "3";')
    edit("src/menu/menutask.cpp","bool MenuTask::QuickStart() {",
         'bool MenuTask::QuickStart() {\n  if (std::getenv("HZ_RESEARCH_DIR")) return true;')
    m="src/onthepitch/match.cpp"
    edit(m,'#include <random>','#include <random>\n#include <fstream>')
    # Collective support stays enabled in both variants. Only Feel II differs.
    # CPU research override does not change the production Android activation.
    edit(m,"bool HorizonFluidCollectiveEnabled() {return HorizonFluidEnabled() && hzTouch.fluidCollective;}",
         '''bool HorizonFluidCollectiveEnabled() {
  if(std::getenv("HZ_RESEARCH_DIR")) return HorizonEvolutionEnabled();
  return HorizonFluidEnabled() && hzTouch.fluidCollective;
}''')
    edit(m,"bool HorizonFeelGameplayEnabled() {return HorizonFluidEnabled() && hzTouch.feelGameplay;}",
         '''bool HorizonFeelGameplayEnabled() {
  if(std::getenv("HZ_RESEARCH_DIR")) {
    const char* v=std::getenv("HZ_FEEL");
    return HorizonEvolutionEnabled() && v && v[0]=='1';
  }
  return HorizonFluidEnabled() && hzTouch.feelGameplay;
}''')
    edit(m,"bool HorizonAttackBalanceEnabled() {return HorizonFeelGameplayEnabled() && hzTouch.attackBalance;}",
         '''bool HorizonAttackBalanceEnabled() {
  if(std::getenv("HZ_RESEARCH_DIR")) return HorizonFeelGameplayEnabled();
  return HorizonFeelGameplayEnabled() && hzTouch.attackBalance;
}''')
    edit(m,"bool HorizonShootingFreedomEnabled() {return HorizonAttackBalanceEnabled() && hzTouch.shootingFreedom;}",
         '''bool HorizonShootingFreedomEnabled() {
  if(std::getenv("HZ_RESEARCH_DIR")) {
    const char* v=std::getenv("HZ_SHOOT");
    return HorizonAttackBalanceEnabled() && v && v[0]=='1';
  }
  return HorizonAttackBalanceEnabled() && hzTouch.shootingFreedom;
}''')
    edit(m,r'    << ",\"attack_balance_v\":1"',r'''    << ",\"pitch_length\":" << pitchHalfW*2.f
    << ",\"pitch_width\":" << pitchHalfH*2.f
    << ",\"attack_balance_v\":1"''')
    edit(m,"  const std::string packet=o.str();",r'''  const std::string packet=o.str();
  if(const char* dir=std::getenv("HZ_RESEARCH_DIR")) {
    static std::ofstream trace(std::string(dir)+"/frames.jsonl");
    if(bridgeSequence%4==0) trace << packet << '\n';
    if(bridgeSequence%80==0) trace.flush();
  }''')
    edit(m,"      o << '}';",r'''      o << ",\"research_gk\":" << (p->GetFormationEntry().role==e_PlayerRole_GK?"true":"false")
        << ",\"research_owner\":" << (p->HasUniquePossession()?"true":"false")
        << ",\"research_fatigue\":" << p->GetFatigueFactorInv()
        << ",\"research_role\":" << int(p->GetFormationEntry().role)
        << ",\"research_pace\":" << p->GetStat("physical_velocity")
        << ",\"research_accel\":" << p->GetStat("physical_acceleration")
        << ",\"research_agility\":" << p->GetStat("physical_agility")
        << ",\"research_max_velocity\":" << p->GetMaxVelocity();
      o << '}';''')
    edit(m,r'  o << "],\"officials\":[";',r'''  o << "],\"research_sides\":[" << GetTeam(0)->GetSide() << ',' << GetTeam(1)->GetSide();
  o << "],\"officials\":[";''')
    g="src/menu/ingame/gameover.cpp"
    edit(g,'#include "gameover.hpp"','#include "gameover.hpp"\n#include <fstream>\n#include <cstdlib>')
    edit(g,'  float possession1 = match->GetMatchData()->GetPossessionTime_ms(0);',r'''  if(const char* dir=std::getenv("HZ_RESEARCH_DIR")) {
    std::ofstream done(std::string(dir)+"/finished.txt");
    auto* d=match->GetMatchData();
    done << match->GetMatchTime_ms();
    for(int t=0;t<2;++t) done << ' ' << d->GetGoalCount(t) << ' ' << d->GetPossessionTime_ms(t)
      << ' ' << d->GetShots(t) << ' ' << d->GetShotsOnTarget(t) << ' ' << d->GetPassAttempts(t)
      << ' ' << d->GetPassesCompleted(t) << ' ' << d->GetFouls(t);
    done << '\n';
  }
  float possession1 = match->GetMatchData()->GetPossessionTime_ms(0);''')
    edit("src/main.cpp","  srand(time(nullptr));",
         '  const char* hzSeed=std::getenv("HZ_RESEARCH_SEED");\n  srand(hzSeed?static_cast<unsigned int>(std::strtoul(hzSeed,nullptr,10)):static_cast<unsigned int>(time(nullptr)));')
    edit("src/main.cpp","  fastrandomseed();",
         '  fastrandomseed();\n  if(hzSeed) { blunted::fastrandseed=static_cast<unsigned int>(std::strtoul(hzSeed,nullptr,10)); }')
    edit("src/base/math/bluntmath.cpp","#include <random>","#include <random>\n#include <cstdlib>")
    edit("src/base/math/bluntmath.cpp","  rng_engine.seed(static_cast<unsigned int>(std::time(0)));",
         '  const char* hzSeed=std::getenv("HZ_RESEARCH_SEED");\n  rng_engine.seed(hzSeed?static_cast<unsigned int>(std::strtoul(hzSeed,nullptr,10)):static_cast<unsigned int>(std::time(0)));')
    h="src/onthepitch/player/humanoid/humanoid.cpp"
    edit(h,'#include <cmath>','#include <cmath>\n#include <fstream>\n#include <cstdlib>')
    for kind,anchor in (("pass","        match->GetMatchData()->AddPassAttempt(team->GetID());"),
                        ("shot","        match->GetMatchData()->AddShot(team->GetID());")):
        edit(h,anchor,anchor+r'''
        if(const char* dir=std::getenv("HZ_RESEARCH_DIR")) {
          std::ofstream ev(std::string(dir)+"/events.tsv",std::ios::app);
          const auto bp=match->GetBall()->Predict(0);
          ev << "'''+kind+r'''\t" << match->GetActualTime_ms() << '\t' << team->GetID()
             << '\t' << CastPlayer()->GetID() << '\t' << static_cast<int>(currentAnim->functionType)
             << '\t' << bp.coords[0] << '\t' << bp.coords[1] << '\t' << team->GetSide() << '\n';
        }''')
    print("Prepared Build 29 Shooting Freedom CPU A/B; fixed original pitch and pace.")

CASES=[(0,2,7141,6),(0,2,7142,6),(0,2,7143,6),(0,0,7144,6),(0,0,7145,6),
       (3,2,7146,6),(3,2,7147,6),(7,9,7148,6),(7,9,7149,6),(1,0,7150,6)]
def analyse(directory, pair, seed, enabled, exit_code, minutes,length,width):
    sums={}; n={}; frames=0; malformed=0; mismatch=0; live=0; last=None
    prev_owner=None; prev_time=None; streak=0; streaks=[]; chains=[]; own_start=None
    prev_clock=None; clock_ratios=[]; fatigue_first=None; fatigue_last=None
    roster=None; last_attack=None; last_shooting=None
    def add(k,v):
        sums[k]=sums.get(k,0)+v; n[k]=n.get(k,0)+1
    def dist(a,b): return math.hypot(a[0]-b[0],a[1]-b[1])
    path=directory/"frames.jsonl"
    for line in path.open() if path.exists() else ():
        try: f=json.loads(line)
        except (ValueError,UnicodeError): malformed+=1; continue
        frames+=1; last=f
        if f.get("feel_gameplay_active") is not True or f.get("attack_balance_active") is not True or f.get("shooting_freedom_active")!=enabled or f.get("shooting_freedom_v")!=1 or f.get("pitch_length")!=length or f.get("pitch_width")!=width or f.get("fluid_collective_active") is not True or f.get("feel_match_minutes")!=minutes or f.get("tactic_presets")!=list(pair) or f.get("evolution_active") is not True:
            mismatch+=1; continue
        last_attack=f.get("attack_metrics",last_attack)
        last_shooting=f.get("shooting_metrics",last_shooting)
        if not f.get("in_play") or f.get("set_piece"):
            if own_start is not None: chains.append((f["sim_ms"]-own_start)/1000); own_start=None
            prev_owner=None; prev_time=None; streak=0; prev_clock=None
            continue
        if len(f.get("players",[]))!=22: prev_clock=None; continue
        sim,match_clock=f["sim_ms"],f["match_ms"]
        if prev_clock is not None:
            ds=sim-prev_clock[0]; dm=match_clock-prev_clock[1]
            if 100<=ds<=400 and 0<=dm<=120000: clock_ratios.append(dm/ds)
        prev_clock=(sim,match_clock)
        fatigue=[q["research_fatigue"] for q in f["players"] if q["team"]==0 and not q.get("research_gk") and "research_fatigue" in q]
        if fatigue:
            if fatigue_first is None: fatigue_first=statistics.fmean(fatigue)
            fatigue_last=statistics.fmean(fatigue)
        live+=1
        if roster is None:
            roster=[{k:q.get(k) for k in ("id","team","research_role","research_pace","research_accel","research_agility","research_max_velocity")} for q in f["players"]]
        for q in f["players"]:
            if not q.get("research_gk"):
                add("outfield_within_3m_ball",int(dist(q["pos"],f["ball"]["pos"])<3))
        owners=[q for q in f["players"] if q.get("research_owner")]
        owner=owners[0] if len(owners)==1 else None
        p=[q for q in f["players"] if q["team"]==0 and not q.get("research_gk")]
        opp=[q for q in f["players"] if q["team"]==1 and not q.get("research_gk")]
        bx,by=f["ball"]["pos"][:2]
        now=f["sim_ms"]
        add("home_width_m",max(q["pos"][1] for q in p)-min(q["pos"][1] for q in p))
        add("home_players_within_3m_ball",sum(dist(q["pos"],[bx,by])<3 for q in p))
        add("home_players_within_5m_ball",sum(dist(q["pos"],[bx,by])<5 for q in p))
        add("home_offball_speed_mps",statistics.fmean(math.hypot(*q["vel"][:2]) for q in p))
        if owner is None: continue
        owner_sign=-f["research_sides"][owner["team"]]
        add("either_owner_final_third",int(owner["pos"][0]*owner_sign>length/6))
        add("either_owner_box",int(owner["pos"][0]*owner_sign>length/2-16.5 and abs(owner["pos"][1])<20.16))
        if owner["team"]==1:
            add("home_defenders_within_5m",sum(dist(q["pos"],[bx,by])<5 for q in p))
            add("home_defensive_swarm_fraction",int(sum(dist(q["pos"],[bx,by])<5 for q in p)>=3))
            if own_start is not None: chains.append((now-own_start)/1000); own_start=None
            if streak: streaks.append(streak)
            prev_owner=None; prev_time=None; streak=0
            continue
        if own_start is None: own_start=now
        if prev_owner is not None and prev_owner!=owner["id"] and now-prev_time<=2500:
            streak+=1
            add("receiver_change_gap_s",(now-prev_time)/1000)
        prev_owner=owner["id"];prev_time=now
        ax,ay=owner["pos"][:2]
        sign=-f["research_sides"][0]
        options=[]; forward=0; safety=[]
        for q in p:
            if q["id"]==owner["id"]: continue
            dx=q["pos"][0]-ax; dy=q["pos"][1]-ay; d2=dx*dx+dy*dy
            if not 25<=d2<=900: continue
            clear=10
            for o in opp:
                ox,oy=o["pos"][:2]
                k=((ox-ax)*dx+(oy-ay)*dy)/d2
                if 0<=k<=1: clear=min(clear,math.hypot(ox-ax-k*dx,oy-ay-k*dy))
            if clear>=1.5:
                options.append(math.atan2(dy,dx))
                forward+=int(sign*dx>=3)
            safety.append(clear)
        separated=any(abs(math.atan2(math.sin(a-b),math.cos(a-b)))>=math.pi/4 for i,a in enumerate(options) for b in options[:i])
        add("clear_geometric_pass_options",len(options))
        add("clear_forward_options",forward)
        add("two_distinct_lanes_fraction",int(separated))
        add("zero_option_fraction",int(not options))
        add("away_defenders_within_3m",sum(dist(q["pos"],owner["pos"])<3 for q in opp))
        ids=f.get("fluid_collective_ids",[])
        add("collective_support_slots",sum(x>=0 for x in ids))
        add("collective_runner_fraction",int(len(ids)==3 and ids[2]>=0))
        add("home_attacking_third_fraction",int(sign*ax>length/6))
    final=None
    if (directory/"finished.txt").exists():
        try:
            v=list(map(int,(directory/"finished.txt").read_text().split()))
            if len(v)==15:
                keys=["goals","possession_ms","shots","shots_on_target","passes","completed","fouls"]
                final={"match_ms":v[0],"teams":[dict(zip(keys,v[1+t*7:8+t*7])) for t in range(2)]}
        except ValueError: pass
    events={"home_pass_contacts":0,"home_shot_contacts":0,"away_pass_contacts":0,"away_shot_contacts":0,
            "shots_in_box":0,"shots_outside_box":0,"shot_distance_sum_m":0.0}
    shot_locations=[]
    eventfile=directory/"events.tsv"
    if eventfile.exists():
        for line in eventfile.open():
            v=line.strip().split("\t")
            if len(v)!=8 or v[0] not in ("pass","shot") or v[2] not in ("0","1"): continue
            prefix="home" if v[2]=="0" else "away"
            events[prefix+"_"+v[0]+"_contacts"]+=1
            if v[0]=="shot":
                x,y,side=float(v[5]),float(v[6]),int(v[7])
                depth=x*(-side)
                gap=math.hypot(length/2-depth,y)
                inside=depth>=length/2-16.5 and abs(y)<=20.16 and depth<=length/2+0.2
                events["shots_in_box" if inside else "shots_outside_box"]+=1
                events["shot_distance_sum_m"]+=gap
                shot_locations.append({"sim_ms":int(v[1]),"team":int(v[2]),"player":int(v[3]),"x":x,"y":y,"side":side,"distance_m":round(gap,3),"in_box":inside})
    shot_count=events["home_shot_contacts"]+events["away_shot_contacts"]
    if shot_count: events["mean_shot_distance_m"]=round(events["shot_distance_sum_m"]/shot_count,3)
    shooting_names=("calls","empty_crude","normal_contact_fail","fallback_try","fallback_selected","close_touch_candidates","selected")
    shooting_valid=isinstance(last_shooting,list) and len(last_shooting)==2 and all(isinstance(row,list) and len(row)==len(shooting_names) and all(isinstance(v,int) and v>=0 for v in row) for row in last_shooting)
    shooting_totals={name:sum(row[i] for row in last_shooting) for i,name in enumerate(shooting_names)} if shooting_valid else {}
    # Off variant must never use relaxed queries or recent-touch tolerance.
    gate_ok=shooting_valid and (enabled or not any(shooting_totals[k] for k in ("fallback_try","fallback_selected","close_touch_candidates")))
    contact_counts_ok=bool(final and all(events[prefix+"_shot_contacts"]==final["teams"][i]["shots"] for i,prefix in enumerate(("home","away"))))
    metrics={k:round(sums[k]/n[k],4) for k in sums}
    if shooting_totals.get("calls"): metrics["shot_selection_per_call"]=round(shooting_totals["selected"]/shooting_totals["calls"],5)
    metrics["actual_shot_contacts"]=shot_count
    metrics["shots_inside_box"]=events["shots_in_box"]
    metrics["shots_outside_box"]=events["shots_outside_box"]
    if "mean_shot_distance_m" in events: metrics["mean_shot_distance_m"]=events["mean_shot_distance_m"]
    if chains: metrics["mean_observed_possession_chain_s"]=round(statistics.fmean(chains),3)
    if streaks: metrics["mean_observed_receiver_chain_changes"]=round(statistics.fmean(streaks),3)
    ratio=statistics.median(clock_ratios) if clock_ratios else None
    clock_ok=ratio is not None and abs(ratio-90/minutes)<0.1
    if final:
        for tid,t in enumerate(final["teams"]):
            total_live=sum(q["possession_ms"] for q in final["teams"])/60000
            if total_live>0:
                metrics[f"team{tid}_shots_per_live_min"]=round(t["shots"]/total_live,4)
                metrics[f"team{tid}_passes_per_live_min"]=round(t["passes"]/total_live,4)
            if t["passes"]>0:
                metrics[f"team{tid}_pass_completion"]=round(t["completed"]/t["passes"],4)
        metrics["recorded_possession_time_s"]=round(sum(q["possession_ms"] for q in final["teams"])/1000,2)
    if fatigue_first is not None and fatigue_last is not None:
        metrics["home_fatigue_factor_first"]=round(fatigue_first,4)
        metrics["home_fatigue_factor_last"]=round(fatigue_last,4)
    result={"ok":bool(final and final["match_ms"]>=5400000 and live>0 and mismatch==0 and malformed==0 and clock_ok and gate_ok and contact_counts_ok),
      "variant":"shooting_on" if enabled else "shooting_off","presets":pair,"seed":seed,
      "pitch_m":[length,width],"roster_first_live":roster,"attack_metrics":last_attack,
      "shooting_metrics":last_shooting,"shooting_totals":shooting_totals,"gate_ok":gate_ok,"contact_counts_ok":contact_counts_ok,"shot_locations":shot_locations,
      "duration_minutes":minutes,"clock_expected_ratio":90/minutes,"clock_observed_median_ratio":ratio,
      "clock_samples":len(clock_ratios),"clock_ok":clock_ok,
      "frames":frames,"live_frames":live,"malformed":malformed,"mismatch":mismatch,
      "exit_code":exit_code,"final":final,"metrics":metrics,"metric_sample_counts":n,"events":events,
      "limitations":["CPU-only; geometric passing lane proxies, not interception odds","Human dribble/steering, camera, input transport and fun not measured","Matched RNG seed is not guaranteed deterministic with threads","Ten paired seeds across five tactical combinations; exploratory, not deterministic","Selection counters count repeated calls, not independent scoring chances","Engine shots on target has known counting inconsistency; do not infer accuracy from that counter alone","Possession time counts simulated in-play time, not elapsed wall-clock time"]}
    (directory/"report.json").write_text(json.dumps(result,indent=2))
    if path.exists():
        import shutil
        with path.open("rb") as src,gzip.open(str(path)+".gz","wb",compresslevel=3) as dst: shutil.copyfileobj(src,dst)
        path.unlink()
    return result

def run_case(index,build,out,length,width):
    import shutil
    a,b,seed,minutes=CASES[index];pair=[a,b]; results=[]
    for enabled in (False,True):
        directory=(out/("shooting-on" if enabled else "shooting-off")).resolve();directory.mkdir(parents=True,exist_ok=True)
        (directory/"horizon_touch.txt").write_text(f"1 0 0 0 0 1 0 0.75 {a} {b}\n")
        (directory/"horizon_match_minutes.txt").write_text(f"{minutes}\n")
        for name in ("media","locale","data","databases","football.config"):
            src=build/name;dst=directory/name
            if name in ("databases","football.config"):
                if src.is_dir(): shutil.copytree(src,dst)
                else: shutil.copy2(src,dst)
            else: dst.symlink_to(src,target_is_directory=True)
        env=dict(os.environ,HZ_RESEARCH_DIR=str(directory),HZ_RESEARCH_SEED=str(seed),HZ_FEEL="1",HZ_SHOOT=str(int(enabled)),SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy",ALSOFT_DRIVERS="null")
        with (directory/"engine.log").open("w") as log:
            p=subprocess.Popen([str(build/"main")],cwd=directory,env=env,stdout=log,stderr=subprocess.STDOUT)
            deadline=time.monotonic()+2400
            try:
                while p.poll() is None and time.monotonic()<deadline and not (directory/"finished.txt").exists(): time.sleep(.5)
                if (directory/"finished.txt").exists(): time.sleep(1)
            finally:
                if p.poll() is None:
                    p.terminate()
                    try: p.wait(timeout=10)
                    except subprocess.TimeoutExpired: p.kill();p.wait()
        result=analyse(directory,pair,seed,enabled,p.returncode,minutes,length,width);results.append(result)
        for name in ("media","locale","data","databases","football.config"):
            dst=directory/name
            if dst.is_symlink() or dst.is_file():dst.unlink()
            elif dst.is_dir():shutil.rmtree(dst)
    left,right=results
    delta={k:round(right["metrics"][k]-v,4) for k,v in left["metrics"].items() if k in right["metrics"] and left["ok"] and right["ok"]}
    summary={"ok":all(r["ok"] for r in results),"pair":pair,"seed":seed,"duration_minutes":minutes,"pitch_m":[length,width],"variants":results,"delta_on_minus_off":delta}
    (out/"comparison.json").write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary),flush=True)
    return summary

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["prepare","run"])
    p.add_argument("--build",default="build-research")
    p.add_argument("--out",default="research-output")
    p.add_argument("--case",type=int,choices=range(len(CASES)),default=0)
    a=p.parse_args()
    if a.mode=="prepare": prepare()
    else:
        out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
        raise SystemExit(0 if run_case(a.case,Path(a.build).resolve(),out,110,72)["ok"] else 1)
