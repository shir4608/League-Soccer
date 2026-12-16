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


# 1.0.102 candidate: anticipation and short touch charge, Evolution only.
# No changes to AI movement, ball physics or animation contact solver.
hc="src/onthepitch/player/controller/humancontroller.cpp"
hh="src/onthepitch/player/controller/humancontroller.hpp"
rh="src/onthepitch/horizon_rhythm.hpp"
m="src/onthepitch/match.cpp"
edit(rh,"bool HorizonEvolutionEnabled();","class Match;\nclass Player;\nbool HorizonIncomingBall(Match* match, Player* p);\nbool HorizonEvolutionEnabled();")
edit(hh,"  bool horizonSwipe=false;","  bool horizonSwipe=false;\n  Vector3 horizonPreparedAim=Vector3(0);")
edit(hc,"HumanController::HumanController(Match* match, IHIDevice* hid)",r'''// Use the engine's ball prediction, not a UI-only possession guess.
bool HorizonIncomingBall(Match* match, Player* p) {
  if(!HorizonEvolutionEnabled() || !match || !p || !p->IsActive() ||
      !match->IsInPlay() || match->IsInSetPiece() || p->HasPossession()) return false;
  const Vector3 pos=p->GetPosition();
  const Vector3 b0=match->GetBall()->Predict(0).Get2D();
  const float gap=(b0-pos).GetLength();
  if(gap>35.f || gap<0.5f ||
      match->GetBall()->GetMovement().Get2D().GetLength()<1.8f) return false;
  if(p->GetTimeNeededToGetToBall_ms()>1600) return false;
  // Require the designated receiver (or a very near imminent interception)
  // and a prediction that genuinely approaches the player's reachable space.
  const bool designated=match->GetDesignatedPossessionPlayer()==p ||
                         p->GetTeam()->GetDesignatedTeamPossessionPlayer()==p;
  if(!designated && gap>5.f) return false;
  float nearest=gap;
  for(int ms=100;ms<=1400;ms+=100) {
    const Vector3 expected=pos+p->GetMovement().Get2D()*std::min(ms*0.001f,0.35f);
    const Vector3 bp=match->GetBall()->Predict(ms);
    if(bp.coords[2]>2.6f) continue;
    nearest=std::min(nearest,(bp.Get2D()-expected).GetLength());
  }
  return nearest<3.0f && gap-nearest>0.45f;
}
static int HorizonChargeLimit(e_ButtonFunction action) {
  if(action==e_ButtonFunction_Shot) return 450;
  if(action==e_ButtonFunction_HighPass) return 400;
  return 300;
}
static float HorizonFastGauge(int ms,e_ButtonFunction action) {
  return std::clamp((ms-20.f)/float(HorizonChargeLimit(action)-20),0.f,1.f);
}
HumanController::HumanController(Match* match, IHIDevice* hid)''')
edit(hc,"  // cancel action buffer\n  if (actionMode == 2",'''  const bool hzAnticipation=HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch" &&
      HorizonIncomingBall(match,CastPlayer());
  // cancel action buffer
  if (actionMode == 2''')
edit(hc,"       CastPlayer()->GetTimeNeededToGetToBall_ms() >\n           CastPlayer()->GetTimeNeededToGetToBall_previous_ms() + 700 ||",
'''       (!hzAnticipation && CastPlayer()->GetTimeNeededToGetToBall_ms() >
           CastPlayer()->GetTimeNeededToGetToBall_previous_ms() + 700) ||''')
edit(hc,"      if((!evoShot && !touchCharge) || dispatchedGauge_ms<0) dispatchedGauge_ms = gauge_ms;",
'''      if(touchCharge) {
        if(dispatchedGauge_ms<0) {
          dispatchedGauge_ms=gauge_ms;
          horizonPreparedAim=inputDirection;
        }
        gaugeFactor=HorizonFastGauge(dispatchedGauge_ms,actionButton);
      } else if((!evoShot && !touchCharge) || dispatchedGauge_ms<0) dispatchedGauge_ms = gauge_ms;''')
# Lock the prepared aim only for passing/shooting commands; movement remains live.
p=Path(hc);s=p.read_text()
start=s.index("      } else if (actionButton == e_ButtonFunction_ShortPass) {")
end=s.index("  } else if (actionMode == 1) {",start)
chunk=s[start:end]
assert chunk.count("command.touchInfo.inputDirection = inputDirection;")==4
chunk=chunk.replace("command.touchInfo.inputDirection = inputDirection;","command.touchInfo.inputDirection = touchCharge?horizonPreparedAim:inputDirection;")
p.write_text(s[:start]+chunk+s[end:])
edit(hc,"  const bool passCallPressed =\n      ShouldCallForPass(",
'''  const bool hzIncoming=HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch" &&
      HorizonIncomingBall(match,CastPlayer());
  const bool passCallPressed = !hzIncoming &&
      ShouldCallForPass(''')
edit(hc,"    if (takingSetPiece || match->GetDesignatedPossessionPlayer() == player) {",
'''    if (takingSetPiece || hzIncoming || match->GetDesignatedPossessionPlayer() == player) {''')
edit(hc,"      gauge_ms = clamp(gauge_ms, 10, 1000);",
'''      gauge_ms = clamp(gauge_ms, 10,
          HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch" ?
              HorizonChargeLimit(actionButton) : 1000);''')
# Display exactly the same curve the command uses, including committed power.
p=Path(hc);s=p.read_text()
start=s.index("  if(HorizonEvolutionEnabled() && hid->GetIdentifier()==\"horizon-touch\" &&\n     actionButton==e_ButtonFunction_Shot) return HorizonRhythm::shotPower")
end=s.index("\n}\n\nVector3 HumanController::GetDirection()",start)
old=s[start:end]
assert "horizonSwipe" in old and "return factor;" in old
new=r'''  if(HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch") {
    const float q=HorizonFastGauge(shownGauge_ms,actionButton);
    if(actionButton==e_ButtonFunction_Shot) return HorizonRhythm::shotPower(q);
    if(actionButton==e_ButtonFunction_ShortPass) return clamp(pow(q,horizonSwipe?0.65f:0.7f),0.01f,1.f);
    if(actionButton==e_ButtonFunction_LongPass) return clamp(pow(q,0.65f),0.01f,1.f);
    if(actionButton==e_ButtonFunction_HighPass) return clamp(pow(q,0.55f),0.01f,1.f);
  }
  float factor = (shownGauge_ms - baseTime_ms) * (1.0f / float(1000 - baseTime_ms));
  return clamp(factor,0.f,1.f);'''
p.write_text(s[:start]+new+s[end:])
# Snapshot aim: avoid changing GetDirection(), which also drives movement.
edit(hh,"  bool GetHorizonSwipe() const { return horizonSwipe; }",
'''  bool GetHorizonSwipe() const { return horizonSwipe; }
  Vector3 GetHorizonPreparedAim() const { return horizonPreparedAim; }
  bool HasHorizonPreparedAction() const { return actionMode==2 && dispatchedGauge_ms>=0; }''')
edit(m,"  bool hzSwipe=false;\n  Vector3 hzAim(0);","  bool hzSwipe=false,hzIncoming=false,hzPrepared=false;\n  Vector3 hzAim(0);")
edit(m,"      auto* hc=gamer->GetHumanController();","      auto* hc=gamer->GetHumanController();\n      hzIncoming=HorizonIncomingBall(this,gamer->GetSelectedPlayer());")
edit(m,"        hzAim=hc->GetDirection();","        hzPrepared=hc->HasHorizonPreparedAction();\n        hzAim=hzPrepared?hc->GetHorizonPreparedAim():hc->GetDirection();")
edit(m,r'    << ",\"action_swipe\":" << (hzSwipe?"true":"false")',r'''    << ",\"action_swipe\":" << (hzSwipe?"true":"false")
    << ",\"anticipation_v\":1"
    << ",\"touch_incoming\":" << (hzIncoming?"true":"false")
    << ",\"action_prepared\":" << (hzPrepared?"true":"false")''')
print("Prepared Anticipation & First Touch candidate; faster touch gauge and incoming action context.")


# 1.0.102 B: distinct quick action / charged action, intentional first touch.
# Preserve physical contact validation and all non-touch / Original paths.
edit(hc,"  return std::clamp((ms-20.f)/float(HorizonChargeLimit(action)-20),0.f,1.f);",
r'''  const float tap=action==e_ButtonFunction_Shot?0.42f:
                  action==e_ButtonFunction_HighPass?0.22f:0.18f;
  const float q=std::clamp((ms-100.f)/float(HorizonChargeLimit(action)-100),0.f,1.f);
  return tap+(1.f-tap)*q;''')
edit(hh,"  bool HasHorizonPreparedAction() const { return actionMode==2 && dispatchedGauge_ms>=0; }",
r'''  bool HasHorizonPreparedAction() const { return actionMode==2 && dispatchedGauge_ms>=0; }
  bool HasHorizonHold() const {
    return actionMode==2 && (dispatchedGauge_ms>=0?dispatchedGauge_ms:gauge_ms)>=100;
  }''')
# Freeze direction and duration at input release, not the next animation query.
edit(hc,"      // button released, stay in this actionMode until actionBufferTime_ms becomes too big\n      actionBufferTime_ms += 10;",
r'''      // Freeze input on release, while the action awaits a legal contact.
      if(HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch" && dispatchedGauge_ms<0) {
        dispatchedGauge_ms=gauge_ms;
        horizonPreparedAim=currentDirection;
        if(HorizonTouchSwipe()) horizonSwipe=true;
      }
      actionBufferTime_ms += 10;''')
edit(hc,"      gauge_ms += 10;\n      gauge_ms = clamp(gauge_ms, 10,",
r'''      if(HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch" && HorizonTouchSwipe())
        horizonSwipe=true;
      gauge_ms += 10;
      gauge_ms = clamp(gauge_ms, 10,''')
edit(hc,"  if (actionMode != 2) {\n    dispatchedGauge_ms = -1;\n    horizonSwipe=false;\n  }",
r'''  if (actionMode != 2) {
    dispatchedGauge_ms = -1;
    horizonSwipe=false;
    horizonPreparedAim=Vector3(0);
  }''')
edit(hc,"  actionMode = 0;\n  gauge_ms = 0;\n  dispatchedGauge_ms = -1;",
r'''  actionMode = 0;
  gauge_ms = 0;
  dispatchedGauge_ms = -1;
  horizonSwipe=false;
  horizonPreparedAim=Vector3(0);''')
edit("src/gamedefines.hpp","  bool hzContinuous=false;","  bool hzContinuous=false;\n  bool hzAimLocked=false;")
p=Path(hc);s=p.read_text()
start=s.index("      } else if (actionButton == e_ButtonFunction_ShortPass) {")
end=s.index("  } else if (actionMode == 1) {",start)
chunk=s[start:end]
anchor="        command.touchInfo.inputDirection = touchCharge?horizonPreparedAim:inputDirection;"
assert chunk.count(anchor)==4
chunk=chunk.replace(anchor,anchor+"\n        command.hzAimLocked=touchCharge;")
anchor="        AI_GetPass(CastPlayer(), command.desiredFunctionType, command.touchInfo.inputDirection,"
assert chunk.count(anchor)==3
chunk=chunk.replace(anchor,"        if(touchCharge && dispatchedGauge_ms<100) command.touchInfo.autoPowerBias=1.f;\n"+anchor)
p.write_text(s[:start]+chunk+s[end:])
# Don't overwrite the committed aim using the joystick at ball contact.
u="src/onthepitch/player/humanoid/humanoid.cpp"
edit(u,"        if (CastPlayer()->GetExternalController())\n          inputDirection = CastPlayer()->GetExternalController()->GetDirection();",
r'''        if (CastPlayer()->GetExternalController() && !currentAnim->originatingCommand.hzAimLocked)
          inputDirection = CastPlayer()->GetExternalController()->GetDirection();''',expected=2)
# Intentional reception first; preserve native dribble and deflection fallbacks.
edit(hc,"    _BallControlCommand(commandQueue, idleTurnToOpponentGoal, knockOn, true,\n                        keepCurrentBodyDirection);\n\n    // trap?\n    _TrapCommand(commandQueue, idleTurnToOpponentGoal, knockOn);",
r'''    if(hzAnticipation) _TrapCommand(commandQueue, idleTurnToOpponentGoal, knockOn);
    _BallControlCommand(commandQueue, idleTurnToOpponentGoal, knockOn, true,
                        keepCurrentBodyDirection);
    if(!hzAnticipation) _TrapCommand(commandQueue, idleTurnToOpponentGoal, knockOn);''')
# Blend towards a useful first touch only at a valid animated contact.
hu="src/onthepitch/player/humanoid/humanoid_utils.cpp"
edit(hu,"  return ballControl * (1.0f - ballMovementFactor) + ball->GetMovement() * ballMovementFactor;",
r'''  Vector3 result=ballControl * (1.0f - ballMovementFactor) + ball->GetMovement() * ballMovementFactor;
  if(HorizonEvolutionEnabled() && player->GetExternalController() &&
      player->GetTeam()->HasHorizonCareerControl() && !player->HasPossession() &&
      currentAnim->touchFrame>=0 &&
      (currentAnim->functionType==e_FunctionType_Trap ||
       currentAnim->functionType==e_FunctionType_BallControl) &&
      !(currentAnim->originatingCommand.modifier & e_PlayerCommandModifier_KnockOn)) {
    const auto& c=currentAnim->originatingCommand;
    const float v=std::clamp(c.desiredVelocityFloat,0.f,sprintVelocity);
    const bool moving=v>=idleDribbleSwitch;
    const Vector3 dir=(moving?c.desiredDirection:player->GetBodyDirectionVec()).Get2D()
                      .GetNormalized(player->GetBodyDirectionVec().Get2D());
    const float skill=std::clamp(player->GetStat("technical_ballcontrol"),0.f,1.f);
    const float incoming=(ball->GetMovement().Get2D()-player->GetMovement().Get2D()).GetLength();
    const float hard=std::clamp((incoming-9.f)/15.f,0.f,1.f);
    const float high=std::clamp((ball->Predict(0).coords[2]-0.35f)/1.1f,0.f,1.f);
    const float pressure=1.f-std::clamp((player->GetClosestOpponentDistance()-0.6f)/1.6f,0.f,1.f);
    const float weight=(0.40f+0.35f*skill)*(1.f-0.65f*hard)*(1.f-0.75f*high)*(1.f-0.5f*pressure);
    const float lead=moving?0.85f+0.20f*v:0.65f;
    const Vector3 target=player->GetPosition().Get2D()+dir*lead;
    const Vector3 delta=target-ball->Predict(0).Get2D();
    const float pace=moving?std::clamp(1.1f+0.50f*v,1.4f,5.0f):1.15f;
    Vector3 guided=delta.GetNormalized(dir)*std::min(pace,delta.GetLength()*3.f);
    guided.coords[2]=result.coords[2];
    result=result*(1.f-weight)+guided*weight;
  }
  return result;''')
edit(m,"  bool hzSwipe=false,hzIncoming=false,hzPrepared=false;",
"  bool hzSwipe=false,hzIncoming=false,hzPrepared=false,hzHold=false;")
edit(m,"        hzPrepared=hc->HasHorizonPreparedAction();",
"        hzPrepared=hc->HasHorizonPreparedAction();\n        hzHold=hc->HasHorizonHold();")
edit(m,r'    << ",\"action_prepared\":" << (hzPrepared?"true":"false")',
r'''    << ",\"action_prepared\":" << (hzPrepared?"true":"false")
    << ",\"tap_hold_v\":1"
    << ",\"action_hold\":" << (hzHold?"true":"false")''')
print("Tap/Hold and intentional reception candidate prepared.")

# Living Match: independent optional official records. Preserve 22-player schema
# and pose packet ABI; these three actors never enter the controllable roster.
edit(m,'  o << "]}";',r'''  o << "],\"officials\":[";
  std::vector<PlayerBase*> matchOfficials;
  GetOfficialPlayers(matchOfficials);
  for (size_t i=0;i<matchOfficials.size();++i) {
    auto* p=matchOfficials[i];
    if(i) o << ',';
    o << "{\"id\":" << i << ",\"pos\":";
    vec(p->GetPosition());
    o << ",\"vel\":"; vec(p->GetMovement());
    o << ",\"facing\":"; vec(p->GetBodyDirectionVec());
    o << ",\"action\":" << static_cast<int>(p->GetCurrentFunctionType())
      << ",\"anim_frame\":" << p->GetFrameNum() << '}';
  }
  auto* md=GetMatchData();
  o << "],\"living_match_v\":1,\"foul_type\":" << GetReferee()->GetCurrentFoulType()
    << ",\"pass_count\":" << md->GetPassAttempts(0)+md->GetPassAttempts(1)
    << ",\"shot_count\":" << md->GetShots(0)+md->GetShots(1)
    << '}';''')
