#!/usr/bin/env python3
"""Add opt-in compact native display-pose streaming after prepare_live_bridge.py."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def edit(path,a,b):
    p=root/path
    s=p.read_text()
    assert s.count(a)==1,(path,a,s.count(a))
    p.write_text(s.replace(a,b,1))

edit("src/onthepitch/match.hpp","  void PublishBridgeFrame();","  void PublishBridgeFrame();\n  void PublishBridgePose();\n  unsigned long bridgePoseLast_ms=0;\n  bool bridgePoseSent=false;")
edit("src/onthepitch/match.cpp","#include <random>","#include <random>\n#include <cstdint>\n#include <chrono>\n#include <array>\n#include <algorithm>\n#include \"scene/scene3d/node.hpp\"")
# The native game task Put phase already applies the real animation and smoothing
# to the humanoid nodes. Read them here on the same thread, never in Process().
edit("src/onthepitch/match.cpp","  GetDynamicNode()->RecursiveUpdateSpatialData(e_SpatialDataType_Both);\n\n  if (!pause) {\n    teams[0]->Put2D();","  GetDynamicNode()->RecursiveUpdateSpatialData(e_SpatialDataType_Both);\n  if (!pause && std::getenv(\"SOCCERHYPE_LIVE\")) PublishBridgePose();\n\n  if (!pause) {\n    teams[0]->Put2D();")
edit("src/onthepitch/match.cpp","void Match::PreparePutBuffers() {",'''// HZP1: little endian, header 12 B; per player 121 B. 13 named bones,
// world rotation XYZW as int16, visual root XYZ in millimetres.
// Same simulation epoch as the regular snapshot. No simulation state changes.
void Match::PublishBridgePose() {
#if defined(__linux__)
  using Clock=std::chrono::steady_clock;
  static int fd=-1;
  static Clock::time_point subscribed{};
  static bool announced=false;
  if (fd<0) {
    fd=socket(AF_INET,SOCK_DGRAM,0);
    if (fd<0) return;
    sockaddr_in local{};
    local.sin_family=AF_INET;
    local.sin_port=htons(47833);
    local.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    if (bind(fd,reinterpret_cast<sockaddr*>(&local),sizeof(local))<0) {
      close(fd); fd=-1; return;
    }
  }
  const auto now=Clock::now();
  for (int i=0;i<8;++i) {
    char command[16];
    sockaddr_in sender{};
    socklen_t length=sizeof(sender);
    const auto n=recvfrom(fd,command,sizeof(command),MSG_DONTWAIT,
      reinterpret_cast<sockaddr*>(&sender),&length);
    if (n<0) break;
    if (n==7 && std::memcmp(command,"HZPOSE1",7)==0 &&
        sender.sin_addr.s_addr==htonl(INADDR_LOOPBACK) && ntohs(sender.sin_port)==47832)
      subscribed=now;
  }
  if (subscribed==Clock::time_point{} || now-subscribed>std::chrono::seconds(3)) return;
  const auto stamp=fetchedbuf_actualTime_ms;
  if (bridgePoseSent && stamp>=bridgePoseLast_ms && stamp-bridgePoseLast_ms<50) return;
  bridgePoseLast_ms=stamp;
  static constexpr std::array<const char*,13> names={{
    "body","middle","neck","left_shoulder","left_elbow","right_shoulder","right_elbow",
    "left_thigh","left_knee","left_ankle","right_thigh","right_knee","right_ankle"}};
  std::vector<std::uint8_t> packet;
  packet.reserve(12+22*121);
  auto u8=[&](std::uint8_t v){packet.push_back(v);};
  auto u16=[&](std::uint16_t v){u8(v&255);u8((v>>8)&255);};
  auto u32=[&](std::uint32_t v){for(int i=0;i<4;++i)u8((v>>(8*i))&255);};
  for(char c:std::string("HZP1"))u8(static_cast<std::uint8_t>(c));
  u32(static_cast<std::uint32_t>(stamp));
  u8(0);u8(13);u16(0);
  unsigned count=0;
  for(int team=0;team<2;++team){
    std::vector<Player*> active;
    GetActiveTeamPlayers(team,active);
    for(Player* player:active){
      if(count>=22)break;
      auto root=player->GetHumanoidNode();
      if(!root)continue;
      std::vector<boost::intrusive_ptr<Node>> nodes;
      root->GetNodes(nodes,true);
      std::array<Quaternion,13> rotations;
      bool valid=true;
      for(std::size_t i=0;i<names.size();++i){
        auto it=std::find_if(nodes.begin(),nodes.end(),[&](const auto& node){
          return node->GetName()==names[i];
        });
        if(it==nodes.end()){valid=false;break;}
        const auto q=(*it)->GetDerivedRotation();
        const auto norm=q.GetMagnitude();
        if(!std::isfinite(norm)||norm<0.5f||norm>1.5f){valid=false;break;}
        rotations[i]=q.GetNormalized();
      }
      const auto pos=root->GetDerivedPosition();
      for(int i=0;i<3;++i)
        if(!std::isfinite(pos.coords[i])||std::abs(pos.coords[i])>1000.f)valid=false;
      if(!valid)continue;
      u32(static_cast<std::uint32_t>(player->GetID()));u8(static_cast<std::uint8_t>(team));
      for(int i=0;i<3;++i)u32(static_cast<std::uint32_t>(static_cast<std::int32_t>(std::lround(pos.coords[i]*1000.0f))));
      for(const auto& q:rotations)
        for(int i=0;i<4;++i)u16(static_cast<std::uint16_t>(static_cast<std::int16_t>(
          std::lround(std::max(-1.0f,std::min(1.0f,static_cast<float>(q.elements[i])))*32767.0f))));
      ++count;
    }
  }
  if(count==0)return;
  packet[8]=static_cast<std::uint8_t>(count);
  sockaddr_in target{};
  target.sin_family=AF_INET;
  target.sin_port=htons(47832);
  target.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
  const auto sent=sendto(fd,packet.data(),packet.size(),MSG_DONTWAIT,
      reinterpret_cast<sockaddr*>(&target),sizeof(target));
  if(sent==static_cast<decltype(sent)>(packet.size())){
    bridgePoseSent=true;
    if(!announced){
      printf("[native pose] HZP1 %u players, %zu bytes per frame, opt-in\\n",count,packet.size());
      fflush(stdout);announced=true;
    }
  }
#endif
}

void Match::PreparePutBuffers() {''')
print("Opt-in native skeleton stream prepared (HZP1).")
