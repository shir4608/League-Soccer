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
    # Read-only instrumentation, actual per-player database stats and team AI orders.
    edit(m,r'        << ",\"has_ball\":" << (p->HasUniquePossession()?"true":"false");',
         r'''        << ",\"has_ball\":" << (p->HasUniquePossession()?"true":"false")
        << ",\"role\":" << static_cast<int>(p->GetFormationEntry().role)
        << ",\"skill\":[" << p->GetStat("technical_shortpass") << ','
        << p->GetStat("technical_ballcontrol") << ',' << p->GetStat("technical_dribble") << ','
        << p->GetStat("technical_shot") << ',' << p->GetStat("mental_workrate") << ','
        << p->GetStat("physical_stamina") << ']';''')
    edit(m,r'      << ",\"possession_ms\":" << d->GetPossessionTime_ms(t)',
         r'''      << ",\"coach_run\":" << (GetTeam(t)->GetController()->GetEndApplyAttackingRun_ms()>GetActualTime_ms() && GetTeam(t)->GetController()->GetAttackingRunPlayer()?GetTeam(t)->GetController()->GetAttackingRunPlayer()->GetID():-1)
      << ",\"coach_press\":" << (GetTeam(t)->GetController()->GetEndApplyTeamPressure_ms()>GetActualTime_ms() && GetTeam(t)->GetController()->GetTeamPressurePlayer()?GetTeam(t)->GetController()->GetTeamPressurePlayer()->GetID():-1)
      << ",\"possession_ms\":" << d->GetPossessionTime_ms(t)''')
    prepare_intelligence()
    prepare_execution_audit()
    print("Prepared Tactical Identity 1.0: matched coach presets, no experimental IQ")


