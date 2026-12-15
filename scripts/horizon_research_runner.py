#!/usr/bin/env python3
"""Full-engine Linux research runner. Same gameplay preparation as Android 1.0.100.
Only research-branch startup, output and platform glue differ."""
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
    config->SetReal("match_duration_minutes", 5.0f);
  }''')
    edit("src/menu/menutask.cpp",'#include <algorithm>','#include <algorithm>\n#include <cstdlib>')
    edit("src/menu/menutask.cpp","    queuedFixture->teamID1 = \"3\";",
         '    if (std::getenv("HZ_RESEARCH_DIR")) queuedFixture->sides.clear();\n    queuedFixture->teamID1 = "3";')
    edit("src/menu/menutask.cpp","bool MenuTask::QuickStart() {",
         'bool MenuTask::QuickStart() {\n  if (std::getenv("HZ_RESEARCH_DIR")) return true;')
    m="src/onthepitch/match.cpp"
    edit(m,'#include <random>','#include <random>\n#include <fstream>')
    # Direct trace from the simulation tick, not UI estimates or lossy polling.
    edit(m,"  const std::string packet=o.str();",'''  const std::string packet=o.str();
  if (const char* dir=std::getenv("HZ_RESEARCH_DIR")) {
    static std::ofstream trace(std::string(dir)+"/frames.jsonl");
    trace << packet << '\\n';
    if (bridgeSequence%20==0) trace.flush();
  }''')
    edit(m,'  o << "]}";', '''  o << "],\\\"research_stats\\\":[";
  for(int t=0;t<2;++t) {
    if(t) o << ',';
    auto* d=GetMatchData();
    o << "{\\\"side\\\":" << GetTeam(t)->GetSide()
      << ",\\\"possession_ms\\\":" << d->GetPossessionTime_ms(t)
      << ",\\\"shots\\\":" << d->GetShots(t)
      << ",\\\"shots_on_target\\\":" << d->GetShotsOnTarget(t)
      << ",\\\"passes\\\":" << d->GetPassAttempts(t)
      << ",\\\"completed\\\":" << d->GetPassesCompleted(t)
      << ",\\\"fouls\\\":" << d->GetFouls(t) << '}';
  }
  o << "]}";''')
    edit(m,'      o << \'}\';', '''      o << ",\\\"fatigue_factor_inv\\\":" << p->GetFatigueFactorInv();
      o << '}';''')
    # Record final authoritative counters before leaving the match.
    g="src/menu/ingame/gameover.cpp"
    edit(g,'#include "gameover.hpp"','#include "gameover.hpp"\n#include <fstream>\n#include <cstdlib>')
    edit(g,'  float possession1 = match->GetMatchData()->GetPossessionTime_ms(0);',
         '''  if (const char* dir=std::getenv("HZ_RESEARCH_DIR")) {
    std::ofstream done(std::string(dir)+"/finished.txt");
    auto* d=match->GetMatchData();
    done << match->GetMatchTime_ms();
    for(int t=0;t<2;++t) done << ' ' << d->GetGoalCount(t) << ' ' << d->GetPossessionTime_ms(t)
      << ' ' << d->GetShots(t) << ' ' << d->GetShotsOnTarget(t) << ' ' << d->GetPassAttempts(t)
      << ' ' << d->GetPassesCompleted(t) << ' ' << d->GetFouls(t);
    done << '\\n';
  }
  float possession1 = match->GetMatchData()->GetPossessionTime_ms(0);''')
    print("Prepared same 1.0.100 gameplay chain for Linux CPU research")

CASES=[(0,0),(0,0),(2,10),(10,2),(3,6),(6,3),(5,8),(8,5),(1,9),(9,1)]
NAMES=["Balanced","Wing Play","Gegenpress","Tiki-Taka","Vertical Tiki-Taka","Control Possession","Route One","Fluid Counter Attack","Direct Counter Attack","Catenaccio","Park the Bus"]
def mean(v): return round(statistics.fmean(v),4) if v else None
def analyse(directory,pair):
    path=directory/"frames.jsonl"
    rows=0; live=0; mismatch=0; last=None; valid=0
    metrics=[{},{}]
    def add(t,k,v):
        if math.isfinite(v): metrics[t].setdefault(k,[]).append(v)
    for line in path.open() if path.exists() else ():
        try: f=json.loads(line)
        except (ValueError,UnicodeError): continue
        rows+=1; last=f
        if not f.get("evolution_active") or f.get("tactic_presets")!=list(pair):
            mismatch+=1; continue
        valid+=1
        if not f.get("in_play") or f.get("set_piece"): continue
        live+=1
        bx,by,bz=f["ball"]["pos"]
        bs=math.sqrt(sum(x*x for x in f["ball"]["vel"]))
        for t in range(2):
            p=[p for p in f["players"] if p["team"]==t]
            if not p: continue
            side=f["research_stats"][t]["side"]
            xs=[q["pos"][0] for q in p]; ys=[q["pos"][1] for q in p]
            add(t,"team_width_m",max(ys)-min(ys)); add(t,"team_length_m",max(xs)-min(xs))
            # Defensive depth proxy: mean own-goal-oriented x of 4 deepest outfield players.
            depth=sorted([side*x for x in xs],reverse=True)
            if len(depth)>=5: add(t,"deepest_four_outfield_proxy_m",statistics.fmean(depth[1:5]))
            add(t,"players_within_3m_ball",sum(math.hypot(x-bx,y-by)<=3 for x,y in zip(xs,ys)))
            add(t,"players_within_5m_ball",sum(math.hypot(x-bx,y-by)<=5 for x,y in zip(xs,ys)))
            add(t,"ball_speed_mps",bs)
            add(t,"mean_pair_spacing_m",statistics.fmean(math.hypot(xs[i]-xs[j],ys[i]-ys[j]) for i in range(len(p)) for j in range(i)) if len(p)>1 else 0)
            for q in p:
                v=math.hypot(*q["vel"][:2])
                add(t,"player_speed_mps",v); add(t,"stationary_fraction",float(v<0.3))
                add(t,"walking_fraction",float(0.3<=v<2)); add(t,"running_fraction",float(2<=v<6))
                add(t,"sprint_speed_fraction",float(v>=6))
                if "fatigue_factor_inv" in q: add(t,"fatigue_factor_inv",q["fatigue_factor_inv"])
    done=directory/"finished.txt"
    final=None
    if done.exists():
        try:
            vals=list(map(int,done.read_text().split()))
            if len(vals)==15:
                keys=["goals","possession_ms","shots","shots_on_target","passes","completed","fouls"]
                final={"match_ms":vals[0],"teams":[dict(zip(keys,vals[1+t*7:8+t*7])) for t in range(2)]}
        except ValueError: pass
    result={"presets":list(pair),"names":[NAMES[x] for x in pair],"frames":rows,"verified_frames":valid,
            "unverified_frames":mismatch,"live_frames":live,"final":final,
            "last_match_ms":last.get("match_ms") if last else None,
            "team_means":[{k:mean(v) for k,v in d.items()} for d in metrics],
            "definitions":{"speed_bins_mps":[0.3,2,6],"defensive_depth":"four deepest after excluding deepest player; role proxy, not exact defensive line","duration":"5 minute active simulation scaled to 90 minute match clock"}}
    result["ok"]=bool(final and final["match_ms"]>=5400000 and live>=100 and valid>=rows*0.98)
    (directory/"report.json").write_text(json.dumps(result,indent=2))
    if path.exists():
        with path.open("rb") as a,gzip.open(directory/"frames.jsonl.gz","wb",compresslevel=5) as b:
            import shutil; shutil.copyfileobj(a,b)
        path.unlink()
    return result

def run_case(index,build,out):
    pair=CASES[index]
    directory=(out/f"match-{index+1:02}").resolve(); directory.mkdir(parents=True,exist_ok=True)
    # CPU mode 0; evolution on; native presets applied through actual parser.
    (directory/"horizon_touch.txt").write_text(f"1 0 0 0 0 1 0 0.75 {pair[0]} {pair[1]}\n")
    # Runtime assets copied by CMake. The process changes to its trace directory,
    # so use read-only asset symlinks except databases and config (private copies).
    import shutil
    for name in ("media","locale","data","databases","football.config"):
        src=build/name; dst=directory/name
        if dst.exists(): continue
        if name in ("databases","football.config"):
            if src.is_dir(): shutil.copytree(src,dst)
            else: shutil.copy2(src,dst)
        else: dst.symlink_to(src,target_is_directory=True)
    env=dict(os.environ,HZ_RESEARCH_DIR=str(directory),SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy",ALSOFT_DRIVERS="null")
    with (directory/"engine.log").open("w") as log:
        p=subprocess.Popen([str(build/"main")],cwd=directory,env=env,stdout=log,stderr=subprocess.STDOUT)
        deadline=time.monotonic()+900
        try:
            while p.poll() is None and time.monotonic()<deadline and not (directory/"finished.txt").exists():
                time.sleep(0.5)
            if (directory/"finished.txt").exists(): time.sleep(1)
        finally:
            if p.poll() is None:
                p.terminate()
                try: p.wait(timeout=10)
                except subprocess.TimeoutExpired: p.kill(); p.wait()
    r=analyse(directory,pair)
    for name in ("media","locale","data","databases","football.config"):
        dst=directory/name
        if dst.is_symlink() or dst.is_file(): dst.unlink()
        elif dst.is_dir(): shutil.rmtree(dst)
    print(json.dumps(r),flush=True)
    return r

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["prepare","run"])
    p.add_argument("--build",default="build-research")
    p.add_argument("--out",default="research-output")
    p.add_argument("--case",type=int,choices=range(10))
    a=p.parse_args()
    if a.mode=="prepare": prepare()
    else:
        out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=True)
        result=run_case(a.case,Path(a.build).resolve(),out)
        raise SystemExit(0 if result["ok"] else 1)
