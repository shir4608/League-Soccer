#!/usr/bin/env python3
"""Evolution 1: opt-in contextual rhythm and charged shots, no animation changes.
Run after the 1.0.97 touch/isolation preparation and before high-frequency pose edits.
"""
from pathlib import Path
def edit(path,old,new):
    p=Path(path); s=p.read_text()
    assert s.count(old)==1,(path,old[:150],s.count(old))
    p.write_text(s.replace(old,new,1))

# A small, testable policy; no time-based scripted attacks or simulation speed changes.
header=r'''#pragma once
#include <algorithm>
#include <cmath>
bool HorizonEvolutionEnabled();
namespace HorizonRhythm {
inline float unit(float x) { return std::clamp(x,0.f,1.f); }
inline float opportunity(float advance,float distance,float clearance,float receiverSpace) {
  return unit((advance-4.f)/15.f) * unit((45.f-distance)/20.f) *
         unit((clearance-0.8f)/3.f) * (0.35f+0.65f*unit(receiverSpace));
}
inline float target(float lane,float transition,float pressure) {
  return std::clamp(0.26f+0.66f*unit(lane)+0.18f*unit(transition)*unit(lane)+
                    0.10f*unit(pressure),0.25f,1.f);
}
inline float smooth(float current,float desired) {
  return current+(desired-current)*(desired>current?0.38f:0.20f);
}
inline float charge(int ms) { return unit((ms-45.f)/655.f); }
inline float shotPower(float c) { return 0.12f+0.88f*std::pow(unit(c),0.85f); }
inline float launchPower(float p) { return 12.f+34.f*unit(p); }
inline float launchHeight(float p,float goalDistance) {
  return 0.045f+0.125f*unit(p)+0.055f*unit((goalDistance-10.f)/22.f);
}
}
'''
Path("src/onthepitch/horizon_rhythm.hpp").write_text(header)

# Optional sixth token on existing touch file: 0=original, 1=evolution.
# Defaults to original until the matching client explicitly opts in.
m="src/onthepitch/match.cpp"
edit(m,'#include "../hid/ihidevice.hpp"','#include "../hid/ihidevice.hpp"\n#include "horizon_rhythm.hpp"')
edit(m,"lastSeq=seq; mode=newMode; lastRead=now;",
     """lastSeq=seq; mode=newMode; lastRead=now;
        int evo=0; if(in>>evo) evolution=(evo==1); else evolution=false;""")
edit(m,"  int mode=0;\n  long long lastSeq=-1;","  int mode=0;\n  bool evolution=false;\n  long long lastSeq=-1;")
edit(m,"void Match::Process() {\n  HorizonTouchTick(this);",
     """bool HorizonEvolutionEnabled() { return hzTouch.evolution && std::getenv("FOOTBALL_EMBEDDED"); }
void Match::Process() {
  HorizonTouchTick(this);""")
# Per-team tactical state, stable through passes, updated only every 200ms.
th="src/onthepitch/teamAIcontroller.hpp"
edit(th,"  void CalculateSituation();","""  void CalculateSituation();
  float GetHorizonTempo() const { return horizonTempo; }
  float GetHorizonOpportunity() const { return horizonOpportunity; }
  bool HasHorizonRhythmPossession() const { return horizonPossession; }
  int GetHorizonPhase() const { return horizonPhase; }
  void UpdateHorizonRhythm();""")
edit(th,"  bool prevTeamHasPossession;","""  bool prevTeamHasPossession;
  float horizonTempo=0.5f;
  float horizonOpportunity=0.f;
  bool horizonPossession=false;
  unsigned long horizonLastUpdate=0, horizonGainTime=0;
  int horizonPhase=0;""")