print("Living Match: official positions and authoritative contact counters prepared.")

# Footballer Control 2.0 / phase 1: human career short ground passes only.
# Keep native contact, incoming momentum, animations and all AI commands.
edit("src/gamedefines.hpp","  bool hzAimLocked=false;","  bool hzAimLocked=false;\n  float hzGroundPassCharge=-1.f;")
edit(hc,"static int HorizonChargeLimit(e_ButtonFunction action) {",r'''static float HorizonGroundPassCharge(int ms) {
  return std::clamp((ms-100.f)/400.f,0.f,1.f);
}
static float HorizonGroundPassInput(float charge) {
  return (5.f+40.f*std::pow(charge,1.2f))/60.f;
}
static int HorizonChargeLimit(e_ButtonFunction action) {''')
# Allow 500ms for the normal ground pass; keep the old swipe curve.
edit(hc,"  return 300;\n}\nstatic float HorizonFastGauge","  return 500;\n}\nstatic float HorizonFastGauge")
p=Path(hc);s=p.read_text()
start=s.index("      } else if (actionButton == e_ButtonFunction_ShortPass) {")
end=s.index("      } else if (actionButton == e_ButtonFunction_LongPass) {",start)
chunk=s[start:end]
a="        if(touchCharge && dispatchedGauge_ms<100) command.touchInfo.autoPowerBias=1.f;"
assert chunk.count(a)==1
chunk=chunk.replace(a,r'''        if(touchCharge && !through && team->HasHorizonCareerControl()) {
          const float q=HorizonGroundPassCharge(dispatchedGauge_ms);
          command.hzGroundPassCharge=q;
          command.touchInfo.inputPower=HorizonGroundPassInput(q);
          // Preserve useful direction help, not automatic power on a soft pass.
          command.touchInfo.autoPowerBias=0.38f-0.20f*q;
          if(command.touchInfo.inputDirection.GetLength()<0.001f)
            command.touchInfo.inputDirection=player->GetDirectionVec();
        } else if(through) {
          const float q=0.18f+0.82f*std::clamp((dispatchedGauge_ms-100.f)/200.f,0.f,1.f);
          command.touchInfo.inputPower=clamp(pow(q,0.65f),0.01f,1.f);
          if(dispatchedGauge_ms<100) command.touchInfo.autoPowerBias=1.f;
        } else if(touchCharge && dispatchedGauge_ms<100) command.touchInfo.autoPowerBias=1.f;''')
p.write_text(s[:start]+chunk+s[end:])
edit(hc,"    if(actionButton==e_ButtonFunction_ShortPass) return clamp(pow(q,horizonSwipe?0.65f:0.7f),0.01f,1.f);",r'''    if(actionButton==e_ButtonFunction_ShortPass) {
      if(horizonSwipe) {
        const float oldQ=0.18f+0.82f*std::clamp((shownGauge_ms-100.f)/200.f,0.f,1.f);
        return clamp(pow(oldQ,0.65f),0.01f,1.f);
      }
      if(player && team && team->HasHorizonCareerControl())
        return 0.08f+0.92f*HorizonGroundPassCharge(shownGauge_ms);
      return clamp(pow(q,0.7f),0.01f,1.f);
    }''')
# At physical contact only. No changes to ball friction, CPU passing,
# set-piece kickoff forced target, lob, through ball or shots.
edit(u,"        Vector3 touchVec = ballDirection * 36 * (ballPower + 0.3f);",r'''        const float hzPassCharge=currentAnim->originatingCommand.hzGroundPassCharge;
        const bool hzGround=hzPassCharge>=0.f && currentAnim->functionType==e_FunctionType_ShortPass &&
            CastPlayer()->GetExternalController() && team->HasHorizonCareerControl();
        Vector3 touchVec = hzGround?ballDirection*(4.5f+30.f*ballPower):
                                    ballDirection*36*(ballPower+0.3f);''')
edit(u,"        touchVec = touchVec * (1.0f - bumpyRideBias) + currentBallVec * bumpyRideBias;\n        if (player->GetDebug() && bumpyRideBias > 0.01f)\n          printf(\"bumpyridebias (pass): %f\\n\", bumpyRideBias);",r'''        if(hzGround) {
          const float maxSpeed=10.5f+21.5f*hzPassCharge;
          const float requested=touchVec.GetLength();
          if(requested>maxSpeed) touchVec*=maxSpeed/requested;
          printf("[horizon ground pass] charge=%.3f input=%.3f power=%.3f pre=%.3f capped=%.3f limit=%.3f\n",
                 hzPassCharge,currentAnim->originatingCommand.touchInfo.inputPower,ballPower,
                 requested,touchVec.GetLength(),maxSpeed);
        }
        touchVec = touchVec * (1.0f - bumpyRideBias) + currentBallVec * bumpyRideBias;
        if (player->GetDebug() && bumpyRideBias > 0.01f)
          printf("bumpyridebias (pass): %f\n", bumpyRideBias);''')
edit(m,r'    << ",\"tap_hold_v\":1"',r'''    << ",\"tap_hold_v\":1"
    << ",\"ground_pass_v\":1"''')
print("Footballer Control phase 1: bounded career ground-pass charge, separated assistance, contact telemetry.")


# Human Responsiveness phase A: career-touch only, valid native contact.
# No new reach tolerance, AI policy, or ball power changes.
edit("src/gamedefines.hpp","  float hzGroundPassCharge=-1.f;","  float hzGroundPassCharge=-1.f;\n  bool hzHumanResponse=false;\n  unsigned long hzPressMs=0,hzReleaseMs=0,hzQueueMs=0;")
edit(hh,"  Vector3 horizonPreparedAim=Vector3(0);",r'''  Vector3 horizonPreparedAim=Vector3(0);
  unsigned long hzPressMs=0,hzReleaseMs=0,hzQueueMs=0;
  bool hzResponseReleased=false,hzResponseQueued=false;''')
# Start at the actual controller-observed press (not the UI event).
edit(hc,"      gauge_ms += 10;\n      gauge_ms = clamp(gauge_ms, 10,",r'''      if(gauge_ms==0 && HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch" &&
          team->HasHorizonCareerControl() && !match->IsInSetPiece()) {
        hzPressMs=match->GetActualTime_ms();
        hzReleaseMs=hzQueueMs=0;
        hzResponseReleased=hzResponseQueued=false;
        printf("[hz response] press t=%lu action=%d\n",hzPressMs,static_cast<int>(actionButton));
      }
      gauge_ms += 10;
      gauge_ms = clamp(gauge_ms, 10,''')
edit(hc,"      // Freeze input on release, while the action awaits a legal contact.",r'''      if(!hzResponseReleased && HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch" &&
          team->HasHorizonCareerControl() && !match->IsInSetPiece()) {
        hzResponseReleased=true;
        hzReleaseMs=match->GetActualTime_ms();
        printf("[hz response] release press=%lu t=%lu hold=%d\n",hzPressMs,hzReleaseMs,gauge_ms);
      }
      // Freeze input on release, while the action awaits a legal contact.''')
edit(hc,"       (!hzAnticipation && CastPlayer()->GetTimeNeededToGetToBall_ms() >",r'''       (!hzAnticipation &&
        !(HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch" &&
          team->HasHorizonCareerControl() && CastPlayer()->HasPossession()) &&
        CastPlayer()->GetTimeNeededToGetToBall_ms() >''')
# Mark the committed command once per press. Original controller continues
# to own expiry, cancellation, retry and charge semantics.
edit(hc,"        command.hzAimLocked=touchCharge;",r'''        command.hzAimLocked=touchCharge;
        if(touchCharge && team->HasHorizonCareerControl() && !match->IsInSetPiece() &&
            hzResponseReleased) {
          if(!hzResponseQueued) {
            hzQueueMs=match->GetActualTime_ms();
            hzResponseQueued=true;
            printf("[hz response] queue press=%lu release=%lu t=%lu\n",hzPressMs,hzReleaseMs,hzQueueMs);
          }
          command.hzHumanResponse=true;
          command.hzPressMs=hzPressMs;
          command.hzReleaseMs=hzReleaseMs;
          command.hzQueueMs=hzQueueMs;
        }''',expected=4)
edit(hc,"    horizonPreparedAim=Vector3(0);\n  }",r'''    horizonPreparedAim=Vector3(0);
    hzResponseReleased=hzResponseQueued=false;
    hzPressMs=hzReleaseMs=hzQueueMs=0;
  }''')
edit(hc,"  horizonPreparedAim=Vector3(0);\n  actionButton",r'''  horizonPreparedAim=Vector3(0);
  hzResponseReleased=hzResponseQueued=false;
  hzPressMs=hzReleaseMs=hzQueueMs=0;
  actionButton''')
# Prefer an earlier nominal contact only within the top three already
# filtered clips, and only with close body/motion compatibility.
# The normal GetBestCheatableAnimID still validates every touch.
edit(u,"  int selectedAnimID = -1;",r'''  if(command.hzHumanResponse && dataSet.size()>1 &&
      (command.desiredFunctionType==e_FunctionType_ShortPass ||
       command.desiredFunctionType==e_FunctionType_LongPass ||
       command.desiredFunctionType==e_FunctionType_HighPass ||
       command.desiredFunctionType==e_FunctionType_Shot)) {
    auto first=dataSet.begin();
    auto best=first;
    Animation* original=anims->GetAnim(*first);
    int bestFrame=atoi(original->GetVariable("touchframe").c_str());
    const int oldFrame=bestFrame;
    int inspected=0;
    for(auto it=dataSet.begin();it!=dataSet.end() && inspected<3;++it,++inspected) {
      Animation* candidate=anims->GetAnim(*it);
      int frame=atoi(candidate->GetVariable("touchframe").c_str());
      if(frame>0 && bestFrame>0 && frame+4<=bestFrame &&
          fabs(candidate->GetIncomingBodyAngle()-original->GetIncomingBodyAngle())<0.20f &&
          fabs(candidate->GetOutgoingBodyAngle()-original->GetOutgoingBodyAngle())<0.20f &&
          fabs(candidate->GetOutgoingAngle()-original->GetOutgoingAngle())<0.20f &&
          fabs(candidate->GetOutgoingVelocity()-original->GetOutgoingVelocity())<0.5f) {
        best=it;bestFrame=frame;
      }
    }
    if(best!=first) {
      std::iter_swap(first,best);
      printf("[hz response] prefer nominal contact old=%d new=%d press=%lu\n",
             oldFrame*10,bestFrame*10,command.hzPressMs);
    }
  }
  int selectedAnimID = -1;''')
# Only report selected after the native requeue checks have succeeded.
edit(u,"    currentAnim->touchFrame = touchFrame_tmp;",r'''    currentAnim->touchFrame = touchFrame_tmp;
    if(command.hzHumanResponse) {
      printf("[hz response] selected press=%lu release=%lu queue=%lu t=%lu anim=%d planned_ms=%d target=%d\n",
             command.hzPressMs,command.hzReleaseMs,command.hzQueueMs,
             static_cast<unsigned long>(match->GetActualTime_ms()),selectedAnimID,touchFrame_tmp*10,
             command.touchInfo.targetPlayer?command.touchInfo.targetPlayer->GetID():-1);
    }''')
# Keep the chosen receiver and power when contact-time refinement would
# retarget to somebody else. Do not force auto power or bypass feasibility.
edit(u,"        float maxDeviationAngle = 0.15f * pi;",r'''        if(currentAnim->originatingCommand.hzHumanResponse && targetPlayer &&
            targetPlayer->IsActive() && tmpTargetPlayer!=targetPlayer) {
          printf("[hz response] prevented retarget press=%lu old=%d proposed=%d\n",
                 currentAnim->originatingCommand.hzPressMs,targetPlayer->GetID(),
                 tmpTargetPlayer?tmpTargetPlayer->GetID():-1);
          tmpBallDirection=ballDirection;
          tmpBallPower=ballPower;
          tmpTargetPlayer=targetPlayer;
        }
        float maxDeviationAngle = 0.15f * pi;''')
edit(u,"    if (fullBallDistance < touchableDistance &&\n        fabs(desiredBallHeight - match->GetBall()->Predict(0).coords[2]) < 1.0f) {",r'''    if(currentAnim->originatingCommand.hzHumanResponse) {
      const auto& c=currentAnim->originatingCommand;
      const bool legal=fullBallDistance<touchableDistance &&
        fabs(desiredBallHeight-match->GetBall()->Predict(0).coords[2])<1.0f;
      printf("[hz response] touch_window press=%lu release=%lu queue=%lu t=%lu legal=%d gap=%.3f\n",
             c.hzPressMs,c.hzReleaseMs,c.hzQueueMs,static_cast<unsigned long>(match->GetActualTime_ms()),
             int(legal),fullBallDistance);
    }
    if (fullBallDistance < touchableDistance &&
        fabs(desiredBallHeight - match->GetBall()->Predict(0).coords[2]) < 1.0f) {''')
edit(u,"        match->GetMatchData()->AddPassAttempt(team->GetID());",r'''        if(currentAnim->originatingCommand.hzHumanResponse)
          printf("[hz response] pass_contact press=%lu t=%lu receiver=%d speed=%.3f\n",
                 currentAnim->originatingCommand.hzPressMs,static_cast<unsigned long>(match->GetActualTime_ms()),
                 targetPlayer?targetPlayer->GetID():-1,touchVec.GetLength());
        match->GetMatchData()->AddPassAttempt(team->GetID());''')
edit(m,r'    << ",\"ground_pass_v\":1"',r'''    << ",\"ground_pass_v\":1"
    << ",\"human_response_v\":1"''')
print("Human Responsiveness A: controller press/release/queue/selection/contact trace; bounded early clip preference; retain selected receiver.")


# TEAM lab: independent numbered switch requests (not legacy L1).
# Sort active outfield players by actual horizontal ball distance on first tap.
# Keep that order during a short burst of taps; preserve natural pass switching.
edit(m,"  int tacticPreset[2]={-1,-1};",r'''  long long teamSwitchRequest=0;
  int tacticPreset[2]={-1,-1};''')
edit(m,"          if(complete) for(int t=0;t<2;++t) for(int k=0;k<12;++k)\n            tacticOrders[t][k]=std::clamp(orders[t][k],0,HorizonTactics::limits[k]);",r'''          if(complete) {
            for(int t=0;t<2;++t) for(int k=0;k<12;++k)
              tacticOrders[t][k]=std::clamp(orders[t][k],0,HorizonTactics::limits[k]);
            long long request=0;
            if(in>>request && request>=0) teamSwitchRequest=request;
          }''')
edit(m,"bool hzTeamBall=false;",r'''bool hzTeamBall=false;
long long hzSwitchSeen=0;
unsigned long hzSwitchUntil=0;
std::vector<int> hzSwitchOrder;
size_t hzSwitchIndex=0;''')
edit(m,"  hzTouch.Process();\n  auto* team=match->GetTeam(0);",r'''  hzTouch.Process();
  if(hzTouch.mode!=2 || !match->IsInPlay() || match->IsInSetPiece()) {
    hzSwitchUntil=0;hzSwitchOrder.clear();hzSwitchIndex=0;
    hzSwitchSeen=hzTouch.teamSwitchRequest;
  }
  auto* team=match->GetTeam(0);''')
edit(m,"    if(auto* selected=g->GetSelectedPlayer()) {",r'''    if(hzAppliedMode==2 && hzTouch.teamSwitchRequest!=hzSwitchSeen) {
      hzSwitchSeen=hzTouch.teamSwitchRequest;
      auto* current=g->GetSelectedPlayer();
      if(match->IsInPlay() && !match->IsInSetPiece() && current && !current->HasPossession()) {
        const unsigned long now=match->GetActualTime_ms();
        if(hzSwitchOrder.empty() || now>=hzSwitchUntil) {
          std::vector<Player*> active;team->GetActivePlayers(active);
          const Vector3 ball=match->GetBall()->Predict(0).Get2D();
          std::sort(active.begin(),active.end(),[&](Player* a,Player* b) {
            const float da=(a->GetPosition().Get2D()-ball).GetLength();
            const float db=(b->GetPosition().Get2D()-ball).GetLength();
            return da==db?a->GetID()<b->GetID():da<db;
          });
          hzSwitchOrder.clear();
          for(auto* p:active) if(p->GetFormationEntry().role!=e_PlayerRole_GK)
            hzSwitchOrder.push_back(p->GetID());
          hzSwitchIndex=0;
        }
        for(size_t i=0;i<hzSwitchOrder.size();++i) {
          int id=hzSwitchOrder[hzSwitchIndex];
          hzSwitchIndex=(hzSwitchIndex+1)%hzSwitchOrder.size();
          auto* target=team->GetPlayer(id);
          if(target && target->IsActive() && id!=current->GetID()) {
            hzSwitchUntil=now+1500;
            g->SetSelectedPlayerID(id);
            printf("[horizon team switch] request=%lld player=%d rank=%zu/%zu\n",
                   hzSwitchSeen,id,(hzSwitchIndex+hzSwitchOrder.size()-1)%hzSwitchOrder.size()+1,hzSwitchOrder.size());
            break;
          }
        }
      }
    }
    if(auto* selected=g->GetSelectedPlayer()) {''')