def prepare_intelligence():
    # Research only: candidate is explicitly gated, baseline retains identical
    # command priorities, tactics, database, and movement. No human controller edits.
    el="src/onthepitch/player/controller/elizacontroller.cpp"
    m="src/onthepitch/match.cpp"
    header=r'''#pragma once
#include "horizon_rhythm.hpp"
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdlib>
namespace HorizonIQ {
enum Metric { OpportunityCandidate, ProgressivePassQueued, SupportImproved, QualityShotPrioritized, Count };
inline std::atomic<unsigned long> counts[2][Count]{};
inline bool enabled() {
  const char* v=std::getenv("HZ_FOOTBALL_IQ");
  return HorizonEvolutionEnabled() && v && v[0]=='1';
}
inline float unit(float x) { return std::clamp(x,0.f,1.f); }
inline void note(int t,Metric k) { if(t>=0 && t<2) counts[t][k].fetch_add(1,std::memory_order_relaxed); }
// A geometric estimate, not a new physics or interception model.
inline float lane(float ax,float ay,float bx,float by,float ox,float oy) {
  const float dx=bx-ax,dy=by-ay,d2=dx*dx+dy*dy;
  if(d2<1.f) return 0.f;
  const float u=((ox-ax)*dx+(oy-ay)*dy)/d2;
  if(u<0.10f || u>1.f) return 1.f;
  return unit(std::hypot(ox-ax-u*dx,oy-ay-u*dy)/3.5f);
}
}
'''
    (ROOT/"src/onthepitch/horizon_iq.hpp").write_text(header)
    edit(el,'#include "../../horizon_movement.hpp"','#include "../../horizon_movement.hpp"\n#include "../../horizon_iq.hpp"')
    edit(m,'#include "horizon_movement.hpp"','#include "horizon_movement.hpp"\n#include "horizon_iq.hpp"')
    edit("src/gamedefines.hpp","  bool hzContinuous=false;","  bool hzContinuous=false;\n  bool hzResearchClearance=false;")
    # A shot-shaped emergency clearance remains legal but is identified in both variants.
    edit(el,"  command.desiredFunctionType = e_FunctionType_Shot;\n  command.touchInfo.inputPower = 0.6f;",
         "  command.desiredFunctionType = e_FunctionType_Shot;\n  command.hzResearchClearance=true;\n  command.touchInfo.inputPower = 0.6f;")
    edit(el,"  command.desiredFunctionType = e_FunctionType_LongPass;\n  command.touchInfo.inputPower = 0.8f;",
         "  command.desiredFunctionType = e_FunctionType_LongPass;\n  command.hzResearchClearance=false;\n  command.touchInfo.inputPower = 0.8f;")
    # The contact logging anchor appears twice (pass, shot).
    p=ROOT/"src/onthepitch/player/humanoid/humanoid.cpp"
    z=p.read_text()
    a=r"             << '\t' << team->GetSide() << '\n';"
    assert z.count(a)==2,(a,z.count(a))
    p.write_text(z.replace(a,r"             << '\t' << team->GetSide() << '\t' << (currentAnim->originatingCommand.hzResearchClearance?1:0) << '\n';"))
    # Use existing vision, attacking positioning and tactical instructions.
    # Allow a promising forward runner to enter the original pass evaluator,
    # but require its existing interception-odds test before a score bonus.
    edit(el,"      if (progressiveCandidate || supportCandidate || recycle) {",r'''      const bool iq=HorizonIQ::enabled() && evo && match->IsInPlay() && !match->IsInSetPiece();
      const float vision=CastPlayer()->GetStat("mental_vision");
      const float forwardSpeed=mates.at(i)->GetMovement().coords[0]*-team->GetSide();
      const float receiverSkill=mates.at(i)->GetStat("mental_offensivepositioning");
      const float predictedAdvance=advance+std::clamp(forwardSpeed,0.f,7.f)*0.55f;
      const float offside=iq?AI_GetOffsideLine(match,_mentalImage,abs(team->GetID()-1)):0.f;
      const bool onside=mates.at(i)->GetPosition().coords[0]*-team->GetSide()<=
         std::max(0.f,std::max(offside*-team->GetSide(),player->GetPosition().coords[0]*-team->GetSide()))-0.15f;
      const bool iqRun=iq && onside && mates.at(i)->GetFormationEntry().role!=e_PlayerRole_GK &&
          advance>2.f && predictedAdvance>7.f && distance<34.f && forwardSpeed>1.8f &&
          mateSit.spaceRating>0.35f && vision>0.25f;
      if(iqRun) HorizonIQ::note(tid,HorizonIQ::OpportunityCandidate);
      if (progressiveCandidate || supportCandidate || recycle || iqRun) {''')
    edit(el,"        float totalRating = mateRating.tacticalDiffRating * tacticalDiffWeight +",r'''        if(iqRun && mateRating.passRating>0.43f) {
          const float direct=orders?HorizonTeamOrder(tid,HorizonTactics::Directness)/4.f:0.5f;
          mateRating.supportRating+=0.40f*(0.45f+0.55f*vision)*
              (0.6f+0.4f*receiverSkill)*(0.65f+0.35f*direct)*
              HorizonIQ::unit(predictedAdvance/20.f)*mateRating.passRating;
        }
        float totalRating = mateRating.tacticalDiffRating * tacticalDiffWeight +''')
    # Record where the normal pass is queued. A clear close shot can be tried
    # first, while original panic clearance priority remains untouched.
    edit(el,"  if (bestMateRating.player != 0) {\n    _AddPass(commandQueue, bestMateRating.player, bestMateRating.passType);\n  }",r'''  const size_t iqAttackStart=commandQueue.size();
  if (bestMateRating.player != 0) {
    _AddPass(commandQueue, bestMateRating.player, bestMateRating.passType);
    if(HorizonIQ::enabled() && evo && (bestMateRating.player->GetPosition()-player->GetPosition()).coords[0]*-team->GetSide()>7.f)
      HorizonIQ::note(tid,HorizonIQ::ProgressivePassQueued);
  }''')
    edit(el,"      commandQueue.push_back(command);\n    }\n  }\n\n  e_Velocity enumVelocity",r'''      const float actualGoalDistance=(Vector3(pitchHalfW*-team->GetSide(),0,0)-player->GetPosition()).GetLength();
      const float shotSkill=player->GetStat("technical_shot");
      const float central=HorizonIQ::unit(1.f-fabs(player->GetPosition().coords[1])/19.f);
      const float quality=odds*(0.55f+0.45f*central)*(0.7f+0.3f*shotSkill);
      const float passAlternative=bestMateRating.player?bestMateRating.passRating:0.f;
      const bool preferShot=HorizonIQ::enabled() && evo && match->IsInPlay() && !match->IsInSetPiece() &&
          actualGoalDistance<19.f && quality>0.49f && quality+0.18f>passAlternative &&
          player->GetPosition().coords[0]*-team->GetSide()>pitchHalfW-19.f;
      if(preferShot) {
        commandQueue.insert(commandQueue.begin()+iqAttackStart,command);
        HorizonIQ::note(tid,HorizonIQ::QualityShotPrioritized);
      } else commandQueue.push_back(command);
    }
  }

  e_Velocity enumVelocity''')
    # Add a bounded local support search to one existing forward-support role,
    # not a team-wide swarm. The original position and offside clamp remain.
    edit(el,"  float margin = 0.08f;\n  if (forceNoOffside)",r'''  if(HorizonIQ::enabled() && match->IsInPlay() && !match->IsInSetPiece() &&
      team->GetController()->HasHorizonRhythmPossession() &&
      player==team->GetController()->GetForwardSupportPlayer() &&
      player!=designatedPlayer && !CastPlayer()->HasPossession() && !makeRun &&
      dynamicMindSet>0.45f && ballDistance>8.f && ballDistance<32.f) {
    const float skill=CastPlayer()->GetStat("mental_offensivepositioning");
    const float direction=-team->GetSide();
    const float width=HorizonTeamPreset(team->GetID())>=0?
        HorizonTeamOrder(team->GetID(),HorizonTactics::Width)/4.f:0.5f;
    std::vector<PlayerImage> enemies;
    mentalImage->GetTeamPlayerImages(abs(team->GetID()-1),-1,enemies);
    std::vector<PlayerImage> friends;
    mentalImage->GetTeamPlayerImages(team->GetID(),player->GetID(),friends);
    auto evaluate=[&](const Vector3& q) {
      if(fabs(q.coords[1])>pitchHalfH-1.f || q.coords[0]*direction>pitchHalfW-1.f ||
          q.coords[0]*direction>std::max(0.f,std::max(offsideX*direction,mainManPos.coords[0]*direction))-0.75f)
        return -10.f;
      float free=1.f,lane=1.f,spacing=1.f;
      for(const auto& op:enemies) {
        const auto r=op.position+op.movement*0.25f;
        free=std::min(free,HorizonIQ::unit((r-q).Get2D().GetLength()/5.f));
        lane=std::min(lane,HorizonIQ::lane(mainManPos.coords[0],mainManPos.coords[1],
          q.coords[0],q.coords[1],r.coords[0],r.coords[1]));
      }
      for(const auto& mate:friends)
        spacing=std::min(spacing,HorizonIQ::unit((mate.position-q).Get2D().GetLength()/6.f));
      const float advance=(q.coords[0]-currentPos.coords[0])*direction;
      const float drift=(q-forceFieldPosition).GetLength();
      const float widthBias=(2.f*width-1.f)*fabs(q.coords[1])/pitchHalfH;
      return 0.34f*free+0.32f*lane+0.18f*spacing+0.16f*HorizonIQ::unit(advance/8.f)
          +0.07f*widthBias-0.022f*drift;
    };
    Vector3 best=forceFieldPosition;
    const float oldScore=evaluate(best);
    float bestScore=oldScore;
    for(float x:{0.f,2.5f,5.f}) for(float y:{-3.f,0.f,3.f}) {
      Vector3 q=forceFieldPosition+Vector3(direction*x,y,0);
      const float score=evaluate(q);
      if(score>bestScore){bestScore=score;best=q;}
    }
    if(bestScore>oldScore+0.08f && bestScore>0.36f) {
      forceFieldPosition=forceFieldPosition+(best-forceFieldPosition)*(0.45f+0.45f*skill);
      HorizonIQ::note(team->GetID(),HorizonIQ::SupportImproved);
    }
  }
  float margin = 0.08f;
  if (forceNoOffside)''')
    edit(m,r'    << ",\"controls_v\":1"',r'''    << ",\"football_iq\":" << (HorizonIQ::enabled()?"true":"false")
    << ",\"controls_v\":1"''')
    edit(m,r'  o << "],\"research_stats\":[";',r'''  o << "],\"iq_counts\":[";
  for(int t=0;t<2;++t) {
    if(t) o << ',';
    o << '[';
    for(int k=0;k<HorizonIQ::Count;++k) {
      if(k) o << ',';
      o << HorizonIQ::counts[t][k].load(std::memory_order_relaxed);
    }
    o << ']';
  }
  o << "],\"research_stats\":[";''')


