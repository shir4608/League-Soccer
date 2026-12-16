#!/usr/bin/env python3
"""Port Total Football Lab Team Instructions 2.0 into Evolution.
Source: Total_Football_Lab_Patch_v0.3.0_Team_Instructions.zip,
payload/scripts/lab/team_instructions.gd and tactical_engine.gd.
Original preset values retained; C++ gains are initial calibration, not validated equivalence.
Run after prepare_horizon_controls.py.
"""
from pathlib import Path
def edit(path,a,b,expected=1):
    p=Path(path);s=p.read_text()
    assert s.count(a)==expected,(path,a[:120],s.count(a))
    p.write_text(s.replace(a,b))
header=r'''#pragma once
#include <algorithm>
#include <cmath>
namespace HorizonTactics {
enum Key { Width,Directness,Tempo,Build,FinalThird,Loss,Win,Keeper,Line,Engagement,Pressing,Compactness };
inline constexpr int presets[11][12]={
 {2,2,2,1,1,1,1,1,2,2,2,2},
 {4,2,3,1,2,1,1,1,2,2,2,2},
 {2,3,4,1,1,2,2,2,4,4,4,3},
 {1,0,1,0,0,2,0,1,3,3,3,3},
 {1,1,4,0,1,2,2,2,3,3,3,3},
 {3,1,0,0,0,1,0,0,2,2,1,2},
 {2,4,3,2,2,1,2,2,1,1,1,2},
 {3,3,3,1,1,0,2,2,1,1,2,3},
 {2,4,4,2,1,0,2,2,1,1,1,3},
 {1,3,1,1,1,0,2,1,0,1,1,4},
 {0,3,1,2,1,0,2,0,0,0,0,4}};
inline constexpr int limits[12]={4,4,4,2,3,2,2,2,4,4,4,4};
inline constexpr const char* names[11]={"Balanced","Wing Play","Gegenpress","Tiki-Taka","Vertical Tiki-Taka","Control Possession","Route One","Fluid Counter Attack","Direct Counter Attack","Catenaccio","Park the Bus"};
inline float unit(float x){return std::clamp(x,0.f,1.f);}
inline float passBias(int directness,int build,float advance,float distance,float safety,float progress){
 float forward=std::clamp(advance/20.f,-1.f,1.f);
 float length=std::clamp((distance-17.f)/15.f,-1.f,1.f);
 float safe=0.35f+0.65f*unit(safety);
 float bias=0.07f*(directness-2)*(forward+length)*safe;
 if(progress<0.45f) bias+=0.09f*(build-1)*(forward+length)*safe;
 return bias;
}
}
int HorizonTeamPreset(int team);
int HorizonTeamOrder(int team,int key);
'''
Path("src/onthepitch/horizon_tactics.hpp").write_text(header)
m="src/onthepitch/match.cpp"
edit(m,'#include "horizon_rhythm.hpp"','#include "horizon_rhythm.hpp"\n#include "horizon_tactics.hpp"')
edit(m,"  float difficulty=-1.f;","""  float difficulty=-1.f;
  int tacticPreset[2]={-1,-1};
  int tacticOrders[2][12]={{2,2,2,1,1,1,1,1,2,2,2,2},{2,2,2,1,1,1,1,1,2,2,2,2}};""")
edit(m,"        else difficulty=-1.f;","""        else difficulty=-1.f;
        // Optional profile IDs followed by 24 independent instruction values.
        // A legacy sender leaves the previous configuration unchanged.
        int home,away;
        if(in>>home>>away) {
          const int incoming[2]={home,away};
          for(int t=0;t<2;++t) {
            tacticPreset[t]=std::clamp(incoming[t],-1,10);
            int p=std::max(0,tacticPreset[t]);
            for(int k=0;k<12;++k) tacticOrders[t][k]=HorizonTactics::presets[p][k];
          }
          int orders[2][12]; bool complete=true;
          for(int t=0;t<2;++t) for(int k=0;k<12;++k)
            if(!(in>>orders[t][k])) {complete=false;orders[t][k]=0;}
          if(complete) for(int t=0;t<2;++t) for(int k=0;k<12;++k)
            tacticOrders[t][k]=std::clamp(orders[t][k],0,HorizonTactics::limits[k]);
        }""")