edit(m,"bool HorizonTouchSwipe() { return hzTouch.swipe; }",r'''bool HorizonTouchSwipe() { return hzTouch.swipe; }
bool HorizonTeamManualSwitchActive(Match* match) {
  return hzAppliedMode==2 && match->IsInPlay() && !match->IsInSetPiece() &&
         match->GetActualTime_ms()<hzSwitchUntil;
}''')
# Prevent automatic selection from immediately undoing manual defensive switch.
# A pass to a teammate who actually gains unique possession still auto-selects.
edit("src/onthepitch/team.cpp","void Team::SelectPlayer(Player* player) {",r'''bool HorizonTeamManualSwitchActive(Match* match);
void Team::SelectPlayer(Player* player) {''')
edit("src/onthepitch/team.cpp","  if (AllowsAutomaticPlayerSelection(ReadConfiguredPlayerSwitchMode(*GetConfiguration())) &&",r'''  if (!(GetID()==0 && HorizonTeamManualSwitchActive(match) && !player->HasUniquePossession()) &&
      AllowsAutomaticPlayerSelection(ReadConfiguredPlayerSwitchMode(*GetConfiguration())) &&''')
edit(m,r'    << ",\"human_response_v\":1"',r'''    << ",\"human_response_v\":1"
    << ",\"team_switch_v\":1"
    << ",\"team_switch_ack\":" << hzSwitchSeen''')
print("TEAM distance-cycle switch: independent request counter, native selection, 1500ms defensive cycle.")


# Defensive Intelligence Lab A. Opt-in away-side experiment for touch matches.
# Old clients, CPU studies and Original engine retain their existing behaviour.
edit(m,"  long long teamSwitchRequest=0;",r'''  long long teamSwitchRequest=0;
  int defenseLab=0;
  int defenseValues[4]={65,65,0,180};''')
edit(m,"            if(in>>request && request>=0) teamSwitchRequest=request;",r'''            if(in>>request && request>=0) {
              teamSwitchRequest=request;
              int enabled, intensity, radius, secondary, containment;
              if(in>>enabled>>intensity>>radius>>secondary>>containment) {
                defenseLab=enabled==1;
                defenseValues[0]=std::clamp(intensity,35,100);
                defenseValues[1]=std::clamp(radius,35,100);
                defenseValues[2]=std::clamp(secondary,0,100);
                defenseValues[3]=std::clamp(containment,100,300);
              }
            }''')
edit(m,"bool HorizonTeamManualSwitchActive(Match* match) {",r'''bool HorizonDefenseLab(int team) {
  return team==1 && hzTouch.mode>0 && hzTouch.evolution && hzTouch.defenseLab &&
         std::getenv("FOOTBALL_EMBEDDED");
}
float HorizonDefenseValue(int k) { return k>=0 && k<4 ? hzTouch.defenseValues[k]*0.01f : 1.f; }
bool HorizonTeamManualSwitchActive(Match* match) {''')
edit("src/onthepitch/horizon_tactics.hpp","namespace HorizonTactics {",r'''bool HorizonDefenseLab(int team);
float HorizonDefenseValue(int k);
namespace HorizonTactics {''')
# Scale only the extra zone-pressure policy, not manual pressure commands.
edit(tc,"      if (AITactics::ShouldStartZonePressure(pressureSetting, territory, primaryDistance))",r'''      if(HorizonDefenseLab(tid)) pressureSetting*=HorizonDefenseValue(2);
      if ((!HorizonDefenseLab(tid) || HorizonDefenseValue(2)>0.f) &&
          AITactics::ShouldStartZonePressure(pressureSetting, territory, primaryDistance))''')
edit(tc,"      if (teamHasPossession || match->GetActualTime_ms() > zonePressureEndTime_ms) {",r'''      if (teamHasPossession || match->GetActualTime_ms() > zonePressureEndTime_ms ||
          (HorizonDefenseLab(team->GetID()) && HorizonDefenseValue(2)<=0.f)) {''')
edit(tc,"  zonePressureActive = true;\n  zonePressureEndTime_ms =",r'''  if(HorizonDefenseLab(tid)) pressureSetting*=HorizonDefenseValue(2);
  zonePressureActive = true;
  zonePressureEndTime_ms =''')
# Stable opposition possession only. The primary defender retains access to
# the original tackle/interfere commands, and emergencies/loose balls unchanged.
edit(el,"      huntDistanceThreshold *= 0.3f + GetMatch()->GetMatchDifficulty() * 0.7f;",r'''      huntDistanceThreshold *= 0.3f + GetMatch()->GetMatchDifficulty() * 0.7f;
      if(HorizonDefenseLab(team->GetID())) huntDistanceThreshold*=HorizonDefenseValue(1);''')
edit(el,"    const float hzBefore=inputVelocityFloat;",r'''    // Cancel overlapping optional magnets and let the ordinary role strategy
    // recover its shape. Keep the designated primary and the explicitly
    // assigned secondary (if enabled) distinct.
    const bool hzSettledDefense=HorizonDefenseLab(team->GetID()) && opp &&
      opp->HasUniquePossession() && !teamHasBestPossession &&
      CastPlayer()->GetFormationEntry().role!=e_PlayerRole_GK &&
      opp->GetPosition().coords[0]*team->GetSide()<28.f &&
      player!=match->GetDesignatedPossessionPlayer();
    const bool hzPrimary=hzSettledDefense && player==team->GetDesignatedTeamPossessionPlayer();
    const bool hzSecondary=hzSettledDefense && !hzPrimary && HorizonDefenseValue(2)>0.f &&
      team->GetController()->GetTeamPressurePlayer()==player &&
      team->GetController()->GetEndApplyTeamPressure_ms()>match->GetActualTime_ms();
    bool hzContain=false;
    Vector3 hzContainDirection(0);
    float hzContainSpeed=0.f;
    if(hzSettledDefense && !hzPrimary && !hzSecondary && forceMagnet) {
      forceMagnet=false;extraHaste=false;
      inputDirection=rawInputDirection;
      inputVelocityFloat=rawInputVelocityFloat;
    }
    if(hzPrimary) {
      const Vector3 carrier=opp->GetPosition().Get2D();
      const float distance=(carrier-player->GetPosition().Get2D()).GetLength();
      const float stand=HorizonDefenseValue(3);
      // Do not prevent a nearby player from challenging an exposed ball.
      if(distance>stand && distance<12.f*HorizonDefenseValue(1)) {
        const Vector3 goal(pitchHalfW*team->GetSide(),0,0);
        const Vector3 goalward=(goal-carrier).GetNormalized(Vector3(team->GetSide(),0,0));
        const Vector3 target=carrier+opp->GetMovement().Get2D()*0.12f+goalward*stand;
        const Vector3 delta=target-player->GetPosition().Get2D();
        hzContainDirection=delta.GetNormalized(inputDirection);
        hzContainSpeed=std::clamp(delta.GetLength()*2.f,0.f,sprintVelocity*HorizonDefenseValue(0));
        hzContain=true;
        forceMagnet=false;extraHaste=false;
      }
    }
    const float hzBefore=inputVelocityFloat;''')
edit(el,"    _MovementCommand(commandQueue, forceMagnet, extraHaste);\n    if(HorizonMovement::enabled()",r'''    _MovementCommand(commandQueue, forceMagnet, extraHaste);
    if(hzContain && !commandQueue.empty()) {
      auto& movement=commandQueue.back();
      if(movement.desiredFunctionType==e_FunctionType_Movement) {
        movement.desiredDirection=hzContainDirection;
        movement.desiredVelocityFloat=hzContainSpeed;
        movement.useDesiredLookAt=true;
        movement.desiredLookAt=opp->GetPosition().Get2D();
      }
    }
    if(HorizonMovement::enabled()''')
edit(m,r'    << ",\"team_switch_v\":1"',r'''    << ",\"team_switch_v\":1"
    << ",\"defense_lab_v\":1"
    << ",\"defense_lab_active\":" << (HorizonDefenseLab(1)?"true":"false")
    << ",\"defense_lab_values\":[" << hzTouch.defenseValues[0] << ',' << hzTouch.defenseValues[1]
       << ',' << hzTouch.defenseValues[2] << ',' << hzTouch.defenseValues[3] << ']' ''')
print("Defensive Intelligence A: isolated away-side pressure lab, four live settings; no global difficulty or contact changes.")


# Football Playground A: same native match, fixed starts, no substitute physics.
# The optional packet tail is mode (0 match, 1 free, 2 duel, 3 finishing), reset counter.
edit(m,"  int defenseLab=0;",r'''  int playgroundMode=0;
  long long playgroundReset=0;
  int defenseLab=0;''')
edit(m,"                defenseValues[3]=std::clamp(containment,100,300);",r'''                defenseValues[3]=std::clamp(containment,100,300);
                int pg; long long reset;
                if(in>>pg>>reset && reset>=0) {
                  playgroundMode=std::clamp(pg,0,3);
                  playgroundReset=reset;
                }''')
edit(m,"void Match::Process() {",r'''
namespace {
Match* hzPlayMatch=nullptr;
int hzPlayMode=0, hzPlayAttacker=-1, hzPlayOpponent=-1;
long long hzPlayAck=-1;
std::vector<std::pair<Player*,Vector3>> hzPlaySaved;
Vector3 hzPlaySavedBall(0);
}
bool HorizonPlaygroundActive() { return hzPlayMode!=0; }
bool HorizonPlaygroundFrozen(Player* p) {
  if(!HorizonPlaygroundActive()) return false;
  return p->GetTeamID()==0 ? p->GetID()!=hzPlayAttacker : p->GetID()!=hzPlayOpponent;
}
void HorizonPlaygroundTick(Match* match) {
  if(!std::getenv("FOOTBALL_EMBEDDED")) return;
  if(hzPlayMatch!=match) {
    hzPlayMatch=match; hzPlayMode=0; hzPlayAck=-1; hzPlaySaved.clear();
  }
  // Emergency isolation: keep the wire format for Fluid, but prohibit drill entry until the native lifecycle is validated.
  const int requested=0;
  if(requested==0) {
    if(hzPlayMode) {
      hzPlayMode=0;
      match->ResetSituation(hzPlaySavedBall);
      for(auto& row:hzPlaySaved)
        if(row.first->IsActive()) row.first->ResetPosition(row.second,hzPlaySavedBall);
      match->GetBall()->SetPosition(hzPlaySavedBall);
      match->GetBall()->SetMomentum(Vector3(0));
      match->StopSetPiece(); match->StartPlay();
      hzPlaySaved.clear();
    }
    hzPlayAck=hzTouch.playgroundReset;
    return;
  }
  if(!match->IsInPlay() || match->IsInSetPiece() || match->GetPause()) return;
  if(hzPlayMode==requested && hzPlayAck==hzTouch.playgroundReset) return;
  auto* home=match->GetTeam(0);
  auto* away=match->GetTeam(1);
  auto* striker=home->GetPlayer(hzStriker);
  if(!striker || !striker->IsActive()) return;
  std::vector<Player*> h,a;
  home->GetActivePlayers(h); away->GetActivePlayers(a);
  Player* opponent=nullptr;
  if(requested==2) {
    for(auto* p:a) if(p->GetFormationEntry().role!=e_PlayerRole_GK) { opponent=p; break; }
  } else if(requested==3) opponent=away->GetGoalie();
  if(requested!=1 && (!opponent || !opponent->IsActive())) return;
  if(hzPlayMode==0) {
    hzPlaySaved.clear();
    for(auto* p:h) hzPlaySaved.emplace_back(p,p->GetPosition());
    for(auto* p:a) hzPlaySaved.emplace_back(p,p->GetPosition());
    hzPlaySavedBall=match->GetBall()->Predict(0).Get2D();
  }
  hzPlayAttacker=striker->GetID();
  hzPlayOpponent=opponent?opponent->GetID():-1;
  hzPlayMode=requested;
  const float sign=-home->GetSide();
  const Vector3 start((requested==3?34.f:0.f)*sign,0,0);
  const Vector3 ball=start+Vector3(.75f*sign,0,0);
  const Vector3 goal(pitchHalfW*sign,0,0);
  match->ResetSituation(ball);
  int slot=0;
  for(auto* p:h) {
    if(p==striker) p->ResetPosition(start,goal);
    else p->ResetPosition(Vector3(-43.f+4.f*slot++,pitchHalfH+9.f,0),ball);
  }
  slot=0;
  for(auto* p:a) {
    if(p==opponent) {
      const Vector3 at((requested==3?pitchHalfW-1.5f:7.f)*sign,0,0);
      p->ResetPosition(at,start);
    } else p->ResetPosition(Vector3(-43.f+4.f*slot++,-pitchHalfH-9.f,0),ball);
  }
  match->GetBall()->SetPosition(ball);
  match->GetBall()->SetMomentum(Vector3(0));
  match->StopSetPiece(); match->StartPlay();
  hzPlayAck=hzTouch.playgroundReset;
}
void Match::Process() {''')
edit(m,"  HorizonTouchTick(this);","  HorizonTouchTick(this);\n  HorizonPlaygroundTick(this);")
# Keep match time, goal bookkeeping and referee stoppages out of the drills.
edit(m,"    referee->Process();","    if(!HorizonPlaygroundActive()) referee->Process();")
edit(m,"    if (IsInPlay() && !IsInSetPiece()) {\n      matchTimeExact_ms +=","    if (!HorizonPlaygroundActive() && IsInPlay() && !IsInSetPiece()) {\n      matchTimeExact_ms +=")
edit(m,"    bool t1goal = CheckForGoal(teams[0]->GetSide());\n    bool t2goal = CheckForGoal(teams[1]->GetSide());",r'''    bool t1goal = !HorizonPlaygroundActive() && CheckForGoal(teams[0]->GetSide());
    bool t2goal = !HorizonPlaygroundActive() && CheckForGoal(teams[1]->GetSide());''')
edit(m,"    if (GetReferee()->GetBuffer().active == true &&","    if (!HorizonPlaygroundActive() && GetReferee()->GetBuffer().active == true &&")
edit(m,"  GetTeam(1)->GetActivePlayers(players);",r'''  GetTeam(1)->GetActivePlayers(players);
  if(HorizonPlaygroundActive())
    players.erase(std::remove_if(players.begin(),players.end(),HorizonPlaygroundFrozen),players.end());''',expected=2)
pp="src/onthepitch/player/player.cpp"
edit(pp,"void Player::Process() {",r'''bool HorizonPlaygroundFrozen(Player* p);
void Player::Process() {
  if(HorizonPlaygroundFrozen(this)) return;''')
edit(pp,"void Player::UpdatePossessionStats(bool onInterval) {",r'''bool HorizonPlaygroundFrozen(Player* p);
void Player::UpdatePossessionStats(bool onInterval) {
  if(HorizonPlaygroundFrozen(this)) {
    hasPossession=false; hasBestPossession=false; hasUniquePossession=false;
    timeNeededToGetToBall_ms=99999; timeNeededToGetToBall_optimistic_ms=99999;
    return;
  }''')
edit("src/onthepitch/referee.cpp","void Referee::TripNotice(Player* tripee, Player* tripper, int tackleType) {",r'''bool HorizonPlaygroundActive();
void Referee::TripNotice(Player* tripee, Player* tripper, int tackleType) {
  if(HorizonPlaygroundActive()) return;''')
edit(m,r'    << ",\"defense_lab_v\":1"',r'''    << ",\"playground_v\":1"
    << ",\"playground_mode\":" << hzPlayMode
    << ",\"playground_ack\":" << hzPlayAck
    << ",\"playground_attacker\":" << hzPlayAttacker
    << ",\"playground_opponent\":" << hzPlayOpponent
    << ",\"defense_lab_v\":1"''')
print("Football Playground A: opt-in real native match drills, parked non-participants, reset acknowledgement.")


# Fluid Mechanics I: independent action aim, deterministic receiver commitment,
# contextual crossing and predictive lead. Never bypass native contact checks.
edit(m,"  int playgroundMode=0;",r'''  int fluidEnabled=1, fluidAssist=75, fluidCone=25, fluidBuffer=350;
  int playgroundMode=0;''')
edit(m,"                  playgroundReset=reset;",r'''                  playgroundReset=reset;
                  int enabled, assist, cone, buffer;
                  if(in>>enabled>>assist>>cone>>buffer) {
                    fluidEnabled=enabled==1;
                    fluidAssist=std::clamp(assist,0,100);
                    fluidCone=std::clamp(cone,5,60);
                    fluidBuffer=std::clamp(buffer,150,700);
                  }''')