def prepare_execution_audit():
    # Observational only. Each offensive queue candidate gets its own ID,
    # retained in originatingCommand through selection and actual contact.
    h="src/onthepitch/player/humanoid/humanoid.cpp"
    edit("src/gamedefines.hpp","  bool hzResearchClearance=false;","  bool hzResearchClearance=false;\n  unsigned long long hzExecID=0;")
    edit(h,'#include <cstdlib>','#include <cstdlib>\n#include <atomic>')
    edit(h,"const bool spatialDebugPilons = false;",r'''namespace {
std::atomic<unsigned long long> hzExecNext{0};
int hzExecKind(const PlayerCommand& c) {
  if(c.desiredFunctionType==e_FunctionType_Shot) return c.hzResearchClearance?5:4;
  if(c.desiredFunctionType==e_FunctionType_ShortPass) return 1;
  if(c.desiredFunctionType==e_FunctionType_LongPass) return 2;
  if(c.desiredFunctionType==e_FunctionType_HighPass) return 3;
  return 0;
}
void hzExecLog(const char* stage,unsigned long tm,int team,int player,
               const PlayerCommand& c,int code=0,float a=0,float b=0,float d=0) {
  if(!c.hzExecID) return;
  const char* dir=std::getenv("HZ_RESEARCH_DIR");
  if(!dir) return;
  static thread_local std::ofstream out(std::string(dir)+"/execution.tsv",std::ios::app);
  out << stage << '\t' << tm << '\t' << team << '\t' << player << '\t'
      << c.hzExecID << '\t' << hzExecKind(c) << '\t' << code << '\t'
      << a << '\t' << b << '\t' << d << std::endl;
}
}
const bool spatialDebugPilons = false;''')
    edit(h,"    // iterate through the command queue and pick the first that is applicable",r'''    // Capture every proposed action, including those never tried because a
    // higher priority command succeeded. Do not change queue order.
    if(std::getenv("HZ_RESEARCH_DIR")) {
      for(unsigned int i=0;i<commandQueue.size();++i) {
        auto& c=commandQueue[i];
        if(!hzExecKind(c)) continue;
        c.hzExecID=++hzExecNext;
        const float gap=(match->GetBall()->Predict(0).Get2D()-spatialState.position).GetLength();
        const float goal=(Vector3(-team->GetSide()*pitchHalfW,0,0)-spatialState.position).GetLength();
        hzExecLog("queue",match->GetActualTime_ms(),team->GetID(),CastPlayer()->GetID(),c,
          i,gap,goal,match->IsInSetPiece()?1.f:0.f);
      }
    }
    // iterate through the command queue and pick the first that is applicable''')
    edit(h,"      found = SelectAnim(command, interruptAnim, preferPassAndShot);",r'''      hzExecLog("attempt",match->GetActualTime_ms(),team->GetID(),CastPlayer()->GetID(),command,
        static_cast<int>(interruptAnim));
      found = SelectAnim(command, interruptAnim, preferPassAndShot);
      if(found)
        hzExecLog("selected",match->GetActualTime_ms(),team->GetID(),CastPlayer()->GetID(),command,
          currentAnim->touchFrame,static_cast<float>(currentAnim->id));''')
    p=ROOT/h
    z=p.read_text()
    start=z.index("bool Humanoid::SelectAnim(")
    end=z.index("\n}",start)+2
    chunk=z[start:end]
    # Map existing early return locations to stable, explicit reason codes.
    # No rejection is overridden. Count final geometry/selection failure
    # separately from the initial crude animation library query.
    anchors=[
      ("  assert(command.desiredDirection.coords[2] == 0.0f);",r'''  auto hzReject=[&](int reason) {
    hzExecLog("rejected",match->GetActualTime_ms(),team->GetID(),CastPlayer()->GetID(),command,reason);
    return false;
  };
  assert(command.desiredDirection.coords[2] == 0.0f);'''),
      ("        ballDistanceOptimizeThreshold) {\n      return false;","        ballDistanceOptimizeThreshold) {\n      return hzReject(1);"),
      ("                .GetLength()) {  // ball moving away from player\n      return false;","                .GetLength()) {  // ball moving away from player\n      return hzReject(2);"),
      ("            .GetLength() > 2.0f)\n      return false;","            .GetLength() > 2.0f)\n      return hzReject(3);"),
      ("                .GetLength() < 1.5f) {\n      return false;","                .GetLength() < 1.5f) {\n      return hzReject(4);"),
      ("    } else\n      return false;\n  }\n\n  // printf(\"dataset size after crude selection", "    } else\n      return hzReject(5);\n  }\n\n  // printf(\"dataset size after crude selection"),
      ("    *previousAnim = *currentAnim;",r'''    if(currentAnim->originatingCommand.hzExecID && currentAnim->touchFrame>=currentAnim->frameNum)
      hzExecLog("replaced",match->GetActualTime_ms(),team->GetID(),CastPlayer()->GetID(),
        currentAnim->originatingCommand,static_cast<int>(localInterruptAnim),
        currentAnim->frameNum,currentAnim->touchFrame);
    *previousAnim = *currentAnim;'''),
      ("  return false;\n}","  return hzReject(6);\n}")
    ]
    for a,b in anchors:
        assert chunk.count(a)==1,(a,chunk.count(a))
        chunk=chunk.replace(a,b,1)
    # Remaining rejection branches are mostly movement/ball-control guards.
    # Tag them too, so every attempted attack has a terminal selection result.
    import re
    a=chunk.index("  assert(command.desiredDirection.coords[2] == 0.0f);")
    chunk=chunk[:a]+re.sub(r"\breturn false;", "return hzReject(7);",chunk[a:])
    p.write_text(z[:start]+chunk+z[end:])
    edit(h,"    if (fullBallDistance < touchableDistance &&\n        fabs(desiredBallHeight - match->GetBall()->Predict(0).coords[2]) < 1.0f) {",r'''    if(currentAnim->originatingCommand.hzExecID &&
       !(fullBallDistance<touchableDistance &&
         fabs(desiredBallHeight-match->GetBall()->Predict(0).coords[2])<1.0f))
      hzExecLog("missed",match->GetActualTime_ms(),team->GetID(),CastPlayer()->GetID(),
        currentAnim->originatingCommand,0,fullBallDistance,touchableDistance,
        fabs(desiredBallHeight-match->GetBall()->Predict(0).coords[2]));
    if (fullBallDistance < touchableDistance &&
        fabs(desiredBallHeight - match->GetBall()->Predict(0).coords[2]) < 1.0f) {''')
    for a in ("        match->GetMatchData()->AddPassAttempt(team->GetID());",
              "        match->GetMatchData()->AddShot(team->GetID());"):
        edit(h,a,a+r'''
        hzExecLog("contact",match->GetActualTime_ms(),team->GetID(),CastPlayer()->GetID(),
          currentAnim->originatingCommand,0,touchVec.GetLength(),fullBallDistance,touchableDistance);''')
    print("Execution audit prepared: queue, attempt, rejection, selection, replacement, miss and contact.")