edit(m,"bool HorizonTouchSwipe() { return hzTouch.swipe; }","""bool HorizonTouchSwipe() { return hzTouch.swipe; }
int HorizonTeamPreset(int team) {
  return HorizonEvolutionEnabled() && team>=0 && team<2 ? hzTouch.tacticPreset[team] : -1;
}
int HorizonTeamOrder(int team,int key) {
  if(team<0 || team>1 || key<0 || key>=12) return 0;
  return hzTouch.tacticOrders[team][key];
}""")
# Directly expose applied settings; -1 means unmodified Evolution tactical logic.
edit(m,'    << ",\\"controls_v\\":1"',r'''    << ",\"controls_v\":1"
    << ",\"tactics_v\":1"
    << ",\"tactic_presets\":[" << HorizonTeamPreset(0) << ',' << HorizonTeamPreset(1) << ']' ''')
tc="src/onthepitch/teamAIcontroller.cpp"
edit(tc,'#include "horizon_rhythm.hpp"','#include "horizon_rhythm.hpp"\n#include "horizon_tactics.hpp"')
edit(tc,"  horizonTempo=HorizonRhythm::smooth(horizonTempo,HorizonRhythm::target(horizonOpportunity,transition,pressure));",
"""  float desiredTempo=HorizonRhythm::target(horizonOpportunity,transition,pressure);
  const int tid=team->GetID();
  if(HorizonTeamPreset(tid)>=0) {
    desiredTempo+=0.085f*(HorizonTeamOrder(tid,HorizonTactics::Tempo)-2);
    if(transition>0.01f) {
      const int win=HorizonTeamOrder(tid,HorizonTactics::Win);
      desiredTempo+=0.18f*(win-1)*transition;
    }
  }
  horizonTempo=HorizonRhythm::smooth(horizonTempo,std::clamp(desiredTempo,0.22f,1.f));""")
# Zone pressure: preserve primary challenge and manual pressure, alter only optional secondary presser.
edit(tc,'      const float pressureSetting =\n          team->GetTeamData()->GetTactics().userProperties.GetReal("team_pressure", 0.5f);',
"""      float pressureSetting =
          team->GetTeamData()->GetTactics().userProperties.GetReal("team_pressure", 0.5f);
      const int tid=team->GetID();
      if(HorizonTeamPreset(tid)>=0) {
        const int loss=HorizonTeamOrder(tid,HorizonTactics::Loss);
        pressureSetting=HorizonTactics::unit(0.25f*HorizonTeamOrder(tid,HorizonTactics::Pressing)+
          0.12f*(HorizonTeamOrder(tid,HorizonTactics::Engagement)-2)+0.20f*(loss-1));
        if(loss==0) pressureSetting=0.f;
      }""")
edit(tc,'  const float pressureSetting =\n      team->GetTeamData()->GetTactics().userProperties.GetReal("team_pressure", 0.5f);',
"""  float pressureSetting =
      team->GetTeamData()->GetTactics().userProperties.GetReal("team_pressure", 0.5f);
  const int tid=team->GetID();
  if(HorizonTeamPreset(tid)>=0)
    pressureSetting=HorizonTactics::unit(0.25f*HorizonTeamOrder(tid,HorizonTactics::Pressing)+
      0.20f*(HorizonTeamOrder(tid,HorizonTactics::Loss)-1));""")
edit(tc,"          const float rhythmRunThreshold=HorizonEvolutionEnabled()\n              ? neededRating*(1.30f-0.60f*horizonTempo) : neededRating;",
"""          float rhythmRunThreshold=HorizonEvolutionEnabled()
              ? neededRating*(1.30f-0.60f*horizonTempo) : neededRating;
          if(HorizonTeamPreset(team->GetID())>=0)
            rhythmRunThreshold*=1.f-0.13f*(HorizonTeamOrder(team->GetID(),HorizonTactics::Win)-1);""")
