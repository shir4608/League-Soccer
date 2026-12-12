#!/usr/bin/env python3
"""Export the real match state at 20 Hz, with no simulation changes.
Opt in with football.config: "bridge_record" "true".
Output is a bounded JSONL trace in the engine working directory.
"""
from pathlib import Path
root = Path(__file__).resolve().parents[1]
def edit(path, old, new):
    p = root/path
    s = p.read_text()
    assert s.count(old) == 1, (path, old[:100], s.count(old))
    p.write_text(s.replace(old, new, 1))

edit("src/onthepitch/match.hpp", "  void CaptureReplayFrame(unsigned long replayTime_ms);", """  void CaptureReplayFrame(unsigned long replayTime_ms);
  void RecordBridgeFrame();
  std::ofstream bridgeTrace;
  bool bridgeRecord = false;
  unsigned int bridgeFrames = 0;
  unsigned long bridgeLastTime_ms = 0;""")
edit("src/onthepitch/match.cpp", "#include <random>", "#include <random>\n#include <locale>")
edit("src/onthepitch/match.cpp", "  _positionLogging = false;", """  _positionLogging = false;
  bridgeRecord = GetConfiguration()->GetBool("bridge_record", false);
  if (bridgeRecord) {
    bridgeTrace.open("soccerhype_match.jsonl", std::ios::out | std::ios::trunc);
    bridgeTrace.imbue(std::locale::classic());
    if (!bridgeTrace) {
      bridgeRecord = false;
      Log(e_Warning, "Match", "Bridge", "Cannot open match trace");
    } else {
      bridgeTrace.precision(7);
    }
  }""")
edit("src/onthepitch/match.cpp", "  iterations.Lock();\n  iterations.data++;\n  iterations.Unlock();\n}\n\nvoid Match::PreparePutBuffers()", """  if (bridgeRecord && !pause) RecordBridgeFrame();

  iterations.Lock();
  iterations.data++;
  iterations.Unlock();
}

void Match::RecordBridgeFrame() {
  // Read on the simulation thread after the original match tick.
  // Bounded recording: up to 20 minutes of unpaused simulation.
  const unsigned long t = GetActualTime_ms();
  if (bridgeFrames >= 24000 || (bridgeFrames && t < bridgeLastTime_ms + 50)) return;
  if (!bridgeTrace) { bridgeRecord = false; return; }
  bridgeLastTime_ms = t;
  auto vec = [this](const Vector3& v) {
    bridgeTrace << '[' << v.coords[0] << ',' << v.coords[1] << ',' << v.coords[2] << ']';
  };
  bridgeTrace << "{\\"schema\\":1,\\"seq\\":" << bridgeFrames
              << ",\\"sim_ms\\":" << t << ",\\"match_ms\\":" << GetMatchTime_ms()
              << ",\\"score\\":[" << GetScore(0) << ',' << GetScore(1) << ']'
              << ",\\"in_play\\":" << (IsInPlay() ? "true" : "false")
              << ",\\"set_piece\\":" << (IsInSetPiece() ? "true" : "false")
              << ",\\"phase\\":" << static_cast<int>(GetMatchPhase())
              << ",\\"ball\\":{\\"pos\\":";
  vec(GetBall()->Predict(0));
  bridgeTrace << ",\\"vel\\":";
  vec(GetBall()->GetMovement());
  bridgeTrace << "},\\"players\\":[";
  bool first = true;
  for (int team = 0; team < 2; ++team) {
    std::vector<Player*> players;
    GetActiveTeamPlayers(team, players);
    for (Player* p : players) {
      if (!first) bridgeTrace << ',';
      first = false;
      bridgeTrace << "{\\"id\\":" << p->GetID() << ",\\"team\\":" << team << ",\\"pos\\":";
      vec(p->GetPosition());
      bridgeTrace << ",\\"vel\\":";
      vec(p->GetMovement());
      bridgeTrace << ",\\"facing\\":";
      vec(p->GetBodyDirectionVec());
      bridgeTrace << ",\\"action\\":" << static_cast<int>(p->GetCurrentFunctionType())
                  << ",\\"anim_frame\\":" << p->GetFrameNum()
                  << ",\\"anim_frames\\":" << p->GetFrameCount() << '}';
    }
  }
  bridgeTrace << "]}\\n";
  ++bridgeFrames;
  if (bridgeFrames % 20 == 0 || bridgeFrames == 1) bridgeTrace.flush();
}

void Match::PreparePutBuffers()""")
print("Installed opt-in simulation snapshot recorder.")
