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
    config->Set("match_duration_minutes", 15.0f);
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
    # Pair the initial RNG states. Thread scheduling may still diverge.
    edit("src/main.cpp","  srand(time(nullptr));",
         '  const char* hzSeed=std::getenv("HZ_RESEARCH_SEED");\n  srand(hzSeed?static_cast<unsigned int>(std::strtoul(hzSeed,nullptr,10)):static_cast<unsigned int>(time(nullptr)));')
    edit("src/main.cpp","  fastrandomseed();",
         '  fastrandomseed();\n  if(hzSeed) { blunted::fastrandseed=static_cast<unsigned int>(std::strtoul(hzSeed,nullptr,10)); printf("[research] seed=%u\\n",blunted::fastrandseed); }')
    edit("src/base/math/bluntmath.cpp","#include <random>","#include <random>\n#include <cstdlib>")
    edit("src/base/math/bluntmath.cpp","  rng_engine.seed(static_cast<unsigned int>(std::time(0)));",
         '  const char* hzSeed=std::getenv("HZ_RESEARCH_SEED");\n  rng_engine.seed(hzSeed?static_cast<unsigned int>(std::strtoul(hzSeed,nullptr,10)):static_cast<unsigned int>(std::time(0)));')
    edit(m, r'      o << ",\"fatigue_factor_inv\":" << p->GetFatigueFactorInv();',
         r'''      o << ",\"fatigue_factor_inv\":" << p->GetFatigueFactorInv()
        << ",\"gk\":" << (p->GetFormationEntry().role==e_PlayerRole_GK?"true":"false")
        << ",\"has_ball\":" << (p->HasUniquePossession()?"true":"false");''')
    # Log actual action contacts, not action animation counts. Keep the original
    # stats and excitement logic untouched for a fair baseline comparison.
    h="src/onthepitch/player/humanoid/humanoid.cpp"
    edit(h,'#include <cmath>','#include <cmath>\n#include <fstream>\n#include <cstdlib>')
    def contact(kind,anchor):
        edit(h,anchor,anchor+r'''
        if(const char* dir=std::getenv("HZ_RESEARCH_DIR")) {
          std::ofstream ev(std::string(dir)+"/events.tsv",std::ios::app);
          auto bp=match->GetBall()->Predict(0);
          ev << "'''+kind+r'''\t" << match->GetActualTime_ms() << '\t' << team->GetID()
             << '\t' << CastPlayer()->GetID() << '\t' << static_cast<int>(currentAnim->functionType)
             << '\t' << bp.coords[0] << '\t' << bp.coords[1] << '\t' << bp.coords[2]
             << '\t' << touchVec.coords[0] << '\t' << touchVec.coords[1] << '\t' << touchVec.coords[2]
             << '\t' << team->GetSide() << '\n';
        }''')
    contact("pass","        match->GetMatchData()->AddPassAttempt(team->GetID());")
    contact("shot","        match->GetMatchData()->AddShot(team->GetID());")
    edit(h,"              match->GetMatchData()->AddShotOnTarget(team->GetID());",r'''              match->GetMatchData()->AddShotOnTarget(team->GetID());
              if(const char* dir=std::getenv("HZ_RESEARCH_DIR")) {
                std::ofstream ev(std::string(dir)+"/events.tsv",std::ios::app);
                ev << "linear_target\t" << match->GetActualTime_ms() << '\t' << team->GetID() << '\n';
              }''')
    edit(m,"          ownGoal = false;\n\n        if (!ownGoal) {",r'''          ownGoal = false;
        if(const char* dir=std::getenv("HZ_RESEARCH_DIR")) {
          std::ofstream ev(std::string(dir)+"/events.tsv",std::ios::app);
          ev << "goal\t" << GetActualTime_ms() << '\t' << GetLastGoalTeamID()
             << '\t' << (ownGoal?1:0) << '\n';
        }

        if (!ownGoal) {''')
    prepare_movement()
    print("Prepared Research Runner 2.2: Revision A/B low-speed command audit")