def prepare_animation_audit():
    h="src/onthepitch/player/humanoid/humanoid.cpp"
    # Thread-local observation context only; no physics or selection changes.
    edit(h,"std::atomic<unsigned long long> hzExecNext{0};",r'''std::atomic<unsigned long long> hzExecNext{0};
struct HzAnimTrace {
  unsigned long long id=0;
  unsigned int clips=0,touches=0,bounds=0,height=0,radius=0,accepted=0;
  float bestRatio=1e9f,bestGap=1e9f,bestZ=1e9f,bestFrame=-1;
  float bestSpeed=0,bestLateral=0,bestRecent=0,bestAngle=0;
  float radiusRatio=1e9f,lateral=0;
  unsigned int initial=0,filtered=0;
  bool retained=false,search=false;
};
thread_local HzAnimTrace hzAnim;
void hzAnimFinish(bool selected) {
  if(!hzAnim.id) return;
  const char* dir=std::getenv("HZ_RESEARCH_DIR");
  if(!dir) return;
  static thread_local std::ofstream out(std::string(dir)+"/animation_audit.tsv",std::ios::app);
  out << hzAnim.id << '\t' << selected << '\t' << hzAnim.search << '\t'
      << hzAnim.initial << '\t' << hzAnim.filtered << '\t' << hzAnim.clips << '\t'
      << hzAnim.touches << '\t' << hzAnim.bounds << '\t' << hzAnim.height << '\t'
      << hzAnim.radius << '\t' << hzAnim.accepted << '\t' << hzAnim.retained << '\t'
      << hzAnim.bestRatio << '\t' << hzAnim.bestGap << '\t' << hzAnim.bestZ << '\t'
      << hzAnim.bestFrame << '\t' << hzAnim.bestSpeed << '\t' << hzAnim.bestLateral << '\t'
      << hzAnim.bestRecent << '\t' << hzAnim.bestAngle << std::endl;
  hzAnim=HzAnimTrace{};
}''')
    edit(h,'      found = SelectAnim(command, interruptAnim, preferPassAndShot);',r'''      hzAnim=HzAnimTrace{};
      hzAnim.id=command.hzExecID;
      found = SelectAnim(command, interruptAnim, preferPassAndShot);
      hzAnimFinish(found);''')
    # The same CrudeSelection call also occurs in ResetPosition; use the
    # following SelectAnim-only comment as part of the exact anchor.
    edit(h,'  anims->CrudeSelection(dataSet, query);\n  // if (command.desiredFunctionType == e_FunctionType_Special)',
           '  anims->CrudeSelection(dataSet, query);\n  if(hzAnim.id) hzAnim.initial=dataSet.size();\n  // if (command.desiredFunctionType == e_FunctionType_Special)')
    edit(h,"  int selectedAnimID = -1;","  if(hzAnim.id) hzAnim.filtered=dataSet.size();\n  int selectedAnimID = -1;")
    edit(h,"  if (adaptedActualBallPos2D.GetDistance(behindCenter) > allowedRadius) {",r'''  if(hzAnim.id) {
    hzAnim.radiusRatio=adaptedActualBallPos2D.GetDistance(behindCenter)/std::max(allowedRadius,0.00001f);
    hzAnim.lateral=fabs(animToActualBall.GetRotated2D(Vector3(0,-1,0).GetAngle2D(incomingMovement.GetNormalized(outgoingDirection))).coords[0]);
  }
  if (adaptedActualBallPos2D.GetDistance(behindCenter) > allowedRadius) {''')
    edit(h,"  // never allow touchanims when someone else is holding the ball in his/her hands\n  if (match->GetBallRetainer() != 0 && match->GetBallRetainer() != player)\n    return -1;",r'''  // never allow touchanims when someone else is holding the ball in his/her hands
  if(hzAnim.id) hzAnim.search=true;
  if (match->GetBallRetainer() != 0 && match->GetBallRetainer() != player) {
    if(hzAnim.id) hzAnim.retained=true;
    return -1;
  }''')
    edit(h,"  while (iter != sortedDataSet.end() && found == false) {","  while (iter != sortedDataSet.end() && found == false) {\n    if(hzAnim.id) ++hzAnim.clips;")
    edit(h,"    while (touchNum < totalTouches && found == false) {","    while (touchNum < totalTouches && found == false) {\n      if(hzAnim.id) ++hzAnim.touches;")
    edit(h,"          touchNum++;\n          continue;","          if(hzAnim.id) ++hzAnim.bounds;\n          touchNum++;\n          continue;")
    edit(h,"      if (ballDistanceZ < 0.22f) {",r'''      if(hzAnim.id) {
        hzAnim.bestZ=std::min(hzAnim.bestZ,ballDistanceZ);
        if(ballDistanceZ>=0.22f) ++hzAnim.height;
      }
      if (ballDistanceZ < 0.22f) {''')
    edit(h,"        if (bodyBallDistanceAdvantage >= 1.0f || match->GetBallRetainer() == player) {",r'''        if(hzAnim.id) {
          const bool ok=bodyBallDistanceAdvantage>=1.f || match->GetBallRetainer()==player;
          if(ok) ++hzAnim.accepted; else ++hzAnim.radius;
          if(hzAnim.radiusRatio<hzAnim.bestRatio) {
            hzAnim.bestRatio=hzAnim.radiusRatio;
            hzAnim.bestGap=actionSmuggleVec2D.GetLength();
            hzAnim.bestFrame=animTouchFrame;
            hzAnim.bestSpeed=incomingMovement.GetLength();
            hzAnim.bestLateral=hzAnim.lateral;
            hzAnim.bestRecent=lastTouchBias;
            hzAnim.bestAngle=fabs(predictedAngle);
          }
        }
        if (bodyBallDistanceAdvantage >= 1.0f || match->GetBallRetainer() == player) {''')
    print("Animation audit: command-level candidate filters and touch feasibility; no policy changes.")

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

# Matched side swaps, all with validated Revision B. Keep real database players.
# Same teams and balanced opponent within each seed/side block.
IDENTITY_PRESETS=(0,1,2,3,10)
CASES=[(True,(p,0) if side==0 else (0,p),seed,True,False)
       for side,seed in ((0,7101),(1,7102)) for p in IDENTITY_PRESETS]
NAMES=["Balanced","Wing Play","Gegenpress","Tiki-Taka","Vertical Tiki-Taka","Control Possession","Route One","Fluid Counter Attack","Direct Counter Attack","Catenaccio","Park the Bus"]
def mean(v): return round(statistics.fmean(v),4) if v else None
def analyse(directory,pair,evolution,seed,revision_b,iq):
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
        if bool(f.get("evolution_active"))!=evolution or f.get("tactic_presets")!=list(pair) or f.get("movement_101") is not True or f.get("movement_revision_b") is not revision_b or f.get("football_iq") is not iq:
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
    result["attack_audit"]=attack_audit(directory)
    result["runner_version"]="Tactical Identity 1.0"
    result["execution_audit"]=execution_audit(directory)
    ex=result["execution_audit"]
    result["tactical_identity"]=tactical_identity(directory)
    result["ok"]=result["ok"] and result["tactical_identity"]["valid"]
    result["ok"]=result["ok"] and ex["total"]["queued"]>0 and ex["total"]["contact"]>0 and ex["malformed"]==0 and ex["orphan"]==0
    result["football_iq"]=iq
    result["focal_team"]=0 if seed==7101 else 1
    result["focal_preset"]=pair[result["focal_team"]]
    result["comparison_block"]=seed
    result["iq_counts"]=[dict(zip(("opportunity_candidate","progressive_pass_queued","support_improved","quality_shot_prioritized"),v)) for v in (last or {}).get("iq_counts",[])]
    result["ok"]=result["ok"] and len(result["iq_counts"])==2
    result["ok"]=result["ok"] and bool(result["attack_audit"]["players"]) and all(len(p["skill"])==6 for p in result["attack_audit"]["players"])
    (directory/"report.json").write_text(json.dumps(result,indent=2))
    if path.exists():
        with path.open("rb") as a,gzip.open(directory/"frames.jsonl.gz","wb",compresslevel=5) as b:
            import shutil; shutil.copyfileobj(a,b)
        path.unlink()
    return result