edit(rh,"bool HorizonEvolutionEnabled();",r'''bool HorizonEvolutionEnabled();
bool HorizonFluidEnabled();
int HorizonFluidAssist();
int HorizonFluidCone();
int HorizonFluidBuffer();
bool HorizonPlaygroundFrozen(Player* p);''')
edit(m,"bool HorizonTouchSwipe() { return hzTouch.swipe; }",r'''bool HorizonTouchSwipe() { return hzTouch.swipe; }
bool HorizonFluidEnabled() {
  return hzTouch.fluidEnabled && hzTouch.evolution && hzTouch.mode>0 &&
         std::getenv("FOOTBALL_EMBEDDED");
}
int HorizonFluidAssist() {return hzTouch.fluidAssist;}
int HorizonFluidCone() {return hzTouch.fluidCone;}
int HorizonFluidBuffer() {return hzTouch.fluidBuffer;}''')
edit(hh,"  Vector3 horizonPreparedAim=Vector3(0);",r'''  Vector3 horizonPreparedAim=Vector3(0);
  int hzFluidReceiver=-2;
  bool hzFluidCross=false;
  long long hzFluidSolveUs=0;
  Vector3 hzFluidDirection=Vector3(0);
public:
  int GetFluidReceiver() const {return hzFluidReceiver;}
  bool GetFluidCross() const {return hzFluidCross;}
  long long GetFluidSolveUs() const {return hzFluidSolveUs;}
  Vector3 GetFluidDirection() const {return hzFluidDirection;}
protected:''')
edit(hc,'#include "humancontroller.hpp"','#include "humancontroller.hpp"\n#include <chrono>')
edit(hc,"static float HorizonGroundPassCharge(int ms) {",r'''// Select with raw intended direction, not the animation-facing direction.
static Player* HorizonFluidSelect(Match* match,Player* p,e_FunctionType type,
    const Vector3& aim,float power,bool& cross,Vector3& resolved) {
  cross=false;
  resolved=aim.Get2D().GetNormalized(p->GetBodyDirectionVec().Get2D());
  if(HorizonFluidAssist()==0) return nullptr;
  const Vector3 origin=p->GetPosition().Get2D();
  const float sign=-p->GetTeam()->GetSide();
  const bool through=type==e_FunctionType_LongPass;
  const bool high=type==e_FunctionType_HighPass;
  const float cone=HorizonFluidCone()*pi/180.f;
  const bool flank=std::abs(origin.coords[1])>pitchHalfH-11.f &&
                    origin.coords[0]*sign>pitchHalfW-28.f;
  // In advanced wide areas, a plain lob while running down the line can
  // mean cross. Strong explicit inward/backward aim always takes precedence.
  const bool crossCandidate=high && flank && resolved.coords[0]*sign>0.72f &&
                             std::abs(resolved.coords[1])<0.55f;
  std::vector<Player*> mates, opponents;
  p->GetTeam()->GetActivePlayers(mates);
  match->GetTeam(1-p->GetTeamID())->GetActivePlayers(opponents);
  Player* best=nullptr;
  float bestScore=1e6f;
  Vector3 bestPoint(0);
  const float desired=std::clamp(power*60.f,4.f,60.f);
  for(auto* q:mates) {
    if(q==p || HorizonPlaygroundFrozen(q) || !q->IsActive()) continue;
    const Vector3 pos=q->GetPosition().Get2D();
    const Vector3 v=q->GetMovement().Get2D();
    const float dist=(pos-origin).GetLength();
    if(dist<1.f || dist>65.f) continue;
    const float flight=std::clamp(dist/(high?17.f:22.f),0.15f,1.6f);
    Vector3 point=pos+v*(through?flight:std::min(flight,0.65f));
    point.coords[0]=std::clamp(point.coords[0],-pitchHalfW+1.f,pitchHalfW-1.f);
    point.coords[1]=std::clamp(point.coords[1],-pitchHalfH+1.f,pitchHalfH-1.f);
    const Vector3 delta=point-origin;
    const float angle=std::abs(delta.GetNormalized(resolved).GetAngle2D(resolved));
    const bool box=pos.coords[0]*sign>pitchHalfW-20.f && std::abs(pos.coords[1])<20.f &&
                   q->GetFormationEntry().role!=e_PlayerRole_GK;
    const bool asCross=crossCandidate && box;
    if(!asCross && angle>cone) continue;
    float space=12.f;
    for(auto* o:opponents) if(!HorizonPlaygroundFrozen(o))
      space=std::min(space,(o->GetPosition().Get2D()-point).GetLength());
    float score=angle/std::max(cone,0.01f)*1.8f +
      std::abs(dist-desired)/std::max(12.f,desired)*0.55f;
    if(through) score-=0.32f*std::clamp(v.GetDotProduct(resolved)/6.f,0.f,1.f)
                     +0.15f*std::clamp(space/6.f,0.f,1.f);
    if(asCross) score=0.12f+0.025f*std::abs(pos.coords[1])+
                          0.025f*std::abs(pos.coords[0]*sign-(pitchHalfW-9.f))-
                          0.12f*std::clamp(space/5.f,0.f,1.f);
    if(score<bestScore || (score==bestScore && best && q->GetID()<best->GetID())) {
      best=q;bestScore=score;bestPoint=point;cross=asCross;
    }
  }
  if(best && cross) resolved=(bestPoint-origin).GetNormalized(resolved);
  return best;
}
static float HorizonGroundPassCharge(int ms) {''')
# Commit raw joystick intention on release, while body movement remains native.
edit(hc,"        horizonPreparedAim=currentDirection;",r'''        horizonPreparedAim=HorizonFluidEnabled() && hid->GetDirection().GetLength()>0.15f ?
          hid->GetDirection().GetNormalized(currentDirection) : currentDirection;''')
edit(hc,"    hzResponseReleased=hzResponseQueued=false;\n    hzPressMs=hzReleaseMs=hzQueueMs=0;\n  }",r'''    hzResponseReleased=hzResponseQueued=false;
    hzPressMs=hzReleaseMs=hzQueueMs=0;
    hzFluidReceiver=-2; hzFluidCross=false; hzFluidSolveUs=0; hzFluidDirection=Vector3(0);
  }''')
edit(hc,"  hzResponseReleased=hzResponseQueued=false;\n  hzPressMs=hzReleaseMs=hzQueueMs=0;\n  actionButton",r'''  hzResponseReleased=hzResponseQueued=false;
  hzPressMs=hzReleaseMs=hzQueueMs=0;
  hzFluidReceiver=-2; hzFluidCross=false; hzFluidSolveUs=0; hzFluidDirection=Vector3(0);
  actionButton''')
# Extend the measured response path from locked player mode to team touch.
edit(hc,'team->HasHorizonCareerControl() && !match->IsInSetPiece()', '(team->HasHorizonCareerControl() || HorizonFluidEnabled()) && !match->IsInSetPiece()',expected=6)
# Keep imminent one-touch requests alive, but expire stale fluid requests.
edit(hc,"(actionBufferTime_ms > 2000 ||",r'''(actionBufferTime_ms > ((HorizonFluidEnabled() && !hzAnticipation &&
         !CastPlayer()->TouchPending()) ? HorizonFluidBuffer() : 2000) ||''')
# Set the existing engine's forcedTargetPlayer on each committed pass command.
# The receiver identity is cached across requeue calls; no per-frame target jumping.
p=Path(hc);s=p.read_text()
start=s.index("      } else if (actionButton == e_ButtonFunction_ShortPass) {")
end=s.index("      } else if (actionButton == e_ButtonFunction_Shot) {",start)
chunk=s[start:end]
anchor="        AI_GetPass(CastPlayer(), command.desiredFunctionType, command.touchInfo.inputDirection,"
assert chunk.count(anchor)==3
prefix=r'''        if(touchCharge && HorizonFluidEnabled() && !match->IsInSetPiece()) {
          if(hzFluidReceiver==-2) {
            const auto begin=std::chrono::steady_clock::now();
            auto* receiver=HorizonFluidSelect(match,CastPlayer(),command.desiredFunctionType,
                command.touchInfo.inputDirection,command.touchInfo.inputPower,hzFluidCross,hzFluidDirection);
            hzFluidReceiver=receiver?receiver->GetID():-1;
            hzFluidSolveUs=std::chrono::duration_cast<std::chrono::microseconds>(
                std::chrono::steady_clock::now()-begin).count();
            printf("[hz fluid] press=%lu receiver=%d cross=%d solve_us=%lld\n",
                   hzPressMs,hzFluidReceiver,int(hzFluidCross),hzFluidSolveUs);
          }
          if(hzFluidReceiver>=0) {
            auto* receiver=team->GetPlayer(hzFluidReceiver);
            if(receiver && receiver->IsActive() && !HorizonPlaygroundFrozen(receiver)) {
              command.touchInfo.forcedTargetPlayer=receiver;
              command.touchInfo.inputDirection=hzFluidDirection;
            }
          }
        }
'''
chunk=chunk.replace(anchor,prefix+anchor)
assert chunk.count("command.touchInfo.targetPlayer);")==2
chunk=chunk.replace("command.touchInfo.targetPlayer);","command.touchInfo.targetPlayer, command.touchInfo.forcedTargetPlayer);")
assert chunk.count("command.touchInfo.targetPlayer, nullptr, command.touchInfo.loftedThrough);")==1
chunk=chunk.replace("command.touchInfo.targetPlayer, nullptr, command.touchInfo.loftedThrough);",
                    "command.touchInfo.targetPlayer, command.touchInfo.forcedTargetPlayer, command.touchInfo.loftedThrough);")
p.write_text(s[:start]+chunk+s[end:])
# Preserve charge semantics on a locked target instead of using the original
# forced-set-piece full-power override. AI and original retain their behavior.
af="src/onthepitch/AIsupport/AIfunctions.cpp"
edit(af,'#include "../match.hpp"','#include "../match.hpp"\n#include "../horizon_rhythm.hpp"')
edit(af,"  assert(forcedTargetPlayer != player);",r'''  const bool hzLocked=forcedTargetPlayer && HorizonFluidEnabled() && player->GetExternalController() &&
    !player->GetTeam()->GetMatch()->IsInSetPiece() && !HorizonPlaygroundFrozen(forcedTargetPlayer);
  assert(forcedTargetPlayer != player);''')
edit(af,"    autoTarget = forcedTargetPlayer->GetPosition() +",r'''    if(hzLocked && (passType==e_FunctionType_LongPass || loftedThrough))
      passDuration=std::clamp((forcedTargetPlayer->GetPosition()-playerPos).GetLength()/22.f,0.30f,1.5f);
    autoTarget = forcedTargetPlayer->GetPosition() +''')
edit(af,"    adaptedAutoDirectionBias = 1.0;\n    adaptedAutoPowerBias = 1.0;",r'''    adaptedAutoDirectionBias = hzLocked ? 0.60f+0.40f*HorizonFluidAssist()/100.f : 1.f;
    adaptedAutoPowerBias = hzLocked && passType==e_FunctionType_ShortPass ? autoPowerBias : 1.f;''')
# Through balls to moving runners use their motion rather than a fixed forward
# offset; the existing native contact, error and ball physics still apply.
edit(af,"    offset = Vector3(-player->GetTeam()->GetSide() * targetDistance * 0.2f, 0, 0);",r'''    offset = Vector3(-player->GetTeam()->GetSide() * targetDistance * 0.2f, 0, 0);
    if(hzLocked && forcedTargetPlayer->GetMovement().Get2D().GetLength()>1.2f)
      offset=forcedTargetPlayer->GetMovement().Get2D()*std::clamp(targetDistance/70.f,0.10f,0.45f);''')
# Expose native intent and selector duration in the same snapshot as input.
edit(m,"  Vector3 hzAim(0);",r'''  Vector3 hzAim(0),hzFluidAim(0);
  int hzFluidTarget=-2; bool hzFluidCrossing=false; long long hzFluidUs=0;''')
edit(m,"      hzIncoming=HorizonIncomingBall(this,gamer->GetSelectedPlayer());",r'''      hzIncoming=HorizonIncomingBall(this,gamer->GetSelectedPlayer());
      hzFluidTarget=hc->GetFluidReceiver();
      hzFluidCrossing=hc->GetFluidCross();
      hzFluidUs=hc->GetFluidSolveUs();
      hzFluidAim=hc->GetFluidDirection();''')
edit(m,r'    << ",\"playground_v\":1"',r'''    << ",\"fluid_v\":1"
    << ",\"fluid_active\":" << (HorizonFluidEnabled()?"true":"false")
    << ",\"fluid_values\":[" << HorizonFluidAssist() << ',' << HorizonFluidCone() << ',' << HorizonFluidBuffer() << ']'
    << ",\"fluid_target\":" << hzFluidTarget
    << ",\"fluid_cross\":" << (hzFluidCrossing?"true":"false")
    << ",\"fluid_solver_us\":" << hzFluidUs
    << ",\"fluid_aim\":[" << hzFluidAim.coords[0] << ',' << hzFluidAim.coords[1] << ']'
    << ",\"playground_v\":1"''')
print("Fluid I: action intent independent of facing, committed receiver, contextual cross and timing telemetry.")


# Fluid Mechanics II A: preindexed animation candidates, early safe transitions
# and quicker recovery after completed contacts. Never skip the touch solver.
edit(m,"  int fluidEnabled=1, fluidAssist=75, fluidCone=25, fluidBuffer=350;",
r'''  int fluidEnabled=1, fluidAssist=75, fluidCone=25, fluidBuffer=350;
  int fluidFlow=1;''')
edit(m,"                    fluidBuffer=std::clamp(buffer,150,700);",
r'''                    fluidBuffer=std::clamp(buffer,150,700);
                    int flow;
                    if(in>>flow) fluidFlow=flow==1;''')
edit(rh,"bool HorizonFluidEnabled();",r'''bool HorizonFluidEnabled();
bool HorizonFluidFlowEnabled();
unsigned long HorizonFluidFlowAttempts();
unsigned long HorizonFluidFlowSelections();
long long HorizonFluidFlowSelectUs();''')
edit(m,"int HorizonFluidAssist() {return hzTouch.fluidAssist;}",r'''bool HorizonFluidFlowEnabled() {return HorizonFluidEnabled() && hzTouch.fluidFlow;}
int HorizonFluidAssist() {return hzTouch.fluidAssist;}''')
# Exact function-type index: precompute only the same first predicate that
# CrudeSelection already uses. Preserve order and every subsequent filter.
ac="src/onthepitch/player/humanoid/animcollection.cpp"
ah="src/onthepitch/player/humanoid/animcollection.hpp"
edit(ah,'#include "../../../gamedefines.hpp"','#include "../../../gamedefines.hpp"\n#include <map>')
edit(ah,"  bool byFunctionType;\n  e_FunctionType functionType;",r'''  bool byFunctionType;
  bool hzIndexed=false;
  e_FunctionType functionType;''')
edit(ah,"  void CrudeSelection(DataSet& dataSet, const CrudeSelectionQuery& query);",r'''  void CrudeSelection(DataSet& dataSet, const CrudeSelectionQuery& query);
  void HorizonWarmActionIndex();''')
edit(ah,"  std::vector<Animation*> animations;",r'''  std::vector<Animation*> animations;
  std::map<e_FunctionType,std::vector<int>> hzActionIndex;
  std::size_t hzActionIndexSize=0;''')
edit(ac,"  animations.clear();","  animations.clear();\n  hzActionIndex.clear(); hzActionIndexSize=0;")
edit(ac,"void AnimCollection::CrudeSelection(DataSet& dataSet, const CrudeSelectionQuery& query) {",
r'''void AnimCollection::HorizonWarmActionIndex() {
  if(hzActionIndexSize==animations.size() && !hzActionIndex.empty()) return;
  hzActionIndex.clear();
  const e_FunctionType types[]={e_FunctionType_ShortPass,e_FunctionType_HighPass,e_FunctionType_Shot};
  for(auto type:types) {
    auto& ids=hzActionIndex[type];
    for(std::size_t i=0;i<animations.size();++i)
      if(_CheckFunctionType(animations[i]->GetAnimType(),type)) ids.push_back(static_cast<int>(i));
  }
  hzActionIndexSize=animations.size();
}
void AnimCollection::CrudeSelection(DataSet& dataSet, const CrudeSelectionQuery& query) {''')
edit(ac,"  int animSize = animations.size();\n\n  for (int i = 0; i < animSize; i++) {",
r'''  const std::vector<int>* indexed=nullptr;
  if(query.hzIndexed && query.byFunctionType) {
    HorizonWarmActionIndex();
    auto it=hzActionIndex.find(query.functionType);
    if(it!=hzActionIndex.end()) indexed=&it->second;
  }
  const int animSize=static_cast<int>(indexed?indexed->size():animations.size());
  for(int slot=0;slot<animSize;++slot) {
    const int i=indexed?indexed->at(slot):slot;''')