# Positional layer: coordinate sign uses existing own-goal convention; keep offside protection.
edit(tc,"  float centerY = clamp(ballY, -pitchHalfH, pitchHalfH);",
"""  if(HorizonTeamPreset(team->GetID())>=0) {
    const int tid=team->GetID();
    const float line=HorizonTeamOrder(tid,HorizonTactics::Line)-2.f;
    const float engagement=HorizonTeamOrder(tid,HorizonTactics::Engagement)-2.f;
    const float build=HorizonTeamOrder(tid,HorizonTactics::Build)-1.f;
    centerX=clamp(centerX-team->GetSide()*((1.f-possessionBias)*(3.f*line+engagement)
      +possessionBias*2.f*build),-pitchHalfW,pitchHalfW);
    adaptedWidth=clamp(adaptedWidth*(1.f+possessionBias*0.13f*(HorizonTeamOrder(tid,HorizonTactics::Width)-2.f)
      -(1.f-possessionBias)*0.10f*(HorizonTeamOrder(tid,HorizonTactics::Compactness)-2.f)),0.18f,1.f);
  }
  float centerY = clamp(ballY, -pitchHalfH, pitchHalfH);""")
el="src/onthepitch/player/controller/elizacontroller.cpp"
edit(el,'#include "../../horizon_rhythm.hpp"','#include "../../horizon_rhythm.hpp"\n#include "../../horizon_tactics.hpp"')
edit(el,"  if(evo) passThreshold += 0.055f*(1.f-tempo)-0.035f*pressure-0.035f*tempo;",
"""  if(evo) passThreshold += 0.055f*(1.f-tempo)-0.035f*pressure-0.035f*tempo;
  const int tid=team->GetID();
  const bool orders=evo && HorizonTeamPreset(tid)>=0;
  const float progress=HorizonTactics::unit(0.5f+0.5f*player->GetPosition().coords[0]*-team->GetSide()/pitchHalfW);
  if(orders) passThreshold-=0.018f*(HorizonTeamOrder(tid,HorizonTactics::Tempo)-2);""")
edit(el,"        float totalRating = mateRating.tacticalDiffRating * tacticalDiffWeight +",
"""        if(orders) {
          mateRating.supportRating+=HorizonTactics::passBias(
            HorizonTeamOrder(tid,HorizonTactics::Directness),
            HorizonTeamOrder(tid,HorizonTactics::Build),
            advance,distance,mateRating.passRating,progress);
          if(progress>0.60f && HorizonTeamOrder(tid,HorizonTactics::FinalThird)==2 &&
            mateRating.passType==e_FunctionType_HighPass && mateRating.passRating>0.4f)
            mateRating.supportRating+=0.14f;
        }
        float totalRating = mateRating.tacticalDiffRating * tacticalDiffWeight +""")
edit(el,"    if (odds + random(0.0f, 0.28f) > 0.55f) {",
"""    float shotThreshold=0.55f;
    if(orders) {
      const int finalThird=HorizonTeamOrder(tid,HorizonTactics::FinalThird);
      if(finalThird==0) shotThreshold+=0.07f;
      if(finalThird==3) shotThreshold-=0.08f;
    }
    if (odds + random(0.0f, 0.28f) > shotThreshold) {""")
edit(el,"                    4000) {  // last touch bias is maximum so he won't hold forever",
"""                    (HorizonTeamPreset(team->GetID())>=0 ?
                     (HorizonTeamOrder(team->GetID(),HorizonTactics::Keeper)==0?5000:
                     HorizonTeamOrder(team->GetID(),HorizonTactics::Keeper)==2?1800:4000):4000)) {  // bounded release delay""")
print("Ported 11 legacy Team Instructions presets and contextual C++ behavior mappings.")


# Evolution 1.0.101: exact Revision B gameplay from successful Run #6.
def prepare_movement():
    # Promote the validated Revision B policy; Original remains unchanged.
    header=r'''#pragma once
#include "horizon_rhythm.hpp"
#include <algorithm>
#include <atomic>
#include <cstdlib>
namespace HorizonMovement {
enum Intent { Hold, Walk, Support, Run, Sprint, Recover, Exempt, Count };
inline std::atomic<unsigned long> counts[2][Count]{};
inline bool enabled() {
  return HorizonEvolutionEnabled();
}
inline bool revisionB() {
  return enabled();
}
inline float record(int team,Intent intent,float velocity) {
  if(team>=0 && team<2) counts[team][intent].fetch_add(1,std::memory_order_relaxed);
  return velocity;
}
inline float unit(float v) { return std::clamp(v,0.f,1.f); }
}
'''
    Path("src/onthepitch/horizon_movement.hpp").write_text(header)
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

prepare_movement()
print('Prepared Evolution 1.0.101 Revision B for Android; Original unchanged.')