def tactical_identity(directory):
    from collections import defaultdict,Counter
    from bisect import bisect_right
    sums=[defaultdict(lambda:[0.,0.]) for _ in range(2)]
    contexts=[defaultdict(lambda:defaultdict(lambda:[0.,0.])) for _ in range(2)]
    tr=[Counter(),Counter()]
    roster=[{},{}]
    timeline=[];last=None;last_owner=None;last_owned=None;transition=None
    def add(t,key,value,dt,ctx):
        for d in (sums[t],contexts[t][ctx]):
            d[key][0]+=value*dt;d[key][1]+=dt
    def finish(c,complete):
        if c is None:return
        gaining,losing,start,x0,maxx,near,regained=c
        if complete:
            tr[gaining]["gain_windows_completed"]+=1
            tr[gaining]["gain_progress_10m"]+=int(maxx-x0>=10)
            tr[gaining]["gain_progress_sum_m"]+=max(0,maxx-x0)
            tr[losing]["loss_windows_completed"]+=1
            tr[losing]["loss_regain_2s"]+=int(regained)
            tr[losing]["loss_double_pressure_2s"]+=int(near)
        else:
            tr[gaining]["gain_windows_censored"]+=1
    with (directory/"frames.jsonl").open() as source:
        for line in source:
            try:f=json.loads(line)
            except (ValueError,UnicodeError):continue
            now=f["sim_ms"];dt=(now-last)/1000 if last is not None else 0.;last=now
            live=bool(f.get("in_play") and not f.get("set_piece"))
            bx,by,bz=f["ball"]["pos"]
            timeline.append((now,live))
            for p in f["players"]:
                roster[p["team"]][p["id"]]={"id":p["id"],"role":p.get("role"),"skill":p.get("skill",[])}
            if not live or not 0<dt<=.1:
                finish(transition,False);transition=None;last_owner=None;last_owned=None
                continue
            owners=[p for p in f["players"] if p.get("has_ball")]
            owner=owners[0] if len(owners)==1 else None
            own=owner["team"] if owner else None
            side=[q["side"] for q in f["research_stats"]]
            if transition is not None:
                gaining,losing,start,x0,maxx,near,regained=transition
                if now-start>2000:
                    finish(transition,True);transition=None
                else:
                    if own==gaining:transition[4]=max(maxx,-side[gaining]*bx)
                    if own==losing:transition[6]=True
                    if owner and own==gaining:
                        ax,ay=owner["pos"][:2]
                        close=sum(math.hypot(p["pos"][0]-ax,p["pos"][1]-ay)<=3 for p in f["players"] if p["team"]==losing and not p.get("gk"))
                        if close>=2:transition[5]=True
            if own is not None:
                if last_owner is not None and own!=last_owner and last_owned is not None and now-last_owned<=800 and transition is None:
                    x=-side[own]*bx
                    transition=[own,last_owner,now,x,x,False,False]
                last_owner=own;last_owned=now
            elif last_owned is not None and now-last_owned>800:
                last_owner=None;last_owned=None
            if owner is None:continue
            ax,ay=owner["pos"][:2]
            for t in (0,1):
                ps=[p for p in f["players"] if p["team"]==t and not p.get("gk")]
                if len(ps)<4:continue
                x=[-side[t]*p["pos"][0] for p in ps];y=[p["pos"][1] for p in ps]
                ballx=-side[t]*bx
                zone="defensive" if ballx<-18.33 else "attacking" if ballx>18.33 else "middle"
                phase="attack" if own==t else "defend"
                ctx=phase+"_"+zone
                add(t,phase+"_width_m",max(y)-min(y),dt,ctx)
                add(t,phase+"_length_m",max(x)-min(x),dt,ctx)
                add(t,phase+"_deepest_four_x_m",statistics.fmean(sorted(x)[:4]),dt,ctx)
                add(t,phase+"_centroid_x_m",statistics.fmean(x),dt,ctx)
                add(t,phase+"_wide_players",sum(abs(v)>=23 for v in y),dt,ctx)
                add(t,phase+"_speed_mps",statistics.fmean(math.hypot(*p["vel"][:2]) for p in ps),dt,ctx)
                distances=[math.hypot(p["pos"][0]-ax,p["pos"][1]-ay) for p in ps]
                if own!=t:
                    add(t,"nearest_defender_m",min(distances),dt,ctx)
                    add(t,"double_pressure_fraction",float(sum(d<=3 for d in distances)>=2),dt,ctx)
                    close=0
                    for p,d in zip(ps,distances):
                        if .01<d<=8:
                            vx,vy=p["vel"][:2]
                            if ((ax-p["pos"][0])*vx+(ay-p["pos"][1])*vy)/d>1:close+=1
                    add(t,"closing_defenders_8m",close,dt,ctx)
                    add(t,"behind_ball_fraction",sum(v<ballx for v in x)/len(x),dt,ctx)
                else:
                    mates=[(p,d) for p,d in zip(ps,distances) if p["id"]!=owner["id"]]
                    opponents=[p for p in f["players"] if p["team"]!=t]
                    available=[];runners=0
                    for p,d in mates:
                        dx=p["pos"][0]-ax;dy=p["pos"][1]-ay
                        if -side[t]*dx>2 and -side[t]*p["vel"][0]>3:runners+=1
                        if not 4<=d<=18:continue
                        clear=True
                        for op in opponents:
                            ox,oy=op["pos"][:2]
                            k=((ox-ax)*dx+(oy-ay)*dy)/(d*d)
                            if 0<=k<=1 and math.hypot(ox-ax-k*dx,oy-ay-k*dy)<1.5:clear=False;break
                        if clear:available.append((dx,dy))
                    add(t,"short_support_options",len(available),dt,ctx)
                    triangle=any((a*c+b*d)/(math.hypot(a,b)*math.hypot(c,d))<math.cos(math.radians(35))
                        for i,(a,b) in enumerate(available) for c,d in available[:i])
                    add(t,"support_triangle_fraction",float(triangle),dt,ctx)
                    add(t,"forward_offball_runners",runners,dt,ctx)
                    add(t,"wide_ball_fraction",float(abs(by)>=23),dt,ctx)
    finish(transition,False)
    times=[a[0] for a in timeline]
    passes=[Counter(),Counter()];last_pass=[None,None];intervals=[[],[]]
    with (directory/"events.tsv").open() as source:
        for line in source:
            v=line.rstrip("\n").split("\t")
            if len(v)<12 or v[0]!="pass":continue
            tm,t,fn=int(v[1]),int(v[2]),int(v[4])
            if t not in (0,1):continue
            i=bisect_right(times,tm)-1
            if i<0 or tm-times[i]>100 or not timeline[i][1]:continue
            x,y,z,vx,vy,vz,side=map(float,v[5:12])
            p=passes[t];p["open_play"]+=1
            p[{4:"short",5:"through_long",6:"high"}.get(fn,"other")]+=1
            p["forward"]+=int(-side*vx>1);p["wide_origin"]+=int(abs(y)>=23)
            p["switch_direction_proxy"]+=int(abs(vy)>8 and y*vy<0 and abs(y)>12)
            if last_pass[t] is not None and 0<tm-last_pass[t]<=3000:intervals[t].append(tm-last_pass[t])
            last_pass[t]=tm
    def pack(d):
        return {k:{"mean":round(v[0]/v[1],4),"seconds":round(v[1],3)} for k,v in d.items() if v[1]>0}
    return {"valid":all(len(r)==11 for r in roster) and all(s for s in sums),
        "roster":[sorted(r.values(),key=lambda p:p["id"]) for r in roster],
        "teams":[{"metrics":pack(sums[t]),"by_phase_ball_zone":{k:pack(v) for k,v in contexts[t].items()},
                  "transitions":dict(tr[t]),"passes":dict(passes[t]),"pass_interval_under_3s_ms_median":round(statistics.median(intervals[t]),1) if intervals[t] else None} for t in (0,1)],
        "definitions":{"focal":"same database sides and seed within block; opponent Balanced; IQ off",
          "context":"own-goal normalized x, open play unique possession, conditioned by ball third",
          "transition":"observed change of unique possession within 800ms; nonoverlapping two-second windows; stoppage censored",
          "pressure":"actual nearby defenders and velocity toward owner, not coach requests",
          "support_triangle":"two unobstructed 4-18m geometric lanes >=35 degrees apart; proxy",
          "switch_direction_proxy":"lateral launch toward opposite side, not verified completed switch",
          "pass_interval":"successive same-team launches <=3s; not necessarily same possession",
          "limitations":"two seed/side blocks; scheduling diverges; no human perceptual test; formation and roster not manipulated"}}

