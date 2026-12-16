#!/usr/bin/env python3
"""Moments Lab: opt-in initial kickoff replacement, never reset live play."""
from pathlib import Path
p=Path("src/onthepitch/referee.cpp")
s=p.read_text()
anchor="void Referee::Process() {"
assert s.count(anchor)==1
s='#include <fstream>\n#include <vector>\n#include <algorithm>\n#include <cstdlib>\n'+s
s=s.replace(anchor,r'''namespace {
int HorizonInitialMoment(Match* match, int id) {
  if(id<1 || id>4) return -1;
  std::vector<Player*> home,away;
  match->GetTeam(0)->GetActivePlayers(home);
  match->GetTeam(1)->GetActivePlayers(away);
  if(home.size()!=11 || away.size()!=11 || !match->GetTeam(0)->GetGoalie() || !match->GetTeam(1)->GetGoalie()) return -1;
  // Forward slots are assigned to forwards, not whichever defender was first in the squad.
  std::stable_sort(home.begin(),home.end(),[](Player* a,Player* b){return a->GetFormationEntry().position.coords[0]>b->GetFormationEntry().position.coords[0];});
  std::stable_sort(away.begin(),away.end(),[](Player* a,Player* b){return a->GetFormationEntry().position.coords[0]<b->GetFormationEntry().position.coords[0];});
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
  // Exactly the native stoppage reset used by PrepareSetPiece: clears ball predictions,
  // possession, old AI snapshots and animation state before positioning players.
  match->ResetSituation(ball);
  match->GetTeam(0)->GetController()->PrepareSetPiece(e_SetPiece_None);
  match->GetTeam(1)->GetController()->PrepareSetPiece(e_SetPiece_None);
  Player* carrier=nullptr;
  int h=0,a=0;
  for(auto* player:home) {
    if(player==match->GetTeam(0)->GetGoalie()) {
      player->ResetPosition(Vector3(-50*sign,0,0),ball);
    } else {
      const int k=h++;
      if(k==0) carrier=player;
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
  // ResetSituation already puts the ball at regulation radius above grass.
  for(auto* gamer:match->GetTeam(0)->GetHumanGamers())
    if(carrier && gamer->GetLockedPlayerID()==-1) gamer->SetSelectedPlayerID(carrier->GetID());
  return carrier?carrier->GetID():-1;
}
}
void Referee::Process() {''',1)
anchor="          if (match->GetMatchPhase() == e_MatchPhase_PreMatch) {\n            match->SetMatchPhase(e_MatchPhase_1stHalf);"
assert s.count(anchor)==1
s=s.replace(anchor,r'''          if (match->GetMatchPhase() == e_MatchPhase_PreMatch) {
            // Capture the request before the phase changes; only initial kickoff can arm it.
            if (std::getenv("FOOTBALL_EMBEDDED")) {
              std::ifstream in("horizon_moment.txt");
              int requested=0;
              if(in>>requested && requested>=1 && requested<=4) horizonMomentPending=requested;
            }
            match->SetMatchPhase(e_MatchPhase_1stHalf);''',1)
anchor="        match->StartPlay();\n        match->StartSetPiece();"
assert s.count(anchor)==1
s=s.replace(anchor,r'''        if (horizonMomentPending>0) {
          const int requested=horizonMomentPending;
          horizonMomentPending=0;
          const int carrier=HorizonInitialMoment(match,requested);
          if(carrier>=0) {
            horizonMomentID=requested;
            horizonMomentCarrier=carrier;
            buffer.active=false;
            buffer.taker=nullptr;
            buffer.desiredSetPiece=e_SetPiece_None;
            offsidePlayers.clear();
            match->StartPlay();
            afterSetPieceRelaxTime_ms=400;
            printf("[Horizon Moments] template=%d carrier=%d\n",requested,carrier);
            fflush(stdout);
            return;
          }
        }
        match->StartPlay();
        match->StartSetPiece();''',1)
p.write_text(s)
h=Path("src/onthepitch/referee.hpp")
s=h.read_text()
anchor="  const RefereeBuffer& GetBuffer() { return buffer; };"
assert s.count(anchor)==1
s=s.replace(anchor,anchor+"\n  int GetHorizonMomentID() const { return horizonMomentID; }\n  int GetHorizonMomentCarrier() const { return horizonMomentCarrier; }",1)
anchor="  RefereeBuffer buffer;"
assert s.count(anchor)==1
s=s.replace(anchor,anchor+"\n  int horizonMomentPending=0;\n  int horizonMomentID=0;\n  int horizonMomentCarrier=-1;",1)
h.write_text(s)
m=Path("src/onthepitch/match.cpp")
s=m.read_text()
anchor=r'    << ",\"attack_balance_v\":1"'
assert s.count(anchor)==1
s=s.replace(anchor,r'''    << ",\"moment_v\":1"
    << ",\"moment_id\":" << referee->GetHorizonMomentID()
    << ",\"moment_carrier\":" << referee->GetHorizonMomentCarrier()
'''+anchor,1)
m.write_text(s)
print("Moments Lab: four initial kickoff layouts")