def prepare_movement():
    # Independent candidate switch. No Android or production branch changes.
    header=r'''#pragma once
#include "horizon_rhythm.hpp"
#include <algorithm>
#include <atomic>
#include <cstdlib>
namespace HorizonMovement {
enum Intent { Hold, Walk, Support, Run, Sprint, Recover, Exempt, Count };
inline std::atomic<unsigned long> counts[2][Count]{};
inline bool enabled() {
  const char* v=std::getenv("HZ_MOVEMENT_101");
  return HorizonEvolutionEnabled() && v && v[0]=='1';
}
inline bool revisionB() {
  const char* v=std::getenv("HZ_MOVEMENT_REV_B");
  return enabled() && v && v[0]=='1';
}
inline float record(int team,Intent intent,float velocity) {
  if(team>=0 && team<2) counts[team][intent].fetch_add(1,std::memory_order_relaxed);
  return velocity;
}
inline float unit(float v) { return std::clamp(v,0.f,1.f); }
}
'''
    (ROOT/"src/onthepitch/horizon_movement.hpp").write_text(header)
    el="src/onthepitch/player/controller/elizacontroller.cpp"
    eh="src/onthepitch/player/controller/elizacontroller.hpp"
    edit(el,'#include "../../horizon_tactics.hpp"','#include "../../horizon_tactics.hpp"\n#include "../../horizon_movement.hpp"')
    edit(eh,"  float GetLazyVelocity(float desiredVelocityFloat);",
         "  float GetLazyVelocity(float desiredVelocityFloat);\n  float GetIntentVelocity(float requested, float legacy, const Vector3& direction);")
    edit(eh,"  float lastDesiredVelocity;","""  float lastDesiredVelocity;
  int hzIntent=-1;
  float hzRequested=-1.f,hzStrategy=-1.f;
""")
    g="src/gamedefines.hpp"
    edit(g,"  float desiredVelocityFloat;\n\n  bool useDesiredLookAt;","""  float desiredVelocityFloat;
  int hzMovementIntent=-1;
  float hzRequestedVelocity=-1.f,hzStrategyVelocity=-1.f,hzPreQuantVelocity=-1.f,hzQuantVelocity=-1.f;
  bool hzContinuous=false;

  bool useDesiredLookAt;""")
    edit(el,"void ElizaController::RequestCommand(PlayerCommandQueue& commandQueue) {",
         """void ElizaController::RequestCommand(PlayerCommandQueue& commandQueue) {
  hzIntent=-1; hzRequested=-1.f; hzStrategy=-1.f;""")
    edit(el,"Vector3 ElizaController::GetSupportPosition(const MentalImage* mentalImage,",r'''// A/B candidate: regulate ordinary role-strategy movement, not locomotion physics.
float ElizaController::GetIntentVelocity(float requested,float legacy,const Vector3& direction) {
  using namespace HorizonMovement;
  if(!enabled()) return legacy;
  const int tid=team->GetID();
  hzRequested=requested;
  auto note=[&](HorizonMovement::Intent intent,float velocity) {
    hzIntent=static_cast<int>(intent);
    hzStrategy=velocity;
    return HorizonMovement::record(tid,intent,velocity);
  };
  const auto now=match->GetActualTime_ms();
  auto* tc=team->GetController();
  const auto ball=match->GetBall()->Predict(100).Get2D();
  const auto pos=player->GetPosition();
  const float d=(ball-pos).GetLength();
  const float error=std::max(0.f,requested/distanceToVelocityMultiplier);
  const bool attack=tc->HasHorizonRhythmPossession();
  const bool assignedRun=tc->GetAttackingRunPlayer()==player && tc->GetEndApplyAttackingRun_ms()>now;
  const bool assignedPress=tc->GetTeamPressurePlayer()==player && tc->GetEndApplyTeamPressure_ms()>now;
  // Preserve ball acquisition, marking, set pieces, keeper and explicit runs.
  if(!match->IsInPlay() || match->IsInSetPiece() || CastPlayer()->HasPossession() ||
     CastPlayer()->GetFormationEntry().role==e_PlayerRole_GK ||
     match->GetDesignatedPossessionPlayer()==player ||
     team->GetDesignatedTeamPossessionPlayer()==player ||
     assignedRun || assignedPress || d<8.f)
    return note(HorizonMovement::Exempt,legacy);
  const float ownBallX=ball.coords[0]*team->GetSide();
  const bool goalward=direction.coords[0]*team->GetSide()>0.30f;
  const bool emergency=!attack && goalward && (ownBallX>24.f || error>13.f);
  if(emergency || (!attack && CastPlayer()->GetManMarkingID()!=-1 && d<16.f))
    return note(HorizonMovement::Recover,legacy);
  // Large displacement and actual attacking lanes still allow fast movement.
  const bool opportunity=attack && tc->GetHorizonOpportunity()>0.38f &&
      direction.coords[0]*-team->GetSide()>0.30f && d<28.f && error>5.f;
  if(opportunity && error>8.f)
    return note(HorizonMovement::Sprint,legacy);
  if(error>13.f)
    return note(HorizonMovement::Run,legacy);
  const int preset=HorizonTeamPreset(tid);
  const float press=preset>=0?HorizonTeamOrder(tid,HorizonTactics::Pressing)/4.f:0.5f;
  // A compact low block should reposition rather than chase. Do not suppress
  // genuine recovery or designated pressing (handled above).
  const float calm=unit((d-8.f)/24.f);
  const float holdRadius=0.40f+0.65f*calm;
  const float walkRadius=2.2f+2.6f*calm+(!attack?0.8f*(1.f-press):0.f);
  if(error<holdRadius)
    return note(HorizonMovement::Hold,std::min(legacy,idleVelocity));
  const float calmSpeed=revisionB()?1.90f:walkVelocity;
  if(error<walkRadius && !opportunity)
    return note(HorizonMovement::Walk,std::min(legacy,calmSpeed));
  // Smoothly restore normal speed with position error; avoid a global speed cap.
  const float urgency=unit((error-walkRadius)/std::max(1.f,13.f-walkRadius));
  const float cap=calmSpeed+(sprintVelocity-calmSpeed)*urgency;
  if(opportunity) return note(HorizonMovement::Run,legacy);
  return note(HorizonMovement::Support,std::min(legacy,cap));
}

Vector3 ElizaController::GetSupportPosition(const MentalImage* mentalImage,''')
    for name in ("default_def","default_mid","default_off"):
        p=f"src/onthepitch/player/controller/strategies/offtheball/{name}.cpp"
        edit(p,"  if (laziness)\n    desiredVelocity = controller->GetLazyVelocity(desiredVelocity);",
             """  if (laziness) {
    const float requested=desiredVelocity;
    desiredVelocity=controller->GetLazyVelocity(desiredVelocity);
    desiredVelocity=controller->GetIntentVelocity(requested,desiredVelocity,direction);
  }""")
    edit(el,"        int huntingPlayersNum = 3;  // was 2; includes players with man marking id",
         r'''        int huntingPlayersNum = 3;  // original behavior retained in control group
        if(HorizonMovement::enabled()) {
          const int tid=team->GetID();
          const int preset=HorizonTeamPreset(tid);
          const int press=preset>=0?HorizonTeamOrder(tid,HorizonTactics::Pressing):2;
          const bool danger=opp->GetPosition().coords[0]*team->GetSide()>28.f;
          huntingPlayersNum=danger?3:(press>=3?2:1);
        }''')
    # Only ordinary role-strategy motion bypasses controller quantization.
    # The 1.90 m/s target is deliberately above the engine's 1.8 idle
    # boundary, allowing the existing low-speed locomotion family to be used.
    edit(el,"    inputVelocityFloat = RangeVelocity(inputVelocityFloat);  // emulate controller quantization\n\n    _MovementCommand(commandQueue, forceMagnet, extraHaste);",
         r'''    const float hzBefore=inputVelocityFloat;
    const float hzQuant=RangeVelocity(inputVelocityFloat);
    const bool hzOrdinary=HorizonMovement::enabled() && hzIntent>=0 &&
      (hzIntent==HorizonMovement::Hold || hzIntent==HorizonMovement::Walk ||
       hzIntent==HorizonMovement::Support) && !forceMagnet && !extraHaste &&
      !CastPlayer()->HasPossession() && !CastPlayer()->GetExternalController() &&
      match->GetDesignatedPossessionPlayer()!=player &&
      team->GetDesignatedTeamPossessionPlayer()!=player;
    const bool hzContinuous=HorizonMovement::revisionB() && hzOrdinary &&
      hzIntent!=HorizonMovement::Hold && hzBefore>=idleDribbleSwitch && hzBefore<dribbleVelocity;
    inputVelocityFloat=hzContinuous?hzBefore:hzQuant;
    _MovementCommand(commandQueue, forceMagnet, extraHaste);
    if(HorizonMovement::enabled() && hzIntent>=0 && !commandQueue.empty()) {
      auto& c=commandQueue.back();
      if(c.desiredFunctionType==e_FunctionType_Movement) {
        c.hzMovementIntent=hzIntent;
        c.hzRequestedVelocity=hzRequested;
        c.hzStrategyVelocity=hzStrategy;
        c.hzPreQuantVelocity=hzBefore;
        c.hzQuantVelocity=hzQuant;
        c.hzContinuous=hzContinuous;
      }
    }''')
    m="src/onthepitch/match.cpp"
    edit(m,'#include "horizon_tactics.hpp"','#include "horizon_tactics.hpp"\n#include "horizon_movement.hpp"')
    edit(m,r'    << ",\"controls_v\":1"',r'''    << ",\"movement_101\":" << (HorizonMovement::enabled()?"true":"false")
    << ",\"movement_revision_b\":" << (HorizonMovement::revisionB()?"true":"false")
    << ",\"controls_v\":1"''')
    edit(m,r'  o << "],\"research_stats\":[";',r'''  o << "],\"movement_intents\":[";
  for(int t=0;t<2;++t) {
    if(t) o << ',';
    o << '[';
    for(int k=0;k<HorizonMovement::Count;++k) {
      if(k) o << ',';
      o << HorizonMovement::counts[t][k].load(std::memory_order_relaxed);
    }
    o << ']';
  }
  o << "],\"research_stats\":[";''')
    # Trace the command ACTUALLY selected by locomotion, not just a requested
    # strategy or counter. No alteration of the animation data or root physics.
    edit(m,r'        << ",\"has_ball\":" << (p->HasUniquePossession()?"true":"false");',
         r'''        << ",\"has_ball\":" << (p->HasUniquePossession()?"true":"false");
      if (const Anim* a=p->GetCurrentAnim()) {
        const auto& cmd=a->originatingCommand;
        if (a->functionType==e_FunctionType_Movement && cmd.hzMovementIntent>=0 && a->anim) {
          o << ",\"intent_trace\":[" << cmd.hzMovementIntent
            << ',' << cmd.hzRequestedVelocity << ',' << cmd.hzStrategyVelocity
            << ',' << cmd.hzPreQuantVelocity << ',' << cmd.hzQuantVelocity
            << ',' << cmd.desiredVelocityFloat << ',' << a->anim->GetOutgoingVelocity()
            << ',' << a->outgoingMovement.GetLength() << ',' << (cmd.hzContinuous?1:0) << ']';
        }
      }''')

