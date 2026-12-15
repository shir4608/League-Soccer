#!/usr/bin/env python3
from pathlib import Path
def edit(path,a,b):
    p=Path(path); s=p.read_text()
    assert s.count(a)==1,(path,a[:120],s.count(a))
    p.write_text(s.replace(a,b,1))
m="src/onthepitch/match.cpp"
h="src/onthepitch/horizon_rhythm.hpp"
edit(h,"bool HorizonEvolutionEnabled();","bool HorizonEvolutionEnabled();\nbool HorizonTouchSwipe();")
edit(m,"        int evo=0; if(in>>evo) evolution=(evo==1); else evolution=false;",
"""        int evo=0; if(in>>evo) evolution=(evo==1); else evolution=false;
        int variant=0; swipe=(in>>variant) && variant==1;
        float requested=-1.f;
        if(in>>requested && std::isfinite(requested) && requested>=0.1f && requested<=1.f)
          difficulty=requested;
        else difficulty=-1.f;""")
edit(m,"  bool evolution=false;","  bool evolution=false;\n  bool swipe=false;\n  float difficulty=-1.f;")
edit(m,"{direction=Vector3(0);buttons=0;}","{direction=Vector3(0);buttons=0;swipe=false;}")
edit(m,"void Match::Process() {\n  HorizonTouchTick(this);","""bool HorizonTouchSwipe() { return hzTouch.swipe; }
void Match::Process() {
  HorizonTouchTick(this);
  if(std::getenv("FOOTBALL_EMBEDDED") && hzTouch.difficulty>=0.1f)
    matchDifficulty=hzTouch.difficulty;""")
g="src/gamedefines.hpp"
edit(g,"    inputPower = 0;","    inputPower = 0;\n    loftedThrough = false;")
edit(g,"  float inputPower;\n\n  float autoDirectionBias;","  float inputPower;\n  bool loftedThrough;\n\n  float autoDirectionBias;")
a="src/onthepitch/AIsupport/AIfunctions.hpp"
edit(a,"                Player* forcedTargetPlayer = 0);","                Player* forcedTargetPlayer = 0, bool loftedThrough = false);")
a="src/onthepitch/AIsupport/AIfunctions.cpp"
edit(a,"                Player* forcedTargetPlayer) {","                Player* forcedTargetPlayer, bool loftedThrough) {")
edit(a,"  if (passType == e_FunctionType_LongPass) {\n    float targetDistance","  if (passType == e_FunctionType_LongPass || (passType == e_FunctionType_HighPass && loftedThrough)) {\n    float targetDistance")
u="src/onthepitch/player/humanoid/humanoid.cpp"
edit(u,"                   currentAnim->originatingCommand.touchInfo.forcedTargetPlayer);","                   currentAnim->originatingCommand.touchInfo.forcedTargetPlayer,\n                   currentAnim->originatingCommand.touchInfo.loftedThrough);")
hh="src/onthepitch/player/controller/humancontroller.hpp"
edit(hh,"  int GetGauge_ms() const { return gauge_ms; }","  int GetGauge_ms() const { return gauge_ms; }\n  bool GetHorizonSwipe() const { return horizonSwipe; }")
edit(hh,"  int dispatchedGauge_ms = -1;","  int dispatchedGauge_ms = -1;\n  bool horizonSwipe=false;")
hc="src/onthepitch/player/controller/humancontroller.cpp"
edit(hc,"  if (actionMode == 2) {\n    if (!hid->GetButton(actionButton) ||",
"""  if (actionMode == 2) {
    const bool touchCharge=HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch" &&
      (actionButton==e_ButtonFunction_ShortPass || actionButton==e_ButtonFunction_HighPass ||
       actionButton==e_ButtonFunction_LongPass || actionButton==e_ButtonFunction_Shot);
    if(touchCharge && dispatchedGauge_ms<0 && HorizonTouchSwipe()) horizonSwipe=true;
    if (!hid->GetButton(actionButton) || (!touchCharge && (""")
edit(hc,"        (!CastPlayer()->HasPossession() && !match->IsInSetPiece() && actionBufferTime_ms > 0)) {",
"        (!CastPlayer()->HasPossession() && !match->IsInSetPiece() && actionBufferTime_ms > 0)))) {")
edit(hc,"      if(!evoShot || dispatchedGauge_ms<0) dispatchedGauge_ms = gauge_ms;",
"""      if(touchCharge && !evoShot && dispatchedGauge_ms>=0)
        gaugeFactor=clamp((dispatchedGauge_ms-baseTime_ms)*(1.f/float(1000-baseTime_ms)),0.f,1.f);
      if((!evoShot && !touchCharge) || dispatchedGauge_ms<0) dispatchedGauge_ms = gauge_ms;""")