def animation_audit(directory):
    from collections import Counter,defaultdict
    p=directory/"animation_audit.tsv"
    kinds={}
    with (directory/"execution.tsv").open() as f:
        for line in f:
            v=line.rstrip("\n").split("\t")
            if len(v)==10 and v[0]=="queue":
                kinds[int(v[4])]=(int(v[5]),float(v[9])!=0)
    groups=defaultdict(list)
    malformed=0
    seen=set()
    for line in p.open() if p.exists() else ():
        try:
            v=line.rstrip("\n").split("\t")
            if len(v)!=20:raise ValueError("columns")
            uid=int(v[0])
            if uid in seen or uid not in kinds:raise ValueError("id")
            seen.add(uid)
            a=list(map(int,v[1:12]));b=list(map(float,v[12:]))
            kind,setpiece=kinds[uid]
            groups["all"].append((a,b))
            groups["set_pieces" if setpiece else {1:"short_pass",2:"through_pass",3:"high_pass",4:"attack_shot",5:"clearance"}[kind]].append((a,b))
        except (ValueError,KeyError):malformed+=1
    def dist(v):
        if not v:return {"n":0,"median":None,"p90":None}
        v=sorted(v)
        return {"n":len(v),"median":round(statistics.median(v),4),"p90":round(v[math.ceil(len(v)*.9)-1],4)}
    def summary(rows):
        c=Counter();values=defaultdict(list);speed=defaultdict(Counter);recent=defaultdict(Counter)
        for a,b in rows:
            selected,search,initial,filtered,clips,touches,bounds,height,radius,accepted,retained=a
            ratio,gap,z,frame,vel,lateral,last,angle=b
            c["attempts"]+=1;c["selected"]+=selected
            for name,n in zip(("clips","touches","out_of_bounds","height_denied","radius_denied","touch_accepted"),(clips,touches,bounds,height,radius,accepted)):c[name]+=n
            if selected:reason="selected"
            elif retained:reason="ball_retained_by_other"
            elif not search:reason="before_touch_search"
            elif not clips:reason="no_candidates"
            elif accepted:reason="post_search_rejection"
            elif radius:reason="horizontal_reach"
            elif height:reason="height_only_or_bounds"
            elif bounds:reason="bounds_only"
            else:reason="no_touch_frames"
            c[reason]+=1
            if search:
                values["initial_candidates"].append(initial);values["filtered_candidates"].append(filtered)
            if ratio<1e8:
                k="selected" if selected else "rejected"
                for name,val in zip(("ratio","gap_m","touch_frame_ms","speed_mps","lateral_m","recent_touch_bias","outgoing_angle_rad"),(ratio,gap,frame*10,vel,lateral,last,angle)):values[k+"_"+name].append(val)
                speed["0-2" if vel<2 else "2-4" if vel<4 else "4-6" if vel<6 else "6+" ][k]+=1
                recent["0-.25" if last<.25 else ".25-.5" if last<.5 else ".5-.75" if last<.75 else ".75-1"][k]+=1
                if not selected:
                    for threshold in (1.05,1.1,1.2,1.5,2.0):
                        c["near_miss_ratio_le_"+str(threshold)]+=int(ratio<=threshold)
            if z<1e8:values["min_adjusted_height_gap_m"].append(z)
        return {"counts":dict(c),"distributions":{k:dist(v) for k,v in values.items()},"best_candidate_speed_bins":{k:dict(v) for k,v in speed.items()},"best_candidate_recent_touch_bins":{k:dict(v) for k,v in recent.items()}}
    return {"groups":{k:summary(v) for k,v in groups.items()},"malformed":malformed,"rows":len(seen),
            "definitions":{"candidate":"existing animation/touch checked in normal order, stops on first feasible result",
            "ratio":"deformed horizontal distance divided by existing allowed radius; <=1 passes",
            "near_miss":"counterfactual margin only; does not predict actual success if limits changed",
            "height":"adjusted engine height gap after modifiers, not raw height",
            "best_candidate":"lowest ratio among height-qualified frames actually tested; speed and recent-touch association not causal",
            "before_touch_search":"early guards or crude animation filtering; see execution_audit for exact branches",
            "lateral":"deformed lateral component; not raw world displacement",
            "outgoing_angle":"absolute adapted outgoing animation angle relative to current body frame"}}