# Per-humanoid safe scheduling; don't change AI, set pieces, trip or special states.
uh="src/onthepitch/player/humanoid/humanoid.hpp"
edit(u,'#include "humanoid.hpp"','#include "humanoid.hpp"\n#include "../controller/humancontroller.hpp"\n#include "../../horizon_rhythm.hpp"\n#include <chrono>')
edit(u,"void Humanoid::Process() {",r'''namespace {
unsigned long hzFlowAttempts=0,hzFlowSelections=0;
long long hzFlowSelectUs=0;
bool hzIsAttack(e_FunctionType f) {
  return f==e_FunctionType_ShortPass || f==e_FunctionType_LongPass ||
         f==e_FunctionType_HighPass || f==e_FunctionType_Shot;
}
bool hzIsReception(e_FunctionType f) {
  return f==e_FunctionType_Trap || f==e_FunctionType_BallControl;
}
}
unsigned long HorizonFluidFlowAttempts(){return hzFlowAttempts;}
unsigned long HorizonFluidFlowSelections(){return hzFlowSelections;}
long long HorizonFluidFlowSelectUs(){return hzFlowSelectUs;}
void Humanoid::Process() {''')
edit(u,"  bool mayReQueue = allowReQueue;",r'''  const bool hzFlow=HorizonFluidFlowEnabled() && CastPlayer()->GetExternalController() &&
      team->GetID()==0 && match->IsInPlay() && !match->IsInSetPiece() &&
      match->GetBallRetainer()==nullptr &&
      currentAnim->anim->GetVariable("incoming_special_state").empty() &&
      currentAnim->anim->GetVariable("outgoing_special_state").empty();
  HumanController* hzHuman=nullptr;
  if(hzFlow) {
    auto* candidate=static_cast<HumanController*>(CastPlayer()->GetExternalController());
    if(candidate->GetHIDevice()->GetIdentifier()=="horizon-touch") hzHuman=candidate;
  }
  if(hzHuman) anims->HorizonWarmActionIndex();
  const bool hzPrepared=hzHuman && hzHuman->HasHorizonPreparedAction();
  const bool hzNear=hzPrepared && (CastPlayer()->HasPossession() ||
      HorizonIncomingBall(match,CastPlayer()) ||
      (match->GetBall()->Predict(100).Get2D()-spatialState.position).GetLength()<2.5f);
  const bool hzEarlyAction=hzNear &&
      (currentAnim->functionType==e_FunctionType_Movement ||
       (hzIsReception(currentAnim->functionType) && TouchPending()));
  const bool hzAfterContact=hzHuman && hzIsAttack(currentAnim->functionType) &&
      currentAnim->touchFrame>=0 && !TouchPending() &&
      currentAnim->frameNum>=currentAnim->touchFrame+8 &&
      currentAnim->frameNum+6<currentAnim->anim->GetEffectiveFrameCount() &&
      match->GetActualTime_ms()>=CastPlayer()->GetLastTouchTime_ms() &&
      match->GetActualTime_ms()-CastPlayer()->GetLastTouchTime_ms()<350 &&
      CastPlayer()->GetLastTouchType()==e_TouchType_Intentional_Kicked &&
      ((match->GetActualTime_ms()%20)==0);
  bool mayReQueue = allowReQueue;''')
edit(u,"    if (!frameNumPredicate)\n      mayReQueue = false;",
r'''    if(hzEarlyAction || hzAfterContact) frameNumPredicate=true;
    if (!frameNumPredicate)
      mayReQueue = false;''')
edit(u,"    if (((currentAnim->functionType == e_FunctionType_Movement && !CastPlayer()->HasPossession() &&",
r'''    if ((hzAfterContact || ((currentAnim->functionType == e_FunctionType_Movement && !CastPlayer()->HasPossession() &&''')
edit(u,"         (currentAnim->functionType == e_FunctionType_BallControl && TouchPending())) &&",
r'''         (currentAnim->functionType == e_FunctionType_BallControl && TouchPending()))) &&''')
edit(u,"      found = SelectAnim(command, interruptAnim, preferPassAndShot);",r'''      const bool hzTimed=hzHuman && hzIsAttack(command.desiredFunctionType);
      if(hzTimed) {
        ++hzFlowAttempts;
        const auto t=std::chrono::steady_clock::now();
        found=SelectAnim(command,interruptAnim,preferPassAndShot);
        hzFlowSelectUs=std::chrono::duration_cast<std::chrono::microseconds>(
            std::chrono::steady_clock::now()-t).count();
        if(found) {
          ++hzFlowSelections;
          printf("[hz flow] selected t=%lu type=%d select_us=%lld early=%d\n",
                 match->GetActualTime_ms(),int(command.desiredFunctionType),hzFlowSelectUs,int(hzEarlyAction));
        }
      } else found = SelectAnim(command, interruptAnim, preferPassAndShot);''')
# Allow only movement after a completed actual kick, with normal blending,
# and keep all original geometric/animation checks for the selected clip.
edit(u,"    if (currentAnim->functionType != e_FunctionType_Movement &&\n        command.desiredFunctionType == e_FunctionType_Movement)\n      return false;",
r'''    const bool hzRecovery=HorizonFluidFlowEnabled() && CastPlayer()->GetExternalController() &&
      team->GetID()==0 && !match->IsInSetPiece() && hzIsAttack(currentAnim->functionType) &&
      currentAnim->touchFrame>=0 && currentAnim->frameNum>=currentAnim->touchFrame+8 &&
      CastPlayer()->GetLastTouchType()==e_TouchType_Intentional_Kicked &&
      match->GetActualTime_ms()>=CastPlayer()->GetLastTouchTime_ms() &&
      match->GetActualTime_ms()-CastPlayer()->GetLastTouchTime_ms()<350;
    if (currentAnim->functionType != e_FunctionType_Movement &&
        command.desiredFunctionType == e_FunctionType_Movement && !hzRecovery)
      return false;''')
# Opt into the exact index only for fluid human action queries.
edit(u,"  query.byFunctionType = true;\n  query.functionType = command.desiredFunctionType;",
r'''  query.byFunctionType = true;
  query.hzIndexed=HorizonFluidFlowEnabled() && command.hzHumanResponse &&
                  hzIsAttack(command.desiredFunctionType);
  query.functionType = command.desiredFunctionType;''')
# Expand existing strictly compatible early-contact preference from 3 to 6
# candidates only under Fluid II, leaving native contact solver in charge.
edit(u,"    for(auto it=dataSet.begin();it!=dataSet.end() && inspected<3;++it,++inspected) {",
r'''    const int hzLimit=HorizonFluidFlowEnabled()?6:3;
    for(auto it=dataSet.begin();it!=dataSet.end() && inspected<hzLimit;++it,++inspected) {''')
# Let a new input be registered immediately after the previous kick.
# Do not clear a newly started action merely because the old clip is playing.
edit(hc,"      !CastPlayer()->TouchPending()) {\n    actionMode = 0;",
r'''      !CastPlayer()->TouchPending() &&
      !(HorizonFluidFlowEnabled() && hzPressMs>CastPlayer()->GetLastTouchTime_ms())) {
    actionMode = 0;''',expected=2)
# The defensive reset above is restored unchanged: it has no flow semantics.
p=Path(hc);s=p.read_text()
a=r'''      (functionType == e_FunctionType_Sliding || functionType == e_FunctionType_Interfere) &&
      !CastPlayer()->TouchPending() &&
      !(HorizonFluidFlowEnabled() && hzPressMs>CastPlayer()->GetLastTouchTime_ms())) {'''
b=r'''      (functionType == e_FunctionType_Sliding || functionType == e_FunctionType_Interfere) &&
      !CastPlayer()->TouchPending()) {'''
assert s.count(a)==1
p.write_text(s.replace(a,b))
edit(hc,"  // A new action starts with an uncommitted gauge.",r'''  // Retire only the previously released action after its actual touch.
  // A fresh edge on this tick can then be buffered by the original input path.
  if(HorizonFluidFlowEnabled() && hid->GetIdentifier()=="horizon-touch" &&
      actionMode==2 && hzResponseReleased && !CastPlayer()->TouchPending() &&
      CastPlayer()->GetLastTouchType()==e_TouchType_Intentional_Kicked &&
      CastPlayer()->GetLastTouchTime_ms()>=hzPressMs &&
      CastPlayer()->GetLastTouchTime_ms()>=hzReleaseMs &&
      match->GetActualTime_ms()-CastPlayer()->GetLastTouchTime_ms()<150) {
    actionMode=0; gauge_ms=0; actionBufferTime_ms=0;
  }
  // A new action starts with an uncommitted gauge.''')
edit(m,r'    << ",\"fluid_v\":1"',r'''    << ",\"fluid_v\":1"
    << ",\"fluid_flow_v\":1"
    << ",\"fluid_flow_active\":" << (HorizonFluidFlowEnabled()?"true":"false")
    << ",\"fluid_flow_attempts\":" << HorizonFluidFlowAttempts()
    << ",\"fluid_flow_selected\":" << HorizonFluidFlowSelections()
    << ",\"fluid_flow_select_us\":" << HorizonFluidFlowSelectUs()''')
print("Fluid II A: exact preindexed animation shortlist, bounded early transitions, post-kick input and native timing.")


# Fluid III A: coordinated off-ball support in the human-controlled team.
# Stable, bounded roles on top of native formation/marking, not new physics.
edit(m,"  int fluidFlow=1;","  int fluidFlow=1;\n  int fluidCollective=1, fluidSupport=65, fluidRuns=55;")
edit(m,"                    if(in>>flow) fluidFlow=flow==1;",r'''                    if(in>>flow) {
                      fluidFlow=flow==1;
                      int collective,support,runs;
                      if(in>>collective>>support>>runs) {
                        fluidCollective=collective==1;
                        fluidSupport=std::clamp(support,0,100);
                        fluidRuns=std::clamp(runs,0,100);
                      }
                    }''')
edit(rh,"bool HorizonFluidFlowEnabled();",r'''bool HorizonFluidFlowEnabled();
bool HorizonFluidCollectiveEnabled();
int HorizonFluidSupport();
int HorizonFluidRuns();''')
edit(m,"bool HorizonFluidFlowEnabled() {return HorizonFluidEnabled() && hzTouch.fluidFlow;}",r'''bool HorizonFluidFlowEnabled() {return HorizonFluidEnabled() && hzTouch.fluidFlow;}
bool HorizonFluidCollectiveEnabled() {return HorizonFluidEnabled() && hzTouch.fluidCollective;}
int HorizonFluidSupport() {return hzTouch.fluidSupport;}
int HorizonFluidRuns() {return hzTouch.fluidRuns;}''')
th="src/onthepitch/teamAIcontroller.hpp"
edit(th,"  void UpdateHorizonRhythm();",r'''  void UpdateHorizonRhythm();
  void UpdateHorizonCollective();
  void ClearHorizonCollective();
  int GetHorizonCollectiveRole(int id) const;
  bool GetHorizonCollectiveTarget(int id,Vector3& point) const;
  int GetHorizonCollectiveID(int slot) const {return slot>=0 && slot<3?hzCollectiveID[slot]:-1;}
  int GetHorizonCollectiveCarrier() const {return hzCollectiveCarrier;}
  int GetHorizonCollectivePasser() const {return hzCollectivePasser;}
  unsigned long GetHorizonCollectiveChanges() const {return hzCollectiveChanges;}''')
edit(th,"  int horizonPhase=0;",r'''  int horizonPhase=0;
  int hzCollectiveCarrier=-1,hzCollectivePasser=-1;
  int hzCollectiveID[3]={-1,-1,-1};
  Vector3 hzCollectivePoint[3];
  unsigned long hzCollectiveUpdated=0,hzCollectiveSeen=0,hzCollectivePassUntil=0,hzCollectiveChanges=0;
  bool hzCollectiveValid=false;''')
edit(tc,"void TeamAIController::UpdateHorizonRhythm() {",r'''void TeamAIController::ClearHorizonCollective() {
  hzCollectiveCarrier=hzCollectivePasser=-1;
  for(int i=0;i<3;++i) hzCollectiveID[i]=-1;
  hzCollectiveUpdated=hzCollectiveSeen=hzCollectivePassUntil=0;
  hzCollectiveValid=false;
}
int TeamAIController::GetHorizonCollectiveRole(int id) const {
  if(!hzCollectiveValid || !HorizonFluidCollectiveEnabled() || team->GetID()!=0 ||
      !match->IsInPlay() || match->IsInSetPiece() ||
      match->GetTeam(1)->HasUniquePossession() || match->GetBallRetainer()) return -1;
  for(int i=0;i<3;++i) if(hzCollectiveID[i]==id) return i;
  return -1;
}
bool TeamAIController::GetHorizonCollectiveTarget(int id,Vector3& point) const {
  const int role=GetHorizonCollectiveRole(id);
  if(role<0) return false;
  point=hzCollectivePoint[role]; return true;
}
void TeamAIController::UpdateHorizonCollective() {
  if(!HorizonFluidCollectiveEnabled() || team->GetID()!=0 ||
      !match->IsInPlay() || match->IsInSetPiece() || match->GetBallRetainer() ||
      match->GetTeam(1)->HasUniquePossession() || !horizonPossession ||
      HorizonFluidSupport()==0) {
    ClearHorizonCollective(); return;
  }
  const auto now=match->GetActualTime_ms();
  auto* carrier=team->GetDesignatedTeamPossessionPlayer();
  if(!carrier || !carrier->IsActive() ||
      carrier->GetFormationEntry().role==e_PlayerRole_GK) {
    ClearHorizonCollective(); return;
  }
  // Keep the shape briefly while a pass travels; do not chase its predicted
  // receiver or bounce assignments between marginal possession candidates.
  if(!carrier->HasPossession() && !carrier->HasUniquePossession()) {
    if(!hzCollectiveValid || now<hzCollectiveSeen || now-hzCollectiveSeen>500)
      ClearHorizonCollective();
    return;
  }
  hzCollectiveSeen=now;
  const int carrierID=carrier->GetID();
  const bool changed=carrierID!=hzCollectiveCarrier;
  if(changed) {
    auto* old=hzCollectiveCarrier>=0?team->GetPlayer(hzCollectiveCarrier):nullptr;
    if(old && old->IsActive() && old->GetLastTouchType()==e_TouchType_Intentional_Kicked &&
        now>=old->GetLastTouchTime_ms() && now-old->GetLastTouchTime_ms()<2000) {
      hzCollectivePasser=old->GetID(); hzCollectivePassUntil=now+1700;
    }
    hzCollectiveCarrier=carrierID;
    ++hzCollectiveChanges;
  }
  if(now>=hzCollectivePassUntil) hzCollectivePasser=-1;
  if(!changed && hzCollectiveValid && now>=hzCollectiveUpdated &&
      now-hzCollectiveUpdated<220) return;
  hzCollectiveUpdated=now;
  const int oldIDs[3]={hzCollectiveID[0],hzCollectiveID[1],hzCollectiveID[2]};
  for(int i=0;i<3;++i) hzCollectiveID[i]=-1;
  hzCollectiveValid=true;
  std::vector<Player*> mates,opponents;
  team->GetActivePlayers(mates); match->GetActiveTeamPlayers(1,opponents);
  const Vector3 origin=carrier->GetPosition().Get2D();
  const float sign=-team->GetSide();
  const float tempo=std::clamp(horizonTempo,0.f,1.f);
  const int preset=HorizonTeamPreset(0);
  const int widthOrder=preset>=0?HorizonTeamOrder(0,HorizonTactics::Width):2;
  const float widthScale=0.85f+0.075f*widthOrder;
  const int direct=preset>=0?HorizonTeamOrder(0,HorizonTactics::Directness):2;
  const float forwardBias=0.85f+0.075f*direct;
  const float inward=origin.coords[1]>=0.f?-1.f:1.f;
  Vector3 anchors[3]={
    origin+Vector3(-sign*(5.f+2.f*(1.f-tempo)),inward*7.f*widthScale,0),
    origin+Vector3(sign*(5.f+5.f*tempo)*forwardBias,-inward*8.f*widthScale,0),
    origin+Vector3(sign*(15.f+5.f*tempo)*forwardBias,inward*10.f*widthScale,0)};
  // Near a touchline, offer the second passing angle inside instead of
  // outside the pitch. Keep different longitudinal/lateral passing lanes.
  if(std::abs(origin.coords[1])>pitchHalfH-10.f)
    anchors[1]=origin+Vector3(sign*(7.f+5.f*tempo),inward*4.f,0);
  const auto clearance=[&](const Vector3& target) {
    const Vector3 delta=target-origin;
    const float d2=std::max(1.f,delta.GetDotProduct(delta));
    float lane=10.f,space=10.f;
    for(auto* opp:opponents) {
      const Vector3 q=opp->GetPosition().Get2D()+opp->GetMovement().Get2D()*0.15f;
      const float t=std::clamp((q-origin).GetDotProduct(delta)/d2,0.15f,1.f);
      lane=std::min(lane,(q-origin-delta*t).GetLength());
      space=std::min(space,(q-target).GetLength());
    }
    return std::min(lane,space*0.75f);
  };
  const bool defensivePreset=preset>=0 && HorizonTeamOrder(0,HorizonTactics::Win)==0;
  const bool activeNativeRun=attackingRunPlayer && endApplyAttackingRun_ms>now;
  const bool allowRun=!defensivePreset && !activeNativeRun && HorizonFluidRuns()>0 &&
      horizonOpportunity>0.28f+0.24f*(1.f-HorizonFluidRuns()/100.f) &&
      tempo>0.48f && origin.coords[0]*sign>-18.f;
  for(int slot=0;slot<(allowRun?3:2);++slot) {
    Player* best=nullptr;
    Vector3 bestPoint(0);
    float bestScore=1e6f;
    for(auto* q:mates) {
      const int id=q->GetID();
      if(q==carrier || !q->IsActive() || q->GetExternalController() ||
          HorizonPlaygroundFrozen(q) || id==hzCollectiveID[0] || id==hzCollectiveID[1] ||
          (activeNativeRun && q==attackingRunPlayer)) continue;
      const auto role=q->GetFormationEntry().role;
      if(role==e_PlayerRole_GK || role==e_PlayerRole_CB || role==e_PlayerRole_LB ||
          role==e_PlayerRole_RB) continue;
      if(role==e_PlayerRole_DM && slot!=0) continue;
      if(slot==2 && AI_GetMindSet(role)<0.5f) continue;
      const Vector3 pos=q->GetPosition().Get2D();
      if((pos-origin).GetLength()>30.f) continue;
      const Vector3 base=GetAdaptedFormationPosition(q,false).Get2D();
      // Search only three nearby lane options, never move a player far
      // outside their assigned tactical region.
      for(int alt=-1;alt<=1;++alt) {
        Vector3 point=anchors[slot]+Vector3(0,alt*3.f,0);
        point.coords[0]=std::clamp(point.coords[0],-pitchHalfW+2.f,pitchHalfW-2.f);
        point.coords[1]=std::clamp(point.coords[1],-pitchHalfH+2.f,pitchHalfH-2.f);
        const Vector3 fromBase=point-base;
        const float baseDist=fromBase.GetLength();
        if(baseDist>17.f) continue;
        if((point-origin).GetLength()<5.f) continue;
        bool overlaps=false;
        for(int other=0;other<slot;++other)
          if(hzCollectiveID[other]>=0 && (point-hzCollectivePoint[other]).GetLength()<6.f)
            overlaps=true;
        if(overlaps) continue;
        const float clear=clearance(point);
        if(slot==2 && clear<2.f) continue;
        float score=(point-pos).GetLength()+0.55f*baseDist-2.0f*clear;
        if(id==oldIDs[slot] && !changed) score-=3.f;
        if(id==hzCollectivePasser && slot!=0) score-=3.5f;
        if(slot==2) score-=2.f*AI_GetMindSet(role);
        if(score<bestScore || (score==bestScore && best && id<best->GetID())) {
          best=q; bestPoint=point; bestScore=score;
        }
      }
    }
    if(best) {hzCollectiveID[slot]=best->GetID(); hzCollectivePoint[slot]=bestPoint;}
  }
}
void TeamAIController::UpdateHorizonRhythm() {''')
edit(tc,"  UpdateHorizonRhythm();\n  if (!teamHasPossession)","  UpdateHorizonRhythm();\n  UpdateHorizonCollective();\n  if (!teamHasPossession)")
edit(tc,"  horizonLastUpdate=0; horizonGainTime=0; horizonPhase=0;",r'''  horizonLastUpdate=0; horizonGainTime=0; horizonPhase=0;
  ClearHorizonCollective(); hzCollectiveChanges=0;''')