tc="src/onthepitch/teamAIcontroller.cpp"
edit(tc,'#include "aitactics.hpp"','#include "aitactics.hpp"\n#include "horizon_rhythm.hpp"')
edit(tc,"void TeamAIController::Process() {",r'''void TeamAIController::UpdateHorizonRhythm() {
  if(!HorizonEvolutionEnabled()) {
    horizonTempo=0.5f; horizonOpportunity=0.f; horizonPossession=false;
    horizonLastUpdate=0; horizonPhase=0; return;
  }
  const auto now=match->GetActualTime_ms();
  if(horizonLastUpdate && now>=horizonLastUpdate && now-horizonLastUpdate<200) return;
  if(horizonLastUpdate && (now<horizonLastUpdate || now-horizonLastUpdate>1500))
    horizonPossession=false;
  horizonLastUpdate=now;
  const bool ours=teamHasUniquePossession ||
    (teamHasBestPossession && (teamHasPossession || teamPossessionAmount>1.08f)) ||
    (horizonPossession && !oppTeamHasUniquePossession && teamPossessionAmount>0.93f);
  if(ours && !horizonPossession) horizonGainTime=now;
  horizonPossession=ours;
  horizonOpportunity=0.f;
  auto* carrier=team->GetDesignatedTeamPossessionPlayer();
  if(!ours || !carrier || !carrier->IsActive()) {
    horizonTempo=HorizonRhythm::smooth(horizonTempo,0.66f); horizonPhase=0; return;
  }
  std::vector<Player*> mates, opponents;
  team->GetActivePlayers(mates);
  match->GetActiveTeamPlayers(abs(team->GetID()-1),opponents);
  const Vector3 origin=carrier->GetPosition();
  const float side=static_cast<float>(-team->GetSide());
  for(auto* mate:mates) {
    if(mate==carrier || mate->GetFormationEntry().role==e_PlayerRole_GK) continue;
    const Vector3 future=mate->GetPosition()+mate->GetMovement()*0.35f;
    const float dx=future.coords[0]-origin.coords[0],dy=future.coords[1]-origin.coords[1];
    const float dist=std::sqrt(dx*dx+dy*dy), advance=dx*side;
    if(dist<5.f || dist>45.f || advance<5.f) continue;
    float clearance=12.f;
    for(auto* opp:opponents) {
      const auto pos=opp->GetPosition()+opp->GetMovement()*0.15f;
      const float px=pos.coords[0]-origin.coords[0],py=pos.coords[1]-origin.coords[1];
      const float t=std::clamp((px*dx+py*dy)/(dist*dist),0.08f,1.f);
      const float ex=px-t*dx,ey=py-t*dy;
      clearance=std::min(clearance,std::sqrt(ex*ex+ey*ey));
    }
    horizonOpportunity=std::max(horizonOpportunity,HorizonRhythm::opportunity(
      advance,dist,clearance,mate->GetTacticalSituation().spaceRating));
  }
  const float transition=1.f-HorizonRhythm::unit(float(now-horizonGainTime)/3500.f);
  const float pressure=1.f-HorizonRhythm::unit((carrier->GetClosestOpponentDistance()-1.f)/5.f);
  horizonTempo=HorizonRhythm::smooth(horizonTempo,HorizonRhythm::target(horizonOpportunity,transition,pressure));
  // Hysteresis avoids phase flicker on successive updates.
  if(horizonPhase==3 && horizonTempo>0.63f) return;
  if(horizonPhase==1 && horizonTempo<0.47f) return;
  horizonPhase=horizonTempo>0.72f?3:(horizonTempo<0.40f?1:2);
}
void TeamAIController::Process() {''')
edit(tc,"  CalculateSituation();\n  if (!teamHasPossession)","  CalculateSituation();\n  UpdateHorizonRhythm();\n  if (!teamHasPossession)")
edit(tc,"          if (runConditionsRating >= neededRating) {",
     """          const float rhythmRunThreshold=HorizonEvolutionEnabled()
              ? neededRating*(1.30f-0.60f*horizonTempo) : neededRating;
          if (runConditionsRating >= rhythmRunThreshold) {""")
edit(tc,"  prevTeamHasPossession = false;\n\n  teamHasPossession = false;",
     """  prevTeamHasPossession = false;
  horizonTempo=0.5f; horizonOpportunity=0.f; horizonPossession=false;
  horizonLastUpdate=0; horizonGainTime=0; horizonPhase=0;

  teamHasPossession = false;""")

# Ball decision changes. Keep emergency clearance, shots, set pieces and human controls.
el="src/onthepitch/player/controller/elizacontroller.cpp"
edit(el,'#include "elizacontroller.hpp"','#include "elizacontroller.hpp"\n#include "../../horizon_rhythm.hpp"')
edit(el,"  float forwardSpaceWeight = 0.4f;\n  float spaceWeight = 0.3f;",
     """  const bool evo=HorizonEvolutionEnabled() && CastPlayer()->GetFormationEntry().role!=e_PlayerRole_GK;
  const float tempo=evo?team->GetController()->GetHorizonTempo():0.5f;
  const float pressure=evo?1.f-HorizonRhythm::unit((CastPlayer()->GetClosestOpponentDistance()-1.f)/5.f):0.f;
  float forwardSpaceWeight = 0.4f;
  float spaceWeight = 0.3f;""")