edit(hc,"      } else if (actionButton == e_ButtonFunction_ShortPass) {\n        PlayerCommand command;\n        command.desiredFunctionType = e_FunctionType_ShortPass;",
"""      } else if (actionButton == e_ButtonFunction_ShortPass) {
        PlayerCommand command;
        const bool through=touchCharge && horizonSwipe;
        command.desiredFunctionType = through?e_FunctionType_LongPass:e_FunctionType_ShortPass;""")
edit(hc,"        float inputPower = clamp(pow(gaugeFactor, 0.7f), 0.01f, 1.0f);","        float inputPower = clamp(pow(gaugeFactor, through?0.65f:0.7f), 0.01f, 1.0f);")
edit(hc,'            "gameplay_shortpass_autodirection", _default_ShortPass_AutoDirection);','            through?"gameplay_throughpass_autodirection":"gameplay_shortpass_autodirection",\n            through?_default_ThroughPass_AutoDirection:_default_ShortPass_AutoDirection);')
edit(hc,'            "gameplay_shortpass_autopower", _default_ShortPass_AutoPower);','            through?"gameplay_throughpass_autopower":"gameplay_shortpass_autopower",\n            through?_default_ThroughPass_AutoPower:_default_ShortPass_AutoPower);')
p=Path(hc);s=p.read_text()
start=s.index("      } else if (actionButton == e_ButtonFunction_HighPass) {")
end=s.index("      } else if (actionButton == e_ButtonFunction_Shot) {",start)
chunk=s[start:end]
assert chunk.count("command.touchInfo.targetPlayer);")==1
assert chunk.count("command.touchInfo.inputPower = inputPower;")==1
chunk=chunk.replace("command.touchInfo.inputPower = inputPower;","command.touchInfo.inputPower = inputPower;\n        command.touchInfo.loftedThrough=touchCharge && horizonSwipe;")
chunk=chunk.replace("command.touchInfo.targetPlayer);","command.touchInfo.targetPlayer, nullptr, command.touchInfo.loftedThrough);")
p.write_text(s[:start]+chunk+s[end:])
edit(hc,"        } else if (hid->GetButton(e_ButtonFunction_Dribble)) {\n          // Controlled shot:","        } else if (hid->GetButton(e_ButtonFunction_Dribble) || (touchCharge && horizonSwipe)) {\n          // Controlled shot:")
edit(hc,"  if (actionMode != 2)\n    dispatchedGauge_ms = -1;","  if (actionMode != 2) {\n    dispatchedGauge_ms = -1;\n    horizonSwipe=false;\n  }")
edit(hc,"  return clamp(factor, 0.0f, 1.0f);\n}\n\nVector3 HumanController::GetDirection()",
"""  factor=clamp(factor,0.0f,1.0f);
  if(HorizonEvolutionEnabled() && hid->GetIdentifier()=="horizon-touch") {
    if(actionButton==e_ButtonFunction_ShortPass) return clamp(pow(factor,horizonSwipe?0.65f:0.7f),0.01f,1.f);
    if(actionButton==e_ButtonFunction_LongPass) return clamp(pow(factor,0.65f),0.01f,1.f);
    if(actionButton==e_ButtonFunction_HighPass) return clamp(pow(factor,0.55f),0.01f,1.f);
  }
  return factor;
}

Vector3 HumanController::GetDirection()""")
edit(m,"  bool hzCharging=false;\n  if(HorizonEvolutionEnabled()) {",
"""  bool hzCharging=false;
  int hzAction=-1;
  float hzActionPower=0.f,hzStamina=1.f,hzFitness=0.f;
  bool hzSwipe=false;
  Vector3 hzAim(0);
  if(std::getenv("FOOTBALL_EMBEDDED")) {""")
edit(m,"      if(hzCharging) hzGauge=hc->GetGaugeFactor();",
"""      if(hzCharging) hzGauge=hc->GetGaugeFactor();
      if(hc->GetActionMode()==2) {
        hzAction=static_cast<int>(hc->GetActionButton());
        hzActionPower=hc->GetGaugeFactor();
        hzSwipe=hc->GetHorizonSwipe();
        hzAim=hc->GetDirection();
      }
      hzStamina=gamer->GetSelectedPlayer()->GetFatigueFactorInv();
      hzFitness=gamer->GetSelectedPlayer()->GetStaminaStat();""")
edit(m,'    << ",\\"shot_charge\\":" << hzGauge',
r'''    << ",\"shot_charge\":" << hzGauge
    << ",\"controls_v\":1"
    << ",\"match_difficulty\":" << matchDifficulty
    << ",\"action_button\":" << hzAction
    << ",\"action_power\":" << hzActionPower
    << ",\"action_swipe\":" << (hzSwipe?"true":"false")
    << ",\"action_aim\":[" << hzAim.coords[0] << ',' << hzAim.coords[1] << ']'
    << ",\"player_stamina\":" << hzStamina
    << ",\"player_fitness\":" << hzFitness''')
print("Context controls and native gauges prepared.")