# Blend coordinated targets into the existing support force field, before
# its native offside and pitch bounds. No teleport, no overriding defense.
edit(el,"  float margin = 0.08f;\n  if (forceNoOffside)",r'''  Vector3 hzTarget(0);
  const int hzRole=team->GetController()->GetHorizonCollectiveRole(player->GetID());
  if(!makeRun && hzRole>=0 && !CastPlayer()->GetExternalController() &&
      player!=designatedPlayer &&
      team->GetController()->GetHorizonCollectiveTarget(player->GetID(),hzTarget)) {
    const Vector3 correction=hzTarget-forceFieldPosition;
    const float amount=std::min(correction.GetLength(),hzRole==2?5.f:4.f);
    const float strength=(hzRole==2?HorizonFluidRuns():HorizonFluidSupport())/100.f;
    forceFieldPosition+=correction.GetNormalized(Vector3(0))*amount*strength;
  }
  float margin = 0.08f;
  if (forceNoOffside)''')
# Encourage a useful supporting pass only if its original passing odds are
# good; existing tactical thresholds and native selection remain intact.
edit(el,"      if (progressiveCandidate || supportCandidate || recycle) {",r'''      const int hzLink=team->GetController()->GetHorizonCollectiveRole(mates.at(i)->GetID());
      const bool hzLinkCandidate=hzLink>=0 && mateSit.spaceRating>0.30f &&
        (mates.at(i)->GetPosition()-player->GetPosition()).GetLength()<26.f;
      if (progressiveCandidate || supportCandidate || recycle || hzLinkCandidate) {''')
edit(el,"        float totalRating = mateRating.tacticalDiffRating * tacticalDiffWeight +",r'''        if(hzLinkCandidate && mateRating.passRating>0.45f) {
          const float tempoNow=team->GetController()->GetHorizonTempo();
          mateRating.supportRating+=0.10f*HorizonFluidSupport()/100.f*
              (hzLink==2?tempoNow:1.f-0.4f*tempoNow);
        }
        float totalRating = mateRating.tacticalDiffRating * tacticalDiffWeight +''')
# Faster rhythm is contextual, not universal. Avoid adding a second
# automatic run when the collective plan already has a third-man option.
edit(tc,"          if (runConditionsRating >= rhythmRunThreshold) {",r'''          if (runConditionsRating >= rhythmRunThreshold &&
              !(HorizonFluidCollectiveEnabled() && team->GetID()==0 &&
                GetHorizonCollectiveID(2)>=0)) {''')
edit(m,r'    << ",\"fluid_flow_v\":1"',r'''    << ",\"fluid_collective_v\":1"
    << ",\"fluid_collective_active\":" << (HorizonFluidCollectiveEnabled()?"true":"false")
    << ",\"fluid_collective_values\":[" << HorizonFluidSupport() << ',' << HorizonFluidRuns() << ']'
    << ",\"fluid_collective_carrier\":" << GetTeam(0)->GetController()->GetHorizonCollectiveCarrier()
    << ",\"fluid_collective_passer\":" << GetTeam(0)->GetController()->GetHorizonCollectivePasser()
    << ",\"fluid_collective_ids\":[" << GetTeam(0)->GetController()->GetHorizonCollectiveID(0)
       << ',' << GetTeam(0)->GetController()->GetHorizonCollectiveID(1)
       << ',' << GetTeam(0)->GetController()->GetHorizonCollectiveID(2) << ']'
    << ",\"fluid_collective_changes\":" << GetTeam(0)->GetController()->GetHorizonCollectiveChanges()
    << ",\"fluid_flow_v\":1"''')
print("Fluid III A: bounded support triangles, pass-and-move and contextual third-man roles, native tactics retained.")


# Feel of Football I: clock selection, authoritative next switch, and
# experimental no-disk local input transport. Legacy file transport remains.
# The existing GDExtension ABI is retained; local datagrams are NOT a direct
# in-process function call. Only the private startup token authorizes packets.
edit(m,'#include <random>','#include <random>\n#include <fcntl.h>')
edit(m,"  matchDurationFactor = MatchDurationFactorFromMinutes(matchDurationMinutes);",r'''  // Embedded duration is locked before kickoff; desktop settings unchanged.
  if(std::getenv("FOOTBALL_EMBEDDED")) {
    const char* root=std::getenv("SOCCERHYPE_TRACE_DIR");
    if(root) {
      std::ifstream duration(std::string(root)+"/horizon_match_minutes.txt");
      int requested=0;
      if(duration>>requested && (requested==4 || requested==6 || requested==8))
        matchDurationMinutes=static_cast<float>(requested);
    }
  }
  matchDurationFactor = MatchDurationFactorFromMinutes(matchDurationMinutes);
  if(std::getenv("FOOTBALL_EMBEDDED") && matchDurationMinutes==4.f)
    matchDurationFactor=4.f/90.f;''')
# The live-bridge script adds <cstdlib>; <fstream> is otherwise included
# later in this file, so it must also be visible at constructor definition.
edit(m,'#include <fcntl.h>','#include <fcntl.h>\n#include <fstream>')
edit(m,'  matchDifficulty = GetConfiguration()->GetReal("match_difficulty", _default_Difficulty);',
r'''  if(std::getenv("FOOTBALL_EMBEDDED") &&
     (matchDurationMinutes==4.f || matchDurationMinutes==6.f || matchDurationMinutes==8.f))
    matchTimeScale=1.f;
  matchDifficulty = GetConfiguration()->GetReal("match_difficulty", _default_Difficulty);''')
edit(m,"          MatchDurationGameTimeFromRealMilliseconds(10.0, matchDurationMinutes, matchTimeScale);",
r'''          (std::getenv("FOOTBALL_EMBEDDED") && matchDurationMinutes==4.f)
             ? 10.0*90.0/4.0
             : MatchDurationGameTimeFromRealMilliseconds(10.0, matchDurationMinutes, matchTimeScale);''')
# One packet per native simulation tick preserves press/release ordering.
# Accept direct packets first; periodically consult legacy file when absent.
edit(m,"    if (root && now>=nextRead) {\n      nextRead=now+std::chrono::milliseconds(12);\n      std::ifstream in(std::string(root)+\"/horizon_touch.txt\");",r'''    std::string packet;
    bool fromLocal=false;
#if defined(__linux__)
    if(root && !inputTried) {
      inputTried=true;
      std::ifstream cfg(std::string(root)+"/horizon_input_endpoint.txt");
      int port=0;
      if(cfg>>port>>inputToken && port>=49152 && port<=65535 && inputToken.size()==32) {
        inputSocket=socket(AF_INET,SOCK_DGRAM,0);
        if(inputSocket>=0) {
          sockaddr_in addr{};
          addr.sin_family=AF_INET;
          addr.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
          addr.sin_port=htons(static_cast<unsigned short>(port));
          if(bind(inputSocket,reinterpret_cast<sockaddr*>(&addr),sizeof(addr))!=0) {
            close(inputSocket); inputSocket=-1;
          }
        }
      }
    }
    if(inputSocket>=0) {
      char buf[1024];
      const auto size=recv(inputSocket,buf,sizeof(buf),MSG_DONTWAIT);
      if(size>33 && size<static_cast<decltype(size)>(sizeof(buf))) {
        const std::string candidate(buf,static_cast<std::size_t>(size));
        if(candidate.compare(0,32,inputToken)==0 && candidate[32]==' ') {
          packet=candidate.substr(33); fromLocal=true;
        }
      }
    }
#endif
    if(packet.empty() && root && now>=nextRead) {
      nextRead=now+std::chrono::milliseconds(12);
      std::ifstream file(std::string(root)+"/horizon_touch.txt");
      std::getline(file,packet);
    }
    if(!packet.empty()) {
      std::istringstream in(packet);''')
edit(m,"        lastSeq=seq; mode=newMode; lastRead=now;",r'''        lastSeq=seq; mode=newMode; lastRead=now;
        inputRoute=fromLocal?1:0;
        if(fromLocal) ++inputLocalAccepted;''')
edit(m,"  long long lastSeq=-1;\n private:",r'''  long long lastSeq=-1;
  int inputRoute=0;
  unsigned long inputLocalAccepted=0;
  ~HorizonTouchHID() override {
#if defined(__linux__)
    if(inputSocket>=0) close(inputSocket);
#endif
  }
 private:
  bool inputTried=false;
  int inputSocket=-1;
  std::string inputToken;''')
# Native prediction follows exactly the frozen distance-cycle order. If
# the cycle expired, compute its initial nearest active non-keeper target.
edit(m,"    << \",\\\"team_switch_ack\\\":\" << hzSwitchSeen",r'''    << ",\"team_switch_ack\":" << hzSwitchSeen
    << ",\"feel_v\":1"
    << ",\"feel_input_route\":" << hzTouch.inputRoute
    << ",\"feel_input_local_accepted\":" << hzTouch.inputLocalAccepted
    << ",\"feel_match_minutes\":" << matchDurationMinutes
    << ",\"feel_clock_ratio\":" << 90.f/matchDurationMinutes
    << ",\"feel_next_switch\":" << ([&]() -> int {
      if(hzAppliedMode!=2 || hzControlled<0 || hzHasBall || !IsInPlay() || IsInSetPiece()) return -1;
      auto* team=GetTeam(0);
      if(!hzSwitchOrder.empty() && GetActualTime_ms()<hzSwitchUntil) {
        for(std::size_t j=0;j<hzSwitchOrder.size();++j) {
          int id=hzSwitchOrder[(hzSwitchIndex+j)%hzSwitchOrder.size()];
          auto* p=team->GetPlayer(id);
          if(p && p->IsActive() && id!=hzControlled) return id;
        }
      }
      std::vector<Player*> active; team->GetActivePlayers(active);
      const auto ball=GetBall()->Predict(0).Get2D();
      float best=1e9f; int id=-1;
      for(auto* p:active) {
        if(p->GetID()==hzControlled || p->GetFormationEntry().role==e_PlayerRole_GK) continue;
        const float d=(p->GetPosition().Get2D()-ball).GetLength();
        if(d<best || (d==best && p->GetID()<id)) {best=d; id=p->GetID();}
      }
      return id;
    })()''')
print("Feel I native: fixed simulation clock, switch preview and opt-in authenticated loopback transport.")


# Feel of Football II — Gameplay. Built on the Feel I native source.
# Default on in touch Evolution, optional final wire value; Original unchanged.
edit(m,"  int fluidCollective=1, fluidSupport=65, fluidRuns=55;",
     "  int fluidCollective=1, fluidSupport=65, fluidRuns=55;\n  int feelGameplay=1;")
edit(m,"                        fluidRuns=std::clamp(runs,0,100);",r'''                        fluidRuns=std::clamp(runs,0,100);
                        int gameplay;
                        if(in>>gameplay) feelGameplay=gameplay==1;''')
edit(rh,"bool HorizonFluidCollectiveEnabled();",r'''bool HorizonFluidCollectiveEnabled();
bool HorizonFeelGameplayEnabled();''')
edit(m,"bool HorizonFluidCollectiveEnabled() {return HorizonFluidEnabled() && hzTouch.fluidCollective;}",r'''bool HorizonFluidCollectiveEnabled() {return HorizonFluidEnabled() && hzTouch.fluidCollective;}
bool HorizonFeelGameplayEnabled() {return HorizonFluidEnabled() && hzTouch.feelGameplay;}''')
# Research findings: keep triangle roles, reduce marginal pass preference.
edit(el,"      if (progressiveCandidate || supportCandidate || recycle || hzLinkCandidate) {",
     "      if (progressiveCandidate || supportCandidate || recycle || (hzLinkCandidate && (!HorizonFeelGameplayEnabled() || mateSit.spaceRating>0.55f))) {")
edit(el,"        if(hzLinkCandidate && mateRating.passRating>0.45f) {",
     "        if(hzLinkCandidate && mateRating.passRating>(HorizonFeelGameplayEnabled()?0.70f:0.45f)) {")
edit(el,"mateRating.supportRating+=0.10f*HorizonFluidSupport()/100.f*",
     "mateRating.supportRating+=(HorizonFeelGameplayEnabled()?0.035f:0.10f)*HorizonFluidSupport()/100.f*")
edit(tc,"horizonOpportunity>0.28f+0.24f*(1.f-HorizonFluidRuns()/100.f) &&\n      tempo>0.48f",
     "horizonOpportunity>(HorizonFeelGameplayEnabled()?0.18f:0.28f)+(HorizonFeelGameplayEnabled()?0.18f:0.24f)*(1.f-HorizonFluidRuns()/100.f) &&\n      tempo>(HorizonFeelGameplayEnabled()?0.38f:0.48f)")