def execution_audit(directory):
    from collections import Counter, defaultdict
    p=directory/"execution.tsv"
    rows={}
    malformed=0
    orphan=0
    # One command ID is a candidate, not a unique football opportunity.
    # Group contiguous same-player, same-action proposals into episodes for
    # a separate, explicitly approximate opportunity count.
    for line in p.open() if p.exists() else ():
        try:
            stage,tm,team,player,uid,kind,code,a,b,d=line.rstrip("\n").split("\t")
            tm,team,player,uid,kind,code=map(int,(tm,team,player,uid,kind,code))
            a,b,d=map(float,(a,b,d))
            if team not in (0,1) or kind not in range(1,6):continue
            if stage=="queue":
                rows[uid]={"t":tm,"team":team,"p":player,"kind":kind,"index":code,"gap":a,"goal":b,"setpiece":bool(d),"events":{}}
            elif uid in rows:
                rows[uid]["events"][stage]=(tm,code,a,b,d)
            else:orphan+=1
        except (ValueError,IndexError):malformed+=1
    reasons={1:"ball_too_far",2:"ball_moving_away",3:"stale_ball_prediction",
             4:"similar_requeue",5:"no_crude_animation",6:"no_feasible_final_animation_or_requeue",7:"other_selection_guard"}
    def distribution(v):
        if not v:return {"n":0,"median":None,"p90":None,"mean":None}
        v=sorted(v)
        return {"n":len(v),"median":round(statistics.median(v),2),"p90":round(v[math.ceil(len(v)*.9)-1],2),"mean":round(statistics.mean(v),2)}
    def summarize(group):
        c=Counter();rej=Counter();qwait=[];swait=[];ewait=[];miss=[];chosenFrames=[]
        buckets=defaultdict(list)
        for r in group:
            e=r["events"];c["queued"]+=1
            for k in ("attempt","selected","rejected","contact","missed","replaced"):
                c[k]+=int(k in e)
            if "attempt" not in e:c["not_attempted"]+=1
            if "attempt" in e and "selected" not in e and "rejected" not in e:c["attempt_unresolved"]+=1
            if "selected" in e and not any(k in e for k in ("contact","missed","replaced")):c["selected_unresolved"]+=1
            if "rejected" in e:rej[reasons.get(e["rejected"][1],"unknown")]+=1
            if "selected" in e:
                qwait.append(e["selected"][0]-r["t"])
                chosenFrames.append(e["selected"][1]*10)
            if "selected" in e and "contact" in e:swait.append(e["contact"][0]-e["selected"][0])
            if "missed" in e:miss.append(e["missed"][2])
            buckets[(r["team"],r["p"],r["kind"])].append(r)
        for rr in buckets.values():
            prev=None; episode=[]
            def finish():
                if not episode:return
                c["episodes"]+=1
                events=set().union(*(r["events"].keys() for r in episode))
                for stage in ("attempt","selected","contact","missed","replaced"):
                    c["episodes_"+stage]+=int(stage in events)
                if "contact" in events:
                    contacts=[r["events"]["contact"][0] for r in episode if "contact" in r["events"]]
                    ewait.append(min(contacts)-episode[0]["t"])
            for r in sorted(rr,key=lambda x:x["t"]):
                if prev is not None and (r["t"]-prev["t"]>250 or r["setpiece"]!=prev["setpiece"]):
                    finish();episode=[]
                episode.append(r);prev=r
                if "selected" in r["events"]:
                    finish();episode=[];prev=None
            finish()
        keys=("queued","attempt","not_attempted","selected","rejected","contact","missed","replaced","attempt_unresolved","selected_unresolved","episodes","episodes_attempt","episodes_selected","episodes_contact","episodes_missed","episodes_replaced")
        return {**{k:c[k] for k in keys},"reasons":dict(rej),
                "selection_same_queue_ms":distribution(qwait),"selected_to_contact_ms":distribution(swait),
                "episode_first_queue_to_contact_ms":distribution(ewait),
                "planned_touch_frame_ms":distribution(chosenFrames),"miss_distance_m":distribution(miss)}
    labels={1:"short_pass",2:"through_pass",3:"high_pass",4:"attack_shot",5:"panic_clearance_shot"}
    groups={}
    for kind,label in labels.items():
        groups[label]=summarize([r for r in rows.values() if r["kind"]==kind and not r["setpiece"]])
    groups["set_pieces"]=summarize([r for r in rows.values() if r["setpiece"]])
    allrows=list(rows.values())
    # Goal distance is a positional proxy, not xG. Compare opportunities
    # inside 19m with other proposed shots, not an asserted quality label.
    groups["close_attack_shot"]=summarize([r for r in allrows if r["kind"]==4 and not r["setpiece"] and r["goal"]<19])
    total=summarize(allrows)
    return {"groups":groups,"total":total,"malformed":malformed,"orphan":orphan,
            "definitions":{"queued":"one candidate per controller queue, including skipped alternatives",
            "episode":"same player and action, <=250 simulated ms between proposals; split after selection; heuristic only",
            "not_attempted":"earlier command selected before this candidate was reached",
            "selected_unresolved":"no observed contact, miss or replacement; resets or end of match can censor",
            "timing":"actual simulation milliseconds; queue is sampled when controller is asked, not earliest internal intent",
            "close_attack_shot":"goal distance <19m at queue creation, not xG",
            "reasons":"existing return branches; final feasibility failure may combine multiple filters"}}