edit(el,"  float totalWeight1 = forwardSpaceWeight + spaceWeight + forwardWeight;",
     """  if(evo) {
    forwardWeight *= 0.62f+0.65f*tempo;
    spaceWeight += 0.35f*(1.f-tempo)+0.35f*pressure;
  }
  float totalWeight1 = forwardSpaceWeight + spaceWeight + forwardWeight;""")
edit(el,"  float totalWeight2 = tacticalDiffWeight + passWeight;",
     """  if(evo) {
    passWeight *= 1.1f+0.55f*(1.f-tempo)+0.40f*pressure;
    passMinimum=std::max(passMinimum,0.10f+0.10f*(1.f-tempo)-0.08f*pressure);
  }
  float totalWeight2 = tacticalDiffWeight + passWeight;""")
edit(el,"  float passThreshold = 0.12f - longPossessionFactor * 0.06f;",
     """  float passThreshold = 0.12f - longPossessionFactor * 0.06f;
  if(evo) passThreshold += 0.055f*(1.f-tempo)-0.035f*pressure-0.035f*tempo;""")
edit(el,"      if (progressiveCandidate || supportCandidate) {",
     """      const auto delta=mates.at(i)->GetPosition()-player->GetPosition();
      const float advance=delta.coords[0]*-team->GetSide();
      const float distance=delta.GetLength();
      const bool recycle=evo && tempo<0.60f && distance>4.f && distance<24.f &&
          mates.at(i)->GetFormationEntry().role!=e_PlayerRole_GK &&
          mateSit.spaceRating>sit.spaceRating+0.05f && (pressure>0.35f || longPossessionFactor>0.15f);
      if (progressiveCandidate || supportCandidate || recycle) {""")
edit(el,"        float totalRating = mateRating.tacticalDiffRating * tacticalDiffWeight +",
     """        if(evo) {
          if(recycle && mateRating.passRating>0.4f)
            mateRating.supportRating+=0.12f+0.15f*pressure;
          if(advance>8.f && mateRating.passRating>0.45f)
            mateRating.supportRating+=0.18f*tempo*HorizonRhythm::unit(advance/25.f);
          if(mateRating.passType==e_FunctionType_HighPass && tempo<0.55f && pressure<0.65f)
            mateRating.supportRating-=0.12f;
        }
        float totalRating = mateRating.tacticalDiffRating * tacticalDiffWeight +""")
edit(el,"  return resultingVelocityFloat;",
     """  if(HorizonEvolutionEnabled() && team->GetController()->HasHorizonRhythmPossession() &&
      !match->IsInSetPiece() && match->GetDesignatedPossessionPlayer()!=player &&
      team->GetController()->GetAttackingRunPlayer()!=player &&
      (match->GetBall()->Predict(100).Get2D()-player->GetPosition()).GetLength()>9.f) {
    const float tempo=team->GetController()->GetHorizonTempo();
    // Calm off-ball repositioning only. Large positional errors still demand a run.
    const float urgency=HorizonRhythm::unit(desiredVelocityFloat/(sprintVelocity*1.6f));
    resultingVelocityFloat *= 0.57f+0.43f*std::max(tempo,urgency);
  }
  return resultingVelocityFloat;""")
edit(el,"      float amount = 22.0f;",
     """      float amount = 22.0f;
      if(HorizonEvolutionEnabled()) amount*=0.50f+0.65f*team->GetController()->GetHorizonTempo();""")
# Charge semantics for touch-controlled human shots only. Preserve original
# pass, chip, finesse, direction assistance and contact selection.
hc="src/onthepitch/player/controller/humancontroller.cpp"
edit(hc,'#include "humancontroller.hpp"','#include "humancontroller.hpp"\n#include "../../horizon_rhythm.hpp"')
edit(hc,"         gauge_ms >\n             500)",
     """         gauge_ms >
             ((HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch" &&
               actionButton==e_ButtonFunction_Shot)?690:500))""")
edit(hc,"      gaugeFactor = clamp(gaugeFactor, 0.0f, 1.0f);",
     """      gaugeFactor = clamp(gaugeFactor, 0.0f, 1.0f);
      const bool evoShot=HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch" &&
                         actionButton==e_ButtonFunction_Shot;
      if(evoShot) gaugeFactor=HorizonRhythm::charge(dispatchedGauge_ms>=0?dispatchedGauge_ms:gauge_ms);""")