edit(tc,"if(baseDist>17.f) continue;","if(baseDist>((slot==2 && HorizonFeelGameplayEnabled())?21.f:17.f)) continue;")
# Dribble intelligence: alter only a legal, already selected ground
# BallControl contact. Scale the native outgoing touch relative to the
# outgoing body motion, never teleport, widen contact radius or retain ball.
edit(u,"        if (player->GetDebug() && bumpyRideBias > 0.01f)\n          printf(\"bumpyridebias (ballcontrol): %f\\n\", bumpyRideBias);",r'''        if(HorizonFeelGameplayEnabled() && CastPlayer()->GetExternalController() &&
            team->GetID()==0 && !match->IsInSetPiece() &&
            match->GetBall()->Predict(0).coords[2]<0.35f &&
            bumpyRideBias<0.65f &&
            !(currentAnim->originatingCommand.modifier & e_PlayerCommandModifier_KnockOn)) {
          const Vector3 motion=CalculateOutgoingMovement(currentAnim->positions).Get2D();
          const float speed=motion.GetLength();
          const float requested=currentAnim->originatingCommand.desiredVelocityFloat;
          const float sprint=std::clamp((requested-dribbleVelocity)/
                                       std::max(0.1f,sprintVelocity-dribbleVelocity),0.f,1.f);
          const float skill=std::clamp(CastPlayer()->GetStat("technical_ballcontrol"),0.f,1.f);
          const float proximity=CastPlayer()->GetClosestOpponentDistance();
          const float turning=1.f-std::clamp(motion.GetNormalized(spatialState.directionVec)
              .GetDotProduct(spatialState.directionVec),0.f,1.f);
          const float control=(1.f-sprint)*(0.10f+0.10f*skill+0.10f*turning);
          const Vector3 relative=touchVec.Get2D()-motion;
          Vector3 correction=-relative*control;
          // Straight, open sprint touches travel slightly farther; a close
          // defender or sharp turn does not receive artificial assistance.
          if(sprint>0.8f && speed>dribbleVelocity && proximity>3.f && turning<0.15f)
            correction+=motion.GetNormalized(spatialState.directionVec)*0.45f*sprint;
          correction.NormalizeMax(0.9f*(1.f-bumpyRideBias));
          touchVec+=correction;
        }
        if (player->GetDebug() && bumpyRideBias > 0.01f)
          printf("bumpyridebias (ballcontrol): %f\n", bumpyRideBias);''')
# Human steering: avoid artificial instant reversal at full sprint.
# A turn trades speed for agility before native animation selection; no
# change to joystick aim used by pass/shot, no new movement smoothing lag.
edit(hc,"    assert(rawInputDirection.GetLength() > 0.001f);",r'''    if(HorizonFeelGameplayEnabled() && hid->GetIdentifier()=="horizon-touch" &&
        match->IsInPlay() && !match->IsInSetPiece() && CastPlayer()->HasPossession() &&
        player->GetFloatVelocity()>dribbleVelocity) {
      const float alignment=player->GetMovement().Get2D().GetNormalized(player->GetDirectionVec())
          .GetDotProduct(rawInputDirection.GetNormalized(player->GetDirectionVec()));
      const float sharp=std::clamp((0.65f-alignment)/1.65f,0.f,1.f);
      if(sharp>0.f) {
        const float agile=std::clamp(CastPlayer()->GetStat("technical_dribble"),0.f,1.f);
        const float turnCap=dribbleVelocity+(runSpeed-dribbleVelocity)*
             (1.f-sharp*(0.55f-0.20f*agile));
        rawInputVelocityFloat=std::min(rawInputVelocityFloat,turnCap);
      }
    }
    assert(rawInputDirection.GetLength() > 0.001f);''')
# AI defensive commitment: allow actual tackle animation and recovery to
# finish; avoid repeated speculative pokes when the carrier shields the ball.
# Human tackle, loose balls and goal-mouth emergencies stay on native policy.
pc="src/onthepitch/player/controller/playercontroller.cpp"
ph="src/onthepitch/player/controller/playercontroller.hpp"
edit(pc,'#include "playercontroller.hpp"','#include "playercontroller.hpp"\n#include "../../horizon_rhythm.hpp"\n#include <algorithm>')
edit(ph,"  bool hasBestChanceOfPossession;","  bool hasBestChanceOfPossession;\n  unsigned long hzLastCommittedTackle=0;")
edit(pc,"void PlayerController::_InterfereCommand(PlayerCommandQueue& commandQueue, bool byAnyMeans) {",r'''void PlayerController::_InterfereCommand(PlayerCommandQueue& commandQueue, bool byAnyMeans) {
  if(HorizonFeelGameplayEnabled() && !CastPlayer()->GetExternalController() &&
      !byAnyMeans && match->IsInPlay() && !match->IsInSetPiece() &&
      CastPlayer()->GetFormationEntry().role!=e_PlayerRole_GK) {
    const auto now=match->GetActualTime_ms();
    if(hzLastCommittedTackle>now) hzLastCommittedTackle=0;
    const auto fn=CastPlayer()->GetCurrentFunctionType();
    if(fn==e_FunctionType_Interfere || fn==e_FunctionType_Sliding)
      hzLastCommittedTackle=now;
    auto* carrier=oppTeam->GetDesignatedTeamPossessionPlayer();
    if(carrier && carrier->HasUniquePossession() &&
        carrier->GetPosition().coords[0]*team->GetSide()<32.f) {
      const Vector3 pos=player->GetPosition().Get2D();
      const Vector3 ball=match->GetBall()->Predict(100).Get2D();
      const Vector3 toBall=ball-pos;
      const Vector3 toCarrier=carrier->GetPosition().Get2D()-pos;
      const float reach=toBall.GetLength();
      const float alignment=player->GetDirectionVec().GetDotProduct(
          toBall.GetNormalized(player->GetDirectionVec()));
      const float skill=std::clamp(CastPlayer()->GetStat("technical_standingtackle"),0.f,1.f);
      const bool exposed=reach<1.05f && reach+0.12f<toCarrier.GetLength();
      // Do not prevent an ongoing legal contact or punish a clearly exposed ball.
      if(!exposed && !CastPlayer()->TouchPending() &&
          ((hzLastCommittedTackle>0 && now-hzLastCommittedTackle<static_cast<unsigned long>(240.f-100.f*skill)) ||
           (reach>1.35f && alignment<0.45f) ||
           (reach>1.6f && CouldWinABallDuelLikeliness()<0.45f))) return;
    }
  }''')
# Shoulder battles: reduce native side-snapping only during legal close
# parallel running, while retaining separation, tackling and foul checks.
edit(m,"      // make players snap to the side of opponents (rather, just a bit in front of them too)",r'''      float hzShoulderSnap=0.3f;
      if(HorizonFeelGameplayEnabled() && IsInPlay() && !IsInSetPiece() &&
          p1->GetTeamID()!=p2->GetTeamID() &&
          !p1->TouchPending() && !p2->TouchPending() &&
          p1movement.GetLength()>1.5f && p2movement.GetLength()>1.5f &&
          p1movement.GetNormalized().GetDotProduct(p2movement.GetNormalized())>0.65f)
        hzShoulderSnap=0.13f;
      // make players snap to the side of opponents (rather, just a bit in front of them too)''')
edit(m,'(p2side - p1pos).GetNormalizedMax(0.01f) * p1->GetStat("physical_balance") * 0.3f;',
       '(p2side - p1pos).GetNormalizedMax(0.01f) * p1->GetStat("physical_balance") * hzShoulderSnap;')
edit(m,'(p1side - p2pos).GetNormalizedMax(0.01f) * p2->GetStat("physical_balance") * 0.3f;',
       '(p1side - p2pos).GetNormalizedMax(0.01f) * p2->GetStat("physical_balance") * hzShoulderSnap;')
# Attacking quality: don't let a routine pass always outrank a high-quality
# close shot. Preserve panic clearance priority and existing shot odds.
edit(el,"  if (bestMateRating.player != 0) {\n    _AddPass(commandQueue, bestMateRating.player, bestMateRating.passType);\n  }",r'''  const auto hzAttackStart=commandQueue.size();
  if (bestMateRating.player != 0) {
    _AddPass(commandQueue, bestMateRating.player, bestMateRating.passType);
  }''')
edit(el,"    if (odds + random(0.0f, 0.28f) > shotThreshold) {",r'''    const float hzGoalGap=(Vector3(pitchHalfW*-team->GetSide(),0,0)-player->GetPosition()).GetLength();
    const bool hzGoodShot=HorizonFeelGameplayEnabled() && match->IsInPlay() && !match->IsInSetPiece() &&
      hzGoalGap<19.f && std::abs(player->GetPosition().coords[1])<13.f &&
      odds>0.57f && (bestMateRating.player==nullptr || odds+0.12f>bestMateRating.passRating);
    if (hzGoodShot || odds + random(0.0f, 0.28f) > shotThreshold) {''')
edit(el,"      commandQueue.push_back(command);\n    }\n  }\n\n  e_Velocity enumVelocity",r'''      if(hzGoodShot) commandQueue.insert(commandQueue.begin()+hzAttackStart,command);
      else commandQueue.push_back(command);
    }
  }

  e_Velocity enumVelocity''')
edit(m,r'    << ",\"feel_v\":1"',r'''    << ",\"feel_v\":1"
    << ",\"feel_gameplay_v\":1"
    << ",\"feel_gameplay_active\":" << (HorizonFeelGameplayEnabled()?"true":"false")''')
print("Feel II Gameplay: safe contact dribbling, directional speed tradeoff, tackle recovery, shoulder duels, collective calibration and quality shot priority.")


# Attacking Intelligence & Match Balance — candidate A.
# Production defaults on with Feel II, disabled by optional final wire field.
# Both teams use the same policy; do not alter human actions or contact rules.
edit(m,"  int feelGameplay=1;","  int feelGameplay=1, attackBalance=1;")
edit(m,"                        if(in>>gameplay) feelGameplay=gameplay==1;",r'''                        if(in>>gameplay) {
                          feelGameplay=gameplay==1;
                          int attack;
                          if(in>>attack) attackBalance=attack==1;
                        }''')
edit(rh,"bool HorizonFeelGameplayEnabled();","bool HorizonFeelGameplayEnabled();\nbool HorizonAttackBalanceEnabled();")
edit(m,"bool HorizonFeelGameplayEnabled() {return HorizonFluidEnabled() && hzTouch.feelGameplay;}",r'''bool HorizonFeelGameplayEnabled() {return HorizonFluidEnabled() && hzTouch.feelGameplay;}
bool HorizonAttackBalanceEnabled() {return HorizonFeelGameplayEnabled() && hzTouch.attackBalance;}''')
# Small shared instrumentation: count requests, selection, and quality gates.
Path("src/onthepitch/horizon_attack.hpp").write_text(r'''#pragma once
#include <atomic>
#include "horizon_rhythm.hpp"
namespace HorizonAttack {
enum Metric { Decisions, CarryChosen, PassChosen, ShotZone, ShotRequested,
              ShotAttempted, ShotSelected, RunOrders, Count };
inline std::atomic<unsigned long> counts[2][Count]{};
inline void note(int team,Metric metric) {
  if(team>=0 && team<2) counts[team][metric].fetch_add(1,std::memory_order_relaxed);
}
}
''')
edit(el,'#include "../../horizon_movement.hpp"','#include "../../horizon_movement.hpp"\n#include "../../horizon_attack.hpp"')
edit(m,'#include "horizon_movement.hpp"','#include "horizon_movement.hpp"\n#include "horizon_attack.hpp"')
edit(tc,'#include "horizon_tactics.hpp"','#include "horizon_tactics.hpp"\n#include "horizon_attack.hpp"')
edit(u,'#include "../../horizon_rhythm.hpp"','#include "../../horizon_rhythm.hpp"\n#include "../../horizon_attack.hpp"')
# Compare a short progressive carry corridor to the best pass. The corridor
# is evaluated using the existing delayed mental image, not future knowledge.
edit(el,"  // DECIDE WHAT TO DO",r'''  const bool hzAttack=HorizonAttackBalanceEnabled() && match->IsInPlay() &&
    !match->IsInSetPiece() && CastPlayer()->GetFormationEntry().role!=e_PlayerRole_GK &&
    !CastPlayer()->GetExternalController() && CastPlayer()->HasUniquePossession();
  const float hzSign=-team->GetSide();
  const Vector3 hzOrigin=player->GetPosition().Get2D();
  const float hzGoalDistance=(Vector3(hzSign*pitchHalfW,0,0)-hzOrigin).GetLength();
  Vector3 hzCarryDirection(0);
  float hzCarryScore=0.f;
  if(hzAttack) {
    HorizonAttack::note(team->GetID(),HorizonAttack::Decisions);
    // Finite set of forward and diagonal routes; avoid touchline and endline.
    for(float angle : {0.f,-0.38f,0.38f,-0.76f,0.76f}) {
      const Vector3 dir=Vector3(hzSign,0,0).GetRotated2D(angle);
      const float length=std::min(5.5f,std::max(0.f,pitchHalfW-2.f-hzSign*hzOrigin.coords[0]));
      if(length<2.5f) continue;
      const Vector3 target=hzOrigin+dir*length;
      if(std::abs(target.coords[1])>pitchHalfH-2.f) continue;
      float clear=8.f;
      for(const auto& opp:opponentPlayerImages) {
        const Vector3 p=opp.position.Get2D()+opp.movement.Get2D()*0.25f;
        const float along=(p-hzOrigin).GetDotProduct(dir);
        if(along<-0.75f || along>length+1.5f) continue;
        const float t=std::clamp(along,0.f,length);
        clear=std::min(clear,(p-hzOrigin-dir*t).GetLength());
      }
      const float alignment=std::clamp(player->GetDirectionVec().GetDotProduct(dir),-1.f,1.f);
      const float score=0.72f*std::clamp((clear-1.4f)/2.6f,0.f,1.f)
                        +0.18f*dir.coords[0]*hzSign+0.10f*(alignment*0.5f+0.5f);
      if(clear>2.25f && score>hzCarryScore) {hzCarryScore=score;hzCarryDirection=dir;}
    }
  }

  // DECIDE WHAT TO DO''')
# Forbid speculative offside recipients in open play, except when behind
# ball or in own half. Referee remains authoritative at the actual contact.
edit(el,"      const TacticalPlayerSituation& mateSit = mates.at(i)->GetTacticalSituation();",r'''      if(hzAttack) {
        const float mateX=mates.at(i)->GetPosition().coords[0]*hzSign;
        if(mateX>0.f && mateX>match->GetBall()->Predict(0).coords[0]*hzSign+0.25f) {
          float first=-pitchHalfW,second=-pitchHalfW;
          for(const auto& opp:opponentPlayerImages) {
            const float x=opp.position.coords[0]*hzSign;
            if(x>first) {second=first;first=x;}
            else if(x>second) second=x;
          }
          if(opponentPlayerImages.size()>=2 && mateX>second+0.45f) continue;
        }
      }
      const TacticalPlayerSituation& mateSit = mates.at(i)->GetTacticalSituation();''')
# The safe pass choice should consider the gain in metres and receiving
# space, rather than reward repeated lateral passes merely for possession.
edit(el,"        totalRating /= totalWeight2;",r'''        totalRating /= totalWeight2;
        if(hzAttack) {
          const float forwardGain=std::clamp(advance/22.f,-0.5f,1.f);
          totalRating+=0.11f*forwardGain*mateRating.passRating;
          if(advance<2.f && hzCarryScore>0.66f && pressure<0.35f)
            totalRating-=0.10f;
          if(mateRating.passRating<0.32f && pressure<0.55f) totalRating-=0.14f;
        }''')
edit(el,"  const auto hzAttackStart=commandQueue.size();",r'''  // Retain a clearly superior forward release and all emergency clearances.
  const bool hzCarry=hzAttack && hzCarryScore>0.72f &&
      CastPlayer()->GetClosestOpponentDistance()>2.3f &&
      CastPlayer()->GetPossessionDuration_ms()<2800 && hzGoalDistance>10.f &&
      (bestMateRating.player==nullptr ||
       (bestMateRating.player->GetPosition()-hzOrigin).coords[0]*hzSign<7.f ||
       bestMateRating.passRating<0.58f);
  const auto hzAttackStart=commandQueue.size();
  if(hzAttack) {
    if(hzCarry) HorizonAttack::note(team->GetID(),HorizonAttack::CarryChosen);
    else if(bestMateRating.player) HorizonAttack::note(team->GetID(),HorizonAttack::PassChosen);
  }''')
edit(el,"  if (bestMateRating.player != 0) {\n    _AddPass(commandQueue, bestMateRating.player, bestMateRating.passType);\n  }",
     "  if (bestMateRating.player != 0 && !hzCarry) {\n    _AddPass(commandQueue, bestMateRating.player, bestMateRating.passType);\n  }")