def attack_audit(directory):
    from collections import Counter
    from bisect import bisect_right
    teams=[{"pass_types":Counter(),"pass_origin":Counter(),"pass_direction":Counter(),"shot_zones":Counter(),
            "chains":0,"chains_final_third":0,"chains_box":0,"chains_shot":0,"entries_third":Counter(),"entries_box":0,
            "turnover_shots_4s":0,"chain_duration":[],"chain_progress":[],"chain_passes":[],
            "coach_run_seconds":0.0,"coach_press_seconds":0.0,"coach_run_episodes":0,"coach_press_episodes":0,
            "coach_run_active_forward_seconds":0.0,"coach_press_active_closing_seconds":0.0,
            "observed_live_seconds":0.0,"possessed_seconds":0.0,"far_offball_seconds":0.0,"far_forward_seconds":0.0,
            "open_forward_options_when_owned":[],"shot_distance":[]} for _ in range(2)]
    profiles={};events=[];spans=[];chain=None;last=None;last_owner=None;last_owned=None;coach_prev=[[-1,-1],[-1,-1]]
    def finish():
        nonlocal chain
        if chain is None:return
        t,start,end,initial,maxx,third,box,transition=chain
        if end-start>=200:
            d=teams[t];d["chains"]+=1;d["chains_final_third"]+=int(third);d["chains_box"]+=int(box)
            d["chain_duration"].append((end-start)/1000);d["chain_progress"].append(max(0,maxx-initial))
            spans.append((start,end,t,transition))
        chain=None
    path=directory/"frames.jsonl"
    for line in path.open() if path.exists() else ():
        try:f=json.loads(line)
        except (ValueError,UnicodeError):continue
        if not f.get("movement_revision_b"):continue
        now=f["sim_ms"];dt=(now-last)/1000 if last is not None else 0;last=now
        if not f.get("in_play") or f.get("set_piece") or not 0<dt<=0.1:
            finish();last_owner=None;last_owned=None;coach_prev=[[-1,-1],[-1,-1]];continue
        bx,by,bz=f["ball"]["pos"]
        owners=[p for p in f["players"] if p.get("has_ball")]
        owner=owners[0] if len(owners)==1 else None
        for t in range(2):
            d=teams[t];d["observed_live_seconds"]+=dt
            st=f["research_stats"][t];side=st["side"]
            ps=[p for p in f["players"] if p["team"]==t]
            for j,key in enumerate(("run","press")):
                who=st.get("coach_"+key,-1)
                if who>=0:
                    d["coach_"+key+"_seconds"]+=dt
                    if coach_prev[t][j]!=who:d["coach_"+key+"_episodes"]+=1
                    p=next((p for p in ps if p["id"]==who),None)
                    if p:
                        if key=="run" and -side*p["vel"][0]>=3:d["coach_run_active_forward_seconds"]+=dt
                        if key=="press":
                            dx=bx-p["pos"][0];dy=by-p["pos"][1];dist=math.hypot(dx,dy)
                            if dist>0.01 and (dx*p["vel"][0]+dy*p["vel"][1])/dist>1:d["coach_press_active_closing_seconds"]+=dt
                coach_prev[t][j]=who
            for p in ps:
                key=(t,p["id"])
                pr=profiles.setdefault(key,{"team":t,"id":p["id"],"role":p.get("role"),"skill":p.get("skill",[]),
                    "live_s":0.0,"on_ball_s":0.0,"distance_m":0.0,"forward_offball_s":0.0,"passes":0,"shots":0,"pass_types":Counter()})
                v=math.hypot(*p["vel"][:2]);pr["live_s"]+=dt;pr["distance_m"]+=v*dt
                if owner is None:continue
                if owner["team"]==t and owner["id"]==p["id"]:pr["on_ball_s"]+=dt;continue
                if owner["team"]==t and not p.get("gk") and math.hypot(p["pos"][0]-bx,p["pos"][1]-by)>=12:
                    d["far_offball_seconds"]+=dt
                    if -side*p["vel"][0]>=3 and v>=4:
                        d["far_forward_seconds"]+=dt;pr["forward_offball_s"]+=dt
        if owner is None:
            if chain is not None and now-chain[2]>1800:
                finish();last_owner=None;last_owned=None
            continue
        t=owner["team"];d=teams[t];side=f["research_stats"][t]["side"];x=-side*bx
        d["possessed_seconds"]+=dt
        third=x>55/3;box=x>38.5 and abs(by)<=20.16
        if chain is None or chain[0]!=t:
            finish()
            transition=last_owner is not None and last_owner!=t and last_owned is not None and now-last_owned<=1800
            chain=[t,now,now,x,x,third,box,transition]
        else:
            if third and not prev_third:
                lateral=-side*by
                d["entries_third"]["left" if lateral>12 else "right" if lateral< -12 else "central"]+=1
            if box and not prev_box:d["entries_box"]+=1
            chain[2]=now;chain[4]=max(chain[4],x);chain[5]=chain[5] or third;chain[6]=chain[6] or box
        prev_third=third;prev_box=box;last_owner=t;last_owned=now
    finish()
    ep=directory/"events.tsv"
    for line in ep.read_text().splitlines() if ep.exists() else ():
        try:
            v=line.split("\t")
            if v[0] in ("pass","shot") and len(v)>=12:events.append((int(v[1]),v[0],int(v[2]),int(v[3]),int(v[4]),*map(float,v[5:12])))
        except (ValueError,IndexError):continue
    events.sort();starts=[c[0] for c in spans];counts=[Counter() for _ in spans];unmatched=Counter()
    # Independently classify shot-shaped panic clearances using originating command.
    for d in teams:
        d["panic_clearance_shots"]=0; d["attacking_shots"]=0; d["attacking_box_shots"]=0
    for line in ep.read_text().splitlines() if ep.exists() else ():
        v=line.split("\t")
        if len(v)<13 or v[0]!="shot":continue
        t=int(v[2]);x=float(v[5]);y=float(v[6]);side=float(v[11])
        if t not in (0,1):continue
        if int(v[12]):teams[t]["panic_clearance_shots"]+=1
        else:
            teams[t]["attacking_shots"]+=1
            teams[t]["attacking_box_shots"]+=int(-side*x>38.5 and abs(y)<=20.16)
    for tm,kind,t,pid,fn,x,y,z,vx,vy,vz,side in events:
        if t not in (0,1):continue
        d=teams[t];pr=profiles.get((t,pid));advance=-side*x
        if kind=="pass":
            typ={4:"short",5:"through_long",6:"high"}.get(fn,"other")
            d["pass_types"][typ]+=1
            d["pass_origin"]["attack" if advance>55/3 else "defence" if advance< -55/3 else "middle"]+=1
            d["pass_direction"]["forward" if -side*vx>1 else "backward" if -side*vx< -1 else "lateral"]+=1
            if pr:pr["passes"]+=1;pr["pass_types"][typ]+=1
        else:
            zone="box_central" if advance>38.5 and abs(y)<=9.16 else "box_wide" if advance>38.5 and abs(y)<=20.16 else "outside_box_attack" if advance>55/3 else "long_range"
            d["shot_zones"][zone]+=1;d["shot_distance"].append(math.hypot(55-advance,y))
            if pr:pr["shots"]+=1
        i=bisect_right(starts,tm)-1
        if i>=0 and spans[i][2]==t and tm<=spans[i][1]+300:
            counts[i][kind]+=1
            if kind=="shot" and spans[i][3] and tm-spans[i][0]<=4000:d["turnover_shots_4s"]+=1
        else:unmatched[f"{t}_{kind}"]+=1
    for c,ct in zip(spans,counts):
        d=teams[c[2]];d["chains_shot"]+=int(ct["shot"]>0);d["chain_passes"].append(ct["pass"])
    for d in teams:
        d.pop("open_forward_options_when_owned",None)
        for k in ("chain_duration","chain_progress","chain_passes","shot_distance"):
            v=d[k];d[k]={"n":len(v),"mean":mean(v),"median":round(statistics.median(v),3) if v else None}
        for k,v in list(d.items()):
            if isinstance(v,float):d[k]=round(v,3)
    for pr in profiles.values():
        for k,v in list(pr.items()):
            if isinstance(v,float):pr[k]=round(v,3)
    return {"teams":teams,"players":list(profiles.values()),"unmatched_contact_events":dict(unmatched),
            "definitions":{"chains":"unique possession segments, tolerate <=1.8s loose ball gap, >=0.2s observed; not official possessions",
                           "entries":"observed boundary transitions while same chain owns ball; sampling proxy",
                           "coach":"team AI requested run/press assignments and actual movement, not a career manager",
                           "skills":["technical_shortpass","technical_ballcontrol","technical_dribble","technical_shot","mental_workrate","physical_stamina"],
                           "distance":"actual simulated seconds, not scaled real football distance",
                           "causality":"observational player profile; no skill manipulation or randomized coach intervention in this run"}}

def run_case(index,build,out):
    evolution,pair,seed,revision_b,iq=CASES[index]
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
    env=dict(os.environ,HZ_RESEARCH_DIR=str(directory),HZ_RESEARCH_SEED=str(seed),HZ_MOVEMENT_101="1",HZ_MOVEMENT_REV_B=str(int(revision_b)),HZ_FOOTBALL_IQ=str(int(iq)),SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy",ALSOFT_DRIVERS="null")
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
    r=analyse(directory,pair,evolution,seed,revision_b,iq)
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
