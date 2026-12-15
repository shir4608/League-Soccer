#!/usr/bin/env python3
"""Preserve AI autonomy with Horizon's locked-player touch controller.
Apply after prepare_horizon_touch.py. Team mode and CPU mode retain old rules.
"""
from pathlib import Path
def edit(path, old, new):
    p=Path(path)
    s=p.read_text()
    assert s.count(old)==1,(path,old,s.count(old))
    p.write_text(s.replace(old,new,1))

team_h="src/onthepitch/team.hpp"
edit(team_h,
     "  bool IsHumanControlled(int playerID);",
     """  bool IsHumanControlled(int playerID);
  // This predicate is only for team-level assistance policies, not ownership.
  bool IsHorizonCareerGamer(HumanGamer* gamer) const {
    return gamer && gamer->GetLockedPlayerID() >= 0 &&
           gamer->GetHIDevice()->GetIdentifier() == "horizon-touch";
  }
  bool HasHorizonCareerControl() const {
    for (const auto& gamer : humanGamers)
      if (IsHorizonCareerGamer(gamer.get())) return true;
    return false;
  }
  bool HasTeamControlGamer() const {
    for (const auto& gamer : humanGamers)
      if (!IsHorizonCareerGamer(gamer.get())) return true;
    return false;
  }
  bool IsTeamControlPlayer(int playerID) const {
    for (const auto& gamer : humanGamers)
      if (gamer->GetSelectedPlayerID() == playerID && !IsHorizonCareerGamer(gamer.get())) return true;
    return false;
  }""")
# Restore CPU decisions for all teammates, including the designated ball player.
eliza="src/onthepitch/player/controller/elizacontroller.cpp"
edit(eliza,
     "random(0.0f, 1.0f) > 0.4f && team->GetHumanGamerCount() == 0",
     "random(0.0f, 1.0f) > 0.4f && !team->HasTeamControlGamer()")
edit(eliza,
     "(team->GetHumanGamerCount() == 0 ||\n            UsesFullyManualPlayerSwitching(*GetConfiguration()))",
     "(!team->HasTeamControlGamer() ||\n            UsesFullyManualPlayerSwitching(*GetConfiguration()))")
# Restore autonomous zone pressure. Existing presser selection still excludes
# the actual human-controlled player; never command their movement from AI.
edit("src/onthepitch/teamAIcontroller.cpp",
     "  if (team->GetHumanGamerCount() == 0) {\n    if (prevTeamHasPossession",
     "  if (!team->HasTeamControlGamer()) {\n    if (prevTeamHasPossession")
# Restore ordinary possession ranking, not artificial human preference.
team="src/onthepitch/team.cpp"
edit(team,"if (IsHumanControlled(bestPlayer->GetID()))",
          "if (IsTeamControlPlayer(bestPlayer->GetID()))")
edit(team,"if (IsHumanControlled(designatedTeamPossessionPlayer->GetID()))",
          "if (IsTeamControlPlayer(designatedTeamPossessionPlayer->GetID()))")
edit(team,"if (IsHumanControlled(bestPlayer->GetID()) == false &&",
          "if (!IsTeamControlPlayer(bestPlayer->GetID()) &&")
# Keep the career player attached during stoppages (no spurious controller reset).
edit(team,"if (humanGamers.at(i)->GetSelectedPlayerID() != -1) {\n          humanGamers.at(i)->SetSelectedPlayerID(-1);",
          "if (humanGamers.at(i)->GetSelectedPlayerID() != -1 &&\n            !IsHorizonCareerGamer(humanGamers.at(i).get())) {\n          humanGamers.at(i)->SetSelectedPlayerID(-1);")
# Native existing pass-request mechanism; enable it for locked career mode
# irrespective of the team-mode switch setting. No automatic pass calls.
edit("src/onthepitch/player/controller/humancontroller.cpp",
     "ShouldCallForPass(switchMode, match->IsInPlay(), match->IsInSetPiece(),",
     "ShouldCallForPass(team->HasHorizonCareerControl() ? PlayerSwitchMode::FullyManual : switchMode,\n                        match->IsInPlay(), match->IsInSetPiece(),")
# Do not silently hand a dismissed locked footballer's control to another player.
# The mode remains acknowledged and the player indicator becomes absent.
match="src/onthepitch/match.cpp"
edit(match,
     "if(striker && striker->IsActive() && g->GetSelectedPlayerID()!=hzStriker)\n        g->SetSelectedPlayerID(hzStriker);",
     """if(!striker || !striker->IsActive()) {
        team->DeleteHumanGamers();
        hzControlled=-1;hzHasBall=false;
        return;
      }
      if(g->GetSelectedPlayerID()!=hzStriker)
        g->SetSelectedPlayerID(hzStriker);""")
# Snapshot diagnostics use live team ownership, not client assumptions.
edit(match,
     '    << ",\\"touch_team_ball\\":" << (hzTeamBall?"true":"false")',
     '''    << ",\\"touch_team_ball\\":" << (hzTeamBall?"true":"false")
    << ",\\"touch_isolated\\":" << (GetTeam(0)->HasHorizonCareerControl()?"true":"false")
    << ",\\"touch_can_call\\":" << ((hzAppliedMode==1 && IsInPlay() && !IsInSetPiece() &&
        hzTeamBall && hzControlled>=0 && GetDesignatedPossessionPlayer() &&
        GetDesignatedPossessionPlayer()->GetID()!=hzControlled)?"true":"false")''')
print("Career control isolation applied: AI ball decisions, zone pressure, normal ranking and pass calls.")