# Existing shot odds include the keeper and sum danger across all opponents.
# Separate outfield shot-lane blockage from keeper positioning, while still
# considering the keeper for the choice. Actual keeper/save physics untouched.
edit(el,"  if (idealShotPosFactor > 0.1f) {",r'''  const bool hzShotZone=hzAttack && hzGoalDistance<25.f &&
      hzSign*hzOrigin.coords[0]>pitchHalfW-25.f && std::abs(hzOrigin.coords[1])<18.f;
  if(hzShotZone) HorizonAttack::note(team->GetID(),HorizonAttack::ShotZone);
  if (idealShotPosFactor > 0.1f || hzShotZone) {''')
edit(el,"    odds = std::pow(odds, 0.5f);",r'''    odds = std::pow(odds, 0.5f);
    float hzShotQuality=0.f;
    if(hzShotZone) {
      // Compare three legal goal-mouth targets. Outfield block clearance,
      // shooting distance, body alignment, pressure and keeper coverage.
      for(float targetY : {-2.75f,0.f,2.75f}) {
        const Vector3 target(hzSign*pitchHalfW,targetY,0);
        const Vector3 delta=target-hzOrigin;
        const float length=delta.GetLength();
        if(length<0.5f) continue;
        const Vector3 dir=delta/length;
        float clear=4.f,keeperGap=2.f;
        for(const auto& opp:opponentPlayerImages) {
          const Vector3 pos=opp.position.Get2D()+opp.movement.Get2D()*0.12f;
          const float along=(pos-hzOrigin).GetDotProduct(dir);
          if(along<0.f || along>length+0.3f) continue;
          const float lateral=(pos-hzOrigin-dir*along).GetLength();
          if(opp.formationEntry.role==e_PlayerRole_GK) keeperGap=std::min(keeperGap,lateral);
          else clear=std::min(clear,lateral-0.025f*along);
        }
        const float facing=std::clamp(player->GetDirectionVec().GetDotProduct(dir),-1.f,1.f);
        const float pressureGap=CastPlayer()->GetClosestOpponentDistance();
        const float quality=0.44f*std::clamp((clear-0.4f)/1.8f,0.f,1.f)
          +0.20f*std::clamp((25.f-length)/18.f,0.f,1.f)
          +0.12f*(facing*0.5f+0.5f)
          +0.14f*std::clamp((pressureGap-0.6f)/2.5f,0.f,1.f)
          +0.10f*std::clamp(keeperGap/2.f,0.f,1.f);
        if(clear>0.55f && facing>-0.45f && quality>hzShotQuality) {
          hzShotQuality=quality;
          y=targetY;
        }
      }
    }''')
edit(el,"    if (hzGoodShot || odds + random(0.0f, 0.28f) > shotThreshold) {",r'''    const bool hzQualityFinish=hzShotZone && hzShotQuality>0.55f &&
      (hzGoalDistance<17.f || hzShotQuality>0.68f) &&
      (bestMateRating.player==nullptr || hzShotQuality+0.20f>bestMateRating.passRating ||
       hzGoalDistance<11.f);
    if (hzQualityFinish || hzGoodShot || odds + random(0.0f, 0.28f) > shotThreshold) {
      if(HorizonAttackBalanceEnabled()) HorizonAttack::note(team->GetID(),HorizonAttack::ShotRequested);''')
edit(el,"      if(hzGoodShot) commandQueue.insert(commandQueue.begin()+hzAttackStart,command);",
     "      if(hzQualityFinish || hzGoodShot) commandQueue.insert(commandQueue.begin()+hzAttackStart,command);")
edit(el,"  AI_GetBestDribbleMovement(match, player->GetID(), _mentalImage, rawInputDirection,\n                            rawInputVelocityFloat, team->GetTeamData()->GetTactics());",r'''  AI_GetBestDribbleMovement(match, player->GetID(), _mentalImage, rawInputDirection,
                            rawInputVelocityFloat, team->GetTeamData()->GetTactics());
  if(hzCarry) {
    rawInputDirection=hzCarryDirection;
    rawInputVelocityFloat=hzCarryScore>0.87f?sprintVelocity:dribbleVelocity;
  }''')
# Native runs: relax the density-only trigger only when the carrier has
# stable possession and a meaningful forward lane. Do not start a second
# simultaneous run. Preserve offside clamp and role selection.
edit(tc,"          if (runConditionsRating >= rhythmRunThreshold &&",r'''          if(HorizonAttackBalanceEnabled() && match->IsInPlay() && !match->IsInSetPiece() &&
             possPlayer->HasUniquePossession() && runner!=possPlayer &&
             !runner->GetExternalController() && distance<30.f &&
             horizonOpportunity>0.20f && !runner->HasPossession()) {
            const float lead=(runner->GetPosition()-possPlayer->GetPosition()).coords[0]*-team->GetSide();
            if(lead>-4.f && lead<22.f && oppDensityRating>0.12f)
              rhythmRunThreshold*=0.72f;
          }
          if (runConditionsRating >= rhythmRunThreshold &&''')
edit(tc,"            ApplyAttackingRun(runner);",r'''            ApplyAttackingRun(runner);
            if(HorizonAttackBalanceEnabled()) HorizonAttack::note(team->GetID(),HorizonAttack::RunOrders);''')
# Preserve run intent through the ordinary motion policy, which could
# otherwise downscale a collective third-man run as a calm reposition.
edit(el,"  const bool assignedRun=tc->GetAttackingRunPlayer()==player && tc->GetEndApplyAttackingRun_ms()>now;",r'''  const bool assignedRun=(tc->GetAttackingRunPlayer()==player && tc->GetEndApplyAttackingRun_ms()>now) ||
      (HorizonAttackBalanceEnabled() && tc->GetHorizonCollectiveRole(player->GetID())==2);''')
# Off-ball support: increase existing final-third runner correction
# only for that role; existing native no-offside boundary still applies.
edit(el,"    const float amount=std::min(correction.GetLength(),hzRole==2?5.f:4.f);",
     "    const float amount=std::min(correction.GetLength(),hzRole==2?(HorizonAttackBalanceEnabled()?8.f:5.f):4.f);")
# Track actual shot animation requests / selections, not only AI intentions.
# The existing Flow selection path is unchanged.
edit(u,"      const bool hzTimed=hzHuman && hzIsAttack(command.desiredFunctionType);",r'''      const bool hzObserveShot=HorizonAttackBalanceEnabled() &&
        !CastPlayer()->GetExternalController() && command.desiredFunctionType==e_FunctionType_Shot &&
        match->IsInPlay() && !match->IsInSetPiece();
      if(hzObserveShot) HorizonAttack::note(team->GetID(),HorizonAttack::ShotAttempted);
      const bool hzTimed=hzHuman && hzIsAttack(command.desiredFunctionType);''')
edit(u,"      } else found = SelectAnim(command, interruptAnim, preferPassAndShot);",
     "      } else found = SelectAnim(command, interruptAnim, preferPassAndShot);\n      if(hzObserveShot && found) HorizonAttack::note(team->GetID(),HorizonAttack::ShotSelected);")
# Compact-game fatigue: keep relative stamina and sprint cost, reduce
# total drain, only in short embedded matches. No career Energy change.
pl="src/onthepitch/player/player.cpp"
edit(pl,'#include "../gameplaytuning.hpp"','#include "../gameplaytuning.hpp"\n#include "../horizon_rhythm.hpp"')
edit(pl,"    fatigueFactorInv -= distance * 0.00003f * (2.0f - GetStaminaStat()) * fatigueWorkload *",
     r'''    const float hzCompactLoad=HorizonAttackBalanceEnabled() &&
        match->GetMatchDurationFactor()<=8.01f/90.f?0.58f:1.f;
    fatigueFactorInv -= distance * 0.00003f * (2.0f - GetStaminaStat()) * fatigueWorkload * hzCompactLoad *''')
edit(m,r'    << ",\"feel_gameplay_v\":1"',r'''    << ",\"attack_balance_v\":1"
    << ",\"attack_balance_active\":" << (HorizonAttackBalanceEnabled()?"true":"false")
    << ",\"attack_metrics\":" << ([&]() {
      std::ostringstream metrics; metrics << '[';
      for(int t=0;t<2;++t) {
        if(t) metrics << ',';
        metrics << '[';
        for(int k=0;k<HorizonAttack::Count;++k) {
          if(k) metrics << ',';
          metrics << HorizonAttack::counts[t][k].load(std::memory_order_relaxed);
        }
        metrics << ']';
      }
      metrics << ']'; return metrics.str();
    })()
    << ",\"feel_gameplay_v\":1"''')
print("Attacking Intelligence A: carry vs pass, shot quality and animation counters, purposeful runs, compact fatigue.")


# Shooting Freedom A: normal shot selection first; bounded alternative
# body transition only on controlled ground-ball opportunities.
# Never bypass native height/contact checks, retainer or special states.
Path("src/onthepitch/horizon_shooting.hpp").write_text(r'''#pragma once
#include <atomic>
#include "horizon_rhythm.hpp"
namespace HorizonShooting {
enum Metric { Calls, EmptyCrude, NormalContactFail, FallbackTry,
              FallbackSelected, CloseTouchCandidates, Selected, Count };
inline std::atomic<unsigned long> counts[2][Count]{};
inline void note(int t,Metric k) {
  if(t>=0 && t<2) counts[t][k].fetch_add(1,std::memory_order_relaxed);
}
}
''')
edit(u,'#include "../../horizon_attack.hpp"','#include "../../horizon_attack.hpp"\n#include "../../horizon_shooting.hpp"')
edit(m,'#include "horizon_attack.hpp"','#include "horizon_attack.hpp"\n#include "horizon_shooting.hpp"')
edit(m,"  int feelGameplay=1, attackBalance=1;","  int feelGameplay=1, attackBalance=1, shootingFreedom=1;")
edit(m,"                          if(in>>attack) attackBalance=attack==1;",r'''                          if(in>>attack) {
                            attackBalance=attack==1;
                            int shooting;
                            if(in>>shooting) shootingFreedom=shooting==1;
                          }''')
edit(rh,"bool HorizonAttackBalanceEnabled();","bool HorizonAttackBalanceEnabled();\nbool HorizonShootingFreedomEnabled();")
edit(m,"bool HorizonAttackBalanceEnabled() {return HorizonFeelGameplayEnabled() && hzTouch.attackBalance;}",r'''bool HorizonAttackBalanceEnabled() {return HorizonFeelGameplayEnabled() && hzTouch.attackBalance;}
bool HorizonShootingFreedomEnabled() {return HorizonAttackBalanceEnabled() && hzTouch.shootingFreedom;}''')
edit(u,"  assert(command.desiredDirection.coords[2] == 0.0f);\n\n  // optimizations",r'''  assert(command.desiredDirection.coords[2] == 0.0f);
  const bool hzShotObserved=HorizonAttackBalanceEnabled() &&
    command.desiredFunctionType==e_FunctionType_Shot && match->IsInPlay() &&
    !match->IsInSetPiece();
  if(hzShotObserved) HorizonShooting::note(team->GetID(),HorizonShooting::Calls);
  const Vector3 hzBallNow=match->GetBall()->Predict(0);
  const bool hzShotFreedom=hzShotObserved && HorizonShootingFreedomEnabled() &&
    CastPlayer()->HasUniquePossession() && match->GetBallRetainer()==nullptr &&
    currentAnim->anim->GetVariable("incoming_special_state").empty() &&
    currentAnim->anim->GetVariable("outgoing_special_state").empty() &&
    hzBallNow.coords[2]<0.40f &&
    (hzBallNow.Get2D()-player->GetPosition().Get2D()).GetLength()<1.45f;
  bool hzRelaxedQuery=false;

  // optimizations''')
edit(u,"  anims->CrudeSelection(dataSet, query);\n  // if (command.desiredFunctionType == e_FunctionType_Special)",r'''  anims->CrudeSelection(dataSet, query);
  if(hzShotObserved && dataSet.empty())
    HorizonShooting::note(team->GetID(),HorizonShooting::EmptyCrude);
  if(hzShotFreedom && dataSet.empty()) {
    // Keep function, incoming velocity, outgoing shot direction,
    // special/retain state, last-ditch and all contact requirements.
    query.incomingBodyDirection_ForceLinearity=false;
    anims->CrudeSelection(dataSet,query);
    hzRelaxedQuery=true;
    HorizonShooting::note(team->GetID(),HorizonShooting::FallbackTry);
  }
  // if (command.desiredFunctionType == e_FunctionType_Special)''')
# If the ordinary shortlist had no legal contact, try the newly admitted
# body-transition candidates only. Same physical solver and shot aim.
edit(u,"  // check if we really want to requeue; if the anim we dug up is actually better than the current",r'''  if(hzShotObserved && selectedAnimID==-1 && !hzRelaxedQuery)
    HorizonShooting::note(team->GetID(),HorizonShooting::NormalContactFail);
  if(hzShotFreedom && selectedAnimID==-1 && !hzRelaxedQuery) {
    query.incomingBodyDirection_ForceLinearity=false;
    DataSet alternatives;
    anims->CrudeSelection(alternatives,query);
    DataSet extra;
    for(int id:alternatives) {
      if(std::find(dataSet.begin(),dataSet.end(),id)==dataSet.end()) extra.push_back(id);
    }
    if(!extra.empty()) {
      hzRelaxedQuery=true;
      HorizonShooting::note(team->GetID(),HorizonShooting::FallbackTry);
      SetIncomingBodyDirectionSimilarityPredicate(spatialState.relBodyDirectionVec);
#ifdef dataSetSortable
      extra.sort([this](int a,int b){return CompareIncomingBodyDirectionSimilarity(a,b);});
#else
      std::stable_sort(extra.begin(),extra.end(),
        [this](int a,int b){return CompareIncomingBodyDirectionSimilarity(a,b);});
#endif
      SetIncomingVelocitySimilarityPredicate(spatialState.enumVelocity);
#ifdef dataSetSortable
      extra.sort([this](int a,int b){return CompareIncomingVelocitySimilarity(a,b);});
#else
      std::stable_sort(extra.begin(),extra.end(),
        [this](int a,int b){return CompareIncomingVelocitySimilarity(a,b);});
#endif
      selectedAnimID=GetBestCheatableAnimID(extra,command.useDesiredMovement,
          command.desiredDirection,command.desiredVelocityFloat,command.useDesiredLookAt,
          desiredBodyDirectionRel,positions_tmp,touchFrame_tmp,radiusOffset_tmp,touchPos_tmp,
          fullActionSmuggle_tmp,actionSmuggle_tmp,rotationSmuggle_tmp,GetHasteFactor(false),
          localInterruptAnim);
    }
  }

  // check if we really want to requeue; if the anim we dug up is actually better than the current''')
# Count committed selection after the normal requeue gate.
edit(u,"  // make it so\n\n  if (selectedAnimID != -1) {",r'''  // make it so

  if (selectedAnimID != -1) {
    if(hzShotObserved) HorizonShooting::note(team->GetID(),HorizonShooting::Selected);
    if(hzRelaxedQuery) HorizonShooting::note(team->GetID(),HorizonShooting::FallbackSelected);''')
# Recent *controlled* touches should not suppress a subsequent ground
# strike as severely as a loose kick. The floor is bounded by the actual
# predicted foot-ball displacement; no new reach, height, or teleport.
edit(u,"          radiusFactor *= factor;\n          radiusCheatOffset *= factor;",r'''          if(HorizonShootingFreedomEnabled() && functionType==e_FunctionType_Shot &&
              match->IsInPlay() && !match->IsInSetPiece() &&
              CastPlayer()->HasUniquePossession() && match->GetBallRetainer()==nullptr &&
              CastPlayer()->GetLastTouchType()!=e_TouchType_Intentional_Kicked &&
              ballPos.coords[2]<0.40f && ballDistanceZ<0.15f &&
              (ballPos.Get2D()-bodyPos).GetLength()<1.25f &&
              actionSmuggleVec2D.GetLength()<0.45f && factor<0.52f) {
            factor=0.52f;
            HorizonShooting::note(team->GetID(),HorizonShooting::CloseTouchCandidates);
          }
          radiusFactor *= factor;
          radiusCheatOffset *= factor;''')
edit(m,r'    << ",\"attack_balance_v\":1"',r'''    << ",\"shooting_freedom_v\":1"
    << ",\"shooting_freedom_active\":" << (HorizonShootingFreedomEnabled()?"true":"false")
    << ",\"shooting_metrics\":" << ([&]() {
      std::ostringstream metrics; metrics << '[';
      for(int t=0;t<2;++t) {
        if(t) metrics << ',';
        metrics << '[';
        for(int k=0;k<HorizonShooting::Count;++k) {
          if(k) metrics << ',';
          metrics << HorizonShooting::counts[t][k].load(std::memory_order_relaxed);
        }
        metrics << ']';
      }
      metrics << ']';return metrics.str();
    })()
    << ",\"attack_balance_v\":1"''')
print("Shooting Freedom A: bounded alternative body transitions, close controlled touch tolerance and rejection-stage counters.")