edit(hc,"      dispatchedGauge_ms = gauge_ms;",
     "      if(!evoShot || dispatchedGauge_ms<0) dispatchedGauge_ms = gauge_ms;")
edit(hc,"        command.touchInfo.desiredPower = clamp(pow(gaugeFactor, 0.6f), 0.01f, 1.0f);",
     """        command.touchInfo.desiredPower = evoShot?HorizonRhythm::shotPower(gaugeFactor):
            clamp(pow(gaugeFactor, 0.6f), 0.01f, 1.0f);""")
edit(hc,"  float factor = (shownGauge_ms - baseTime_ms) * (1.0f / float(1000 - baseTime_ms));",
     """  if(HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch" &&
     actionButton==e_ButtonFunction_Shot) return HorizonRhythm::shotPower(HorizonRhythm::charge(shownGauge_ms));
  float factor = (shownGauge_ms - baseTime_ms) * (1.0f / float(1000 - baseTime_ms));""")
# Shot contact / flight. Applies to both teams in Evolution for a fair comparison.
hu="src/onthepitch/player/humanoid/humanoid_utils.cpp"
edit(hu,'#include "humanoid_utils.hpp"','#include "humanoid_utils.hpp"\n#include "../../horizon_rhythm.hpp"')
edit(hu,"  if (Verbose())\n    printf(\"(power) adaptedDesiredPower: %f\\n\", adaptedDesiredPower);",
     """  if(HorizonEvolutionEnabled()) adaptedDesiredPower=HorizonRhythm::launchPower(
      currentAnim->originatingCommand.touchInfo.desiredPower);
  if (Verbose())
    printf("(power) adaptedDesiredPower: %f\\n", adaptedDesiredPower);""")
edit(hu,"  float desiredHeight = 0.05f;\n  if (shotStyle == ShotStyle::Chip) {",
     """  float desiredHeight = 0.05f;
  if(HorizonEvolutionEnabled()) desiredHeight=HorizonRhythm::launchHeight(
      currentAnim->originatingCommand.touchInfo.desiredPower,
      (Vector3(pitchHalfW*-player->GetTeam()->GetSide(),0,0)-player->GetPosition()).GetLength());
  if (shotStyle == ShotStyle::Chip) {""")

# Native acknowledgement + phase and actual charge visible to the Godot HUD.
edit(m,"  o << \"{\\\"schema\\\":1,\\\"seq\\\":\" << bridgeSequence",
     r'''  float hzGauge=0.f;
  bool hzCharging=false;
  if(HorizonEvolutionEnabled()) {
    for(auto* gamer:GetTeam(0)->GetHumanGamers()) {
      if(gamer->GetHIDevice()!=&hzTouch || !gamer->GetSelectedPlayer()) continue;
      auto* hc=gamer->GetHumanController();
      hzCharging=hc->GetActionMode()==2 && hc->GetActionButton()==e_ButtonFunction_Shot;
      if(hzCharging) hzGauge=hc->GetGaugeFactor();
    }
  }
  o << "{\"schema\":1,\"seq\":" << bridgeSequence''')
edit(m,'    << ",\\"touch_isolated\\":" << (GetTeam(0)->HasHorizonCareerControl()?"true":"false")',
     '''    << ",\\"touch_isolated\\":" << (GetTeam(0)->HasHorizonCareerControl()?"true":"false")
    << ",\\"evolution_v\\":1"
    << ",\\"evolution_active\\":" << (HorizonEvolutionEnabled()?"true":"false")
    << ",\\"rhythm_tempo\\":[" << GetTeam(0)->GetController()->GetHorizonTempo() << ',' << GetTeam(1)->GetController()->GetHorizonTempo() << ']'
    << ",\\"rhythm_phase\\":[" << GetTeam(0)->GetController()->GetHorizonPhase() << ',' << GetTeam(1)->GetController()->GetHorizonPhase() << ']'
    << ",\\"rhythm_opportunity\\":[" << GetTeam(0)->GetController()->GetHorizonOpportunity() << ',' << GetTeam(1)->GetController()->GetHorizonOpportunity() << ']'
    << ",\\"shot_charging\\":" << (hzCharging?"true":"false")
    << ",\\"shot_charge\\":" << hzGauge''')
print("Horizon Evolution contextual rhythm, shot charge and trajectory prepared.")
