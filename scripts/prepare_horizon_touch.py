#!/usr/bin/env python3
from pathlib import Path
p=Path("src/onthepitch/match.cpp")
s=p.read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,b,1)
header=r'''
#include "../hid/ihidevice.hpp"
#include <fstream>
#include <chrono>
#include <algorithm>
#include <cstdint>
namespace {
class HorizonTouchHID final : public IHIDevice {
 public:
  HorizonTouchHID() {
    deviceType=e_HIDeviceType_Gamepad;
    identifier="horizon-touch";
    displayName="Horizon Touch";
  }
  void LoadConfig() override {}
  void SaveConfig() override {}
  void SetRumble(float,float,unsigned int) override {}
  void Process() override {
    previous=buttons;
    const auto now=std::chrono::steady_clock::now();
    const char* root=std::getenv("SOCCERHYPE_TRACE_DIR");
    if (root && now>=nextRead) {
      nextRead=now+std::chrono::milliseconds(12);
      std::ifstream in(std::string(root)+"/horizon_touch.txt");
      long long seq; int newMode; float x,y; unsigned mask;
      if ((in>>seq>>newMode>>x>>y>>mask) && seq>=0 && newMode>=0 && newMode<=2 &&
          std::isfinite(x) && std::isfinite(y) && seq>lastSeq) {
        lastSeq=seq; mode=newMode; lastRead=now;
        direction=Vector3(std::clamp(x,-1.f,1.f),std::clamp(y,-1.f,1.f),0);
        if(direction.GetLength()>1.f) direction.Normalize();
        buttons=mask & ((1u<<e_ButtonFunction_Size)-1u);
      }
    }
    if(now-lastRead>std::chrono::milliseconds(350)) {direction=Vector3(0);buttons=0;}
  }
  bool GetButton(e_ButtonFunction b) override {return (buttons & (1u<<b))!=0;}
  float GetButtonValue(e_ButtonFunction b) override {return GetButton(b)?1.f:0.f;}
  void SetButton(e_ButtonFunction b,bool state) override {
    if(state) buttons|=(1u<<b); else buttons&=~(1u<<b);
  }
  bool GetPreviousButtonState(e_ButtonFunction b) override {return (previous & (1u<<b))!=0;}
  Vector3 GetDirection() override {return direction;}
  int mode=0;
  long long lastSeq=-1;
 private:
  Vector3 direction=Vector3(0);
  unsigned buttons=0,previous=0;
  std::chrono::steady_clock::time_point nextRead{},lastRead{};
};
HorizonTouchHID hzTouch;
int hzAppliedMode=-1;
int hzControlled=-1;
int hzStriker=-1;
bool hzHasBall=false;
bool hzTeamBall=false;
void HorizonTouchTick(Match* match) {
  if(!std::getenv("FOOTBALL_EMBEDDED")) return;
  hzTouch.Process();
  auto* team=match->GetTeam(0);
  if(!team) return;
  if(hzAppliedMode!=hzTouch.mode) {
    if(hzTouch.mode!=0 && team->GetHumanGamerCount()==0)
      team->AddHumanGamer(&hzTouch,e_PlayerColor_Blue);
    auto gamers=team->GetHumanGamers();
    if(hzTouch.mode==0) {
      if(!gamers.empty() && gamers[0]->GetHIDevice()==&hzTouch) team->DeleteHumanGamers();
      hzAppliedMode=0;
    } else if(!gamers.empty() && gamers[0]->GetHIDevice()==&hzTouch) {
      auto* g=gamers[0];
      if(hzTouch.mode==1) {
        std::vector<Player*> active; team->GetActivePlayers(active);
        Player* target=nullptr;
        for(auto* p:active) if(p->GetFormationEntry().role==e_PlayerRole_CF) {target=p;break;}
        if(!target) for(auto* p:active) if(p->GetFormationEntry().role==e_PlayerRole_AM) {target=p;break;}
        if(!target) for(auto* p:active) if(p->GetFormationEntry().role!=e_PlayerRole_GK) {target=p;break;}
        if(target) {hzStriker=target->GetID();g->SetLockedPlayerID(hzStriker);g->SetSelectedPlayerID(hzStriker);hzAppliedMode=1;}
      } else {g->SetLockedPlayerID(-1);hzAppliedMode=2;}
    }
  }
  hzControlled=-1;hzHasBall=false;hzTeamBall=team->HasPossession();
  auto gamers=team->GetHumanGamers();
  if(!gamers.empty() && gamers[0]->GetHIDevice()==&hzTouch) {
    auto* g=gamers[0];
    if(hzAppliedMode==1 && hzStriker>=0) {
      auto* striker=team->GetPlayer(hzStriker);
      if(striker && striker->IsActive() && g->GetSelectedPlayerID()!=hzStriker)
        g->SetSelectedPlayerID(hzStriker);
    }
    if(auto* selected=g->GetSelectedPlayer()) {
      hzControlled=selected->GetID();hzHasBall=selected->HasPossession();
    }
  }
}
}
'''
edit("void Match::Process() {",header+"\nvoid Match::Process() {\n  HorizonTouchTick(this);")
# Publish authoritative selected ID after the actual team's update (not a UI guess).
edit('    << ",\\"ball\\":{\\"pos\\":";',r'''    << ",\"touch_v\":1"
    << ",\"touch_mode\":" << hzAppliedMode
    << ",\"touch_ack\":" << hzTouch.lastSeq
    << ",\"touch_player\":" << hzControlled
    << ",\"touch_has_ball\":" << (hzHasBall?"true":"false")
    << ",\"touch_team_ball\":" << (hzTeamBall?"true":"false")
    << ",\"ball\":{\"pos\":";''')
p.write_text(s)
print("Native touch HID / locked striker and team mode prepared.")
