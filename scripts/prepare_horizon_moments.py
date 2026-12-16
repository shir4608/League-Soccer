#!/usr/bin/env python3
"""Moments Lab: opt-in initial kickoff replacement, never reset live play."""
from pathlib import Path
p=Path("src/onthepitch/referee.cpp")
s=p.read_text()
anchor="void Referee::Process() {"
assert s.count(anchor)==1
s='#include <fstream>\n#include <vector>\n'+s
s=s.replace(anchor,r'''namespace {
bool HorizonInitialMoment(Match* match) {
  // Read once at initial kickoff. Missing/invalid file preserves normal match.
  int id=0;
  std::ifstream input("horizon_moment.txt");
  if(!(input>>id) || id<1 || id>4) return false;
  std::vector<Player*> home,away;
  match->GetTeam(0)->GetActivePlayers(home);
  match->GetTeam(1)->GetActivePlayers(away);
  if(home.size()!=11 || away.size()!=11) return false;
  const float sign=-match->GetTeam(0)->GetSide();
  const float attack[4][3][2]={
    {{39,0},{29,-12},{29,12}},
    {{20,0},{25,-15},{25,15}},
    {{37,-26},{40,0},{33,12}},
    {{20,7},{29,-5},{24,17}}
  };
  const float defense[4][4][2]={
    {{35,3},{25,-12},{25,12},{18,0}},
    {{34,-7},{35,9},{14,-18},{13,17}},
    {{42,-16},{44,2},{39,12},{29,-22}},
    {{34,-14},{34,0},{34,14},{16,5}}
  };
  const Vector3 ball((attack[id-1][0][0]+.7f)*sign,attack[id-1][0][1],0);
  const Vector3 goal(pitchHalfW*sign,0,0);
  int h=0,a=0;
  for(auto* player:home) {
    if(player==match->GetTeam(0)->GetGoalie()) {
      player->ResetPosition(Vector3(-50*sign,0,0),ball);
    } else {
      const int k=h++;
      const Vector3 pos=k<3?Vector3(attack[id-1][k][0]*sign,attack[id-1][k][1],0):
        Vector3((-28+12*((k-3)/3))*sign,-22+22*((k-3)%3),0);
      player->ResetPosition(pos,goal);
    }
  }
  for(auto* player:away) {
    if(player==match->GetTeam(1)->GetGoalie()) {
      player->ResetPosition(Vector3(52*sign,0,0),ball);
    } else {
      const int k=a++;
      const Vector3 pos=k<4?Vector3(defense[id-1][k][0]*sign,defense[id-1][k][1],0):
        Vector3((-20+12*((k-4)/3))*sign,-24+24*((k-4)%3),0);
      player->ResetPosition(pos,ball);
    }
  }
  match->GetBall()->SetPosition(ball);
  match->GetBall()->SetMomentum(Vector3(0));
  return true;
}
}
void Referee::Process() {''',1)
anchor="        match->StartPlay();\n        match->StartSetPiece();"
assert s.count(anchor)==1
s=s.replace(anchor,r'''        if (match->GetMatchPhase()==e_MatchPhase_PreMatch &&
            buffer.desiredSetPiece==e_SetPiece_KickOff) {
          match->GetTeam(0)->GetController()->PrepareSetPiece(e_SetPiece_None);
          match->GetTeam(1)->GetController()->PrepareSetPiece(e_SetPiece_None);
          if(HorizonInitialMoment(match)) {
            buffer.active=false;
            match->StopSetPiece();
            match->SetMatchPhase(e_MatchPhase_1stHalf);
            match->StartPlay();
            afterSetPieceRelaxTime_ms=400;
            return;
          }
          // Restore ordinary kickoff preparation if no moment was selected.
          match->GetTeam(0)->GetController()->PrepareSetPiece(buffer.desiredSetPiece,buffer.teamID);
          match->GetTeam(1)->GetController()->PrepareSetPiece(buffer.desiredSetPiece,buffer.teamID);
          buffer.taker=match->GetTeam(buffer.teamID)->GetController()->GetPieceTaker();
        }
        match->StartPlay();
        match->StartSetPiece();''',1)
p.write_text(s)
print("Moments Lab: four initial kickoff layouts")