PAIRS=[((-1,-1),4101),((-1,-1),4102),((-1,-1),4103),((2,10),4201),((10,2),4201)]
CASES=[(True,pair,seed,revision_b) for revision_b in (False,True) for pair,seed in PAIRS]
NAMES=["Balanced","Wing Play","Gegenpress","Tiki-Taka","Vertical Tiki-Taka","Control Possession","Route One","Fluid Counter Attack","Direct Counter Attack","Catenaccio","Park the Bus"]
def mean(v): return round(statistics.fmean(v),4) if v else None
def analyse(directory,pair,evolution,seed,revision_b):
    path=directory/"frames.jsonl"
    rows=0; live=0; mismatch=0; last=None; valid=0
    metrics=[{},{}]
    unique_frames=0; last_sim=None; phase_seconds=[0.0,0.0,0.0]; observed_seconds=0.0
    malformed=0
    traces=[{},{}]
    def add(t,k,v):
        if math.isfinite(v): metrics[t].setdefault(k,[]).append(v)
    for line in path.open() if path.exists() else ():
        try: f=json.loads(line)
        except (ValueError,UnicodeError):
            malformed+=1; continue
        rows+=1; last=f
        if bool(f.get("evolution_active"))!=evolution or f.get("tactic_presets")!=list(pair) or f.get("movement_101") is not True or f.get("movement_revision_b") is not revision_b:
            mismatch+=1; continue
        valid+=1
        now=f["sim_ms"]
        dt=(now-last_sim)/1000 if last_sim is not None else 0.0
        last_sim=now
        if not f.get("in_play") or f.get("set_piece"): continue
        live+=1
        dt=dt if 0<dt<=0.1 else 0.0
        observed_seconds+=dt
        period=min(2,int(f["match_ms"]//1800000))
        phase_seconds[period]+=dt
        owners=[q for q in f["players"] if q.get("has_ball")]
        owner=owners[0] if len(owners)==1 else None
        if owner is not None: unique_frames+=1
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
            outfield=[q for q in p if not q.get("gk")]
            opponents=[q for q in f["players"] if q["team"]!=t]
            if owner is not None:
                owns=owner["team"]==t
                tag="in_possession" if owns else "out_of_possession"
                add(t,tag+"_width_m",max(ys)-min(ys))
                if len(outfield)>=4:
                    add(t,tag+"_deepest_four_m",statistics.fmean(sorted([side*q["pos"][0] for q in outfield],reverse=True)[:4]))
                if not owns:
                    nearby=0; closing=0
                    for q in outfield:
                        dx=bx-q["pos"][0];dy=by-q["pos"][1];dist=math.hypot(dx,dy)
                        if dist<=5: nearby+=1
                        if 0.01<dist<=8 and (dx*q["vel"][0]+dy*q["vel"][1])/dist>1: closing+=1
                    add(t,"defending_within_5m",nearby)
                    add(t,"defending_two_or_more_within_5m",float(nearby>=2))
                    add(t,"defending_closing_players_8m",closing)
                else:
                    # Geometric proxy only: no prediction of interception or pass success.
                    ax,ay=owner["pos"][:2]; options=0; forward=0
                    for q in outfield:
                        if q["id"]==owner["id"]: continue
                        dx=q["pos"][0]-ax;dy=q["pos"][1]-ay;d2=dx*dx+dy*dy
                        if not 25<=d2<=900: continue
                        clear=True
                        for op in opponents:
                            ox,oy=op["pos"][:2]
                            k=((ox-ax)*dx+(oy-ay)*dy)/d2
                            if 0<=k<=1 and math.hypot(ox-(ax+k*dx),oy-(ay+k*dy))<1.5:
                                clear=False;break
                        if clear:
                            options+=1
                            if -side*dx>=3: forward+=1
                    add(t,"clear_geometric_pass_options",options)
                    add(t,"clear_forward_pass_options",forward)
            for q in p:
                v=math.hypot(*q["vel"][:2])
                add(t,"player_speed_mps",v); add(t,"stationary_fraction",float(v<0.3))
                add(t,"walking_fraction",float(0.3<=v<2)); add(t,"running_fraction",float(2<=v<6))
                add(t,"sprint_speed_fraction",float(v>=6))
                if "fatigue_factor_inv" in q: add(t,"fatigue_factor_inv",q["fatigue_factor_inv"])
                trace=q.get("intent_trace")
                if isinstance(trace,list) and len(trace)==9:
                    intent=int(trace[0])
                    if 0<=intent<7:
                        rec=traces[t].setdefault(intent,{"n":0,"sums":[0.0]*9,"actual_under_2":0})
                        rec["n"]+=1
                        rec["actual_under_2"]+=int(v<2)
                        for k,x in enumerate([*trace[1:],v]):
                            rec["sums"][k]+=x
                if not q.get("gk"):
                    add(t,"outfield_speed_mps",v)
                    add(t,"outfield_running_or_faster",float(v>=2))
                    add(t,f"third_{period+1}_speed_mps",v)
                    if "fatigue_factor_inv" in q: add(t,f"third_{period+1}_fatigue_factor_inv",q["fatigue_factor_inv"])
                    if math.hypot(q["pos"][0]-bx,q["pos"][1]-by)>=20:
                        add(t,"far_from_ball_speed_mps",v)
                        add(t,"far_from_ball_running_or_faster",float(v>=2))
                    if owner is not None:
                        tag="in_possession" if owner["team"]==t else "out_of_possession"
                        if q["id"]!=owner["id"] or q["team"]!=owner["team"]:
                            add(t,tag+"_off_ball_speed_mps",v)
                            add(t,tag+"_off_ball_running_or_faster",float(v>=2))
    done=directory/"finished.txt"
    final=None
    if done.exists():
        try:
            vals=list(map(int,done.read_text().split()))
            if len(vals)==15:
                keys=["goals","possession_ms","shots","shots_on_target","passes","completed","fouls"]
                final={"match_ms":vals[0],"teams":[dict(zip(keys,vals[1+t*7:8+t*7])) for t in range(2)]}
        except ValueError: pass
    audit=[{"pass":0,"shot":0,"linear_target":0,"goal":0,"engine_own_goal":0,"forward_pass_launch":0,"backward_pass_launch":0,"lateral_pass_launch":0} for _ in range(2)]
    events=directory/"events.tsv"
    if events.exists():
        for line in events.read_text().splitlines():
            try:
                v=line.split("\t"); kind=v[0]; t=int(v[2])
                if t not in (0,1) or kind not in audit[t]: continue
                audit[t][kind]+=1
                if kind=="goal": audit[t]["engine_own_goal"]+=int(v[3])
                if kind=="pass":
                    vx=float(v[8]); side=float(v[11]); advance=-side*vx
                    key="forward_pass_launch" if advance>1 else "backward_pass_launch" if advance< -1 else "lateral_pass_launch"
                    audit[t][key]+=1
                if kind in ("pass","shot"):
                    add(t,kind+"_launch_speed_mps",math.sqrt(sum(float(v[k])**2 for k in (8,9,10))))
            except (ValueError,IndexError): continue
    if final:
        for t in range(2):
            ft=final["teams"][t]; at=audit[t]
            at["counter_deltas"]={k:at[k]-ft[c] for k,c in (("pass","passes"),("shot","shots"),("linear_target","shots_on_target"),("goal","goals"))}
    intents=last.get("movement_intents",[]) if last else []
    intent_names=["hold","walk","support","run","sprint","recover","exempt"]
    trace_keys=["requested_mps","strategy_mps","pre_quant_mps","legacy_quant_mps","final_command_mps","clip_outgoing_mps","physics_outgoing_mps","continuous_fraction","actual_mps"]
    trace_summary=[{intent_names[i]:{"samples":r["n"],"actual_under_2_fraction":round(r["actual_under_2"]/r["n"],4),
                      **{k:round(x/r["n"],4) for k,x in zip(trace_keys,r["sums"])}}
                    for i,r in team.items()} for team in traces]
    result={"runner_version":"2.2","evolution":evolution,"seed":seed,"movement_101":True,"movement_revision_b":revision_b,
            "movement_chain":trace_summary,
            "movement_intents":[dict(zip(intent_names,t)) for t in intents],
            "presets":list(pair),"names":[NAMES[x] if x>=0 else "Native baseline" for x in pair],"frames":rows,"verified_frames":valid,
            "unverified_frames":mismatch,"malformed_frames":malformed,"live_frames":live,"final":final,
            "unique_possession_frames":unique_frames,"observed_live_seconds":round(observed_seconds,2),
            "third_live_seconds":[round(x,2) for x in phase_seconds],"event_audit":audit,
            "last_match_ms":last.get("match_ms") if last else None,
            "team_means":[{k:mean(v) for k,v in d.items()} for d in metrics],
            "definitions":{"speed_bins_mps":[0.3,2,6],"defensive_depth":"four deepest after excluding deepest player; role proxy, not exact defensive line","duration":"15 minute active simulation scaled to 90 minute match clock","possession":"single HasUniquePossession player; excludes contested and free ball frames","pressing":"defending players near or moving toward ball, not intent","passing_lanes":"geometric proxy, opponents within 1.5m of line; not actual interception prediction","shots_on_target":"legacy linear projection; contact and goal events audited separately","seeds":"paired initial seeds, scheduling may diverge"}}
    result["ok"]=bool(final and final["match_ms"]>=5400000 and live>=100 and valid>=rows*0.98 and len(intents)==2 and sum(map(sum,intents))>0 and all(t for t in traces))
    (directory/"report.json").write_text(json.dumps(result,indent=2))
    if path.exists():
        with path.open("rb") as a,gzip.open(directory/"frames.jsonl.gz","wb",compresslevel=5) as b:
            import shutil; shutil.copyfileobj(a,b)
        path.unlink()
    return result

def run_case(index,build,out):
    evolution,pair,seed,revision_b=CASES[index]
    directory=(out/f"match-{index+1:02}").resolve(); directory.mkdir(parents=True,exist_ok=True)
    # CPU mode 0; original toggle or Evolution; real parser for tactics.
    (directory/"horizon_touch.txt").write_text(f"1 0 0 0 0 {int(evolution)} 0 0.75 {pair[0]} {pair[1]}\n")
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
    env=dict(os.environ,HZ_RESEARCH_DIR=str(directory),HZ_RESEARCH_SEED=str(seed),HZ_MOVEMENT_101="1",HZ_MOVEMENT_REV_B=str(int(revision_b)),SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy",ALSOFT_DRIVERS="null")
    with (directory/"engine.log").open("w") as log:
        p=subprocess.Popen([str(build/"main")],cwd=directory,env=env,stdout=log,stderr=subprocess.STDOUT)
        deadline=time.monotonic()+2400
        try:
            while p.poll() is None and time.monotonic()<deadline and not (directory/"finished.txt").exists():
                time.sleep(0.5)
            if (directory/"finished.txt").exists(): time.sleep(1)
        finally:
            if p.poll() is None:
                p.terminate()
                try: p.wait(timeout=10)
                except subprocess.TimeoutExpired: p.kill(); p.wait()
    r=analyse(directory,pair,evolution,seed,revision_b)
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
