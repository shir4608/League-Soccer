#!/usr/bin/env python3
"""HZP2 direct pose bridge. Read real render poses after native Put; no UDP."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=root/"src/onthepitch/match.cpp"
s=p.read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,b,1)
edit("#include <random>","#include <random>\n#include <mutex>\n#include <cstring>")
edit('if (!pause && std::getenv("SOCCERHYPE_LIVE") && !std::getenv("FOOTBALL_EMBEDDED")) PublishBridgePose();','if (!pause && std::getenv("SOCCERHYPE_LIVE")) PublishBridgePose();')
edit("void Match::PublishBridgePose() {",'''namespace {
std::mutex embedded_pose_mutex;
std::vector<std::uint8_t> embedded_pose;
}
extern "C" __attribute__((visibility("default"))) int football_embedded_pose(char* dst,int capacity) {
  std::lock_guard<std::mutex> lock(embedded_pose_mutex);
  const int size=static_cast<int>(embedded_pose.size());
  if (!dst || capacity<size) return -size;
  if(size) std::memcpy(dst,embedded_pose.data(),size);
  return size;
}
void Match::PublishBridgePose() {''')
edit("  using Clock=std::chrono::steady_clock;","  const bool embedded=std::getenv(\"FOOTBALL_EMBEDDED\")!=nullptr;\n  using Clock=std::chrono::steady_clock;")
edit("  if (fd<0) {","  if (!embedded && fd<0) {")
edit("  for (int i=0;i<8;++i) {","  for (int i=0;!embedded && i<8;++i) {")
edit("  if (subscribed==Clock::time_point{} || now-subscribed>std::chrono::seconds(3)) return;","  if (!embedded && (subscribed==Clock::time_point{} || now-subscribed>std::chrono::seconds(3))) return;")
edit("  packet.reserve(12+22*121);","  packet.reserve(12+22*(embedded?277:121));")
edit('  for(char c:std::string("HZP1"))u8(static_cast<std::uint8_t>(c));','  for(char c:std::string(embedded?"HZP2":"HZP1"))u8(static_cast<std::uint8_t>(c));')
edit("      std::array<Quaternion,13> rotations;","      std::array<Quaternion,13> rotations;\n      std::array<Vector3,13> positions;")
edit("        rotations[i]=q.GetNormalized();","        rotations[i]=q.GetNormalized();\n        positions[i]=(*it)->GetDerivedPosition();\n        for(int j=0;j<3;++j) if(!std::isfinite(positions[i].coords[j]) || std::abs(positions[i].coords[j])>1000.f)valid=false;")
edit("      for(const auto& q:rotations)","      if(embedded) for(const auto& bp:positions) for(int j=0;j<3;++j)\n        u32(static_cast<std::uint32_t>(static_cast<std::int32_t>(std::lround(bp.coords[j]*1000.0f))));\n      for(const auto& q:rotations)")
edit("  sockaddr_in target{};\n  target.sin_family=AF_INET;\n  target.sin_port=htons(47832);","  if(embedded) {\n    { std::lock_guard<std::mutex> lock(embedded_pose_mutex); embedded_pose.swap(packet); }\n    bridgePoseSent=true;\n    if(!announced){ Log(e_Notice,\"NativePose\",\"publish\",\"HZP2 direct memory enabled\"); announced=true; }\n    return;\n  }\n  sockaddr_in target{};\n  target.sin_family=AF_INET;\n  target.sin_port=htons(47832);")
p.write_text(s)
print("HZP2 direct memory, 13 world bone transforms/player, legacy UDP unchanged.")
