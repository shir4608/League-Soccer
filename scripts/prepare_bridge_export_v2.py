#!/usr/bin/env python3
"""Apply after prepare_godot_bridge.py. Absolute trace path and explicit diagnostics."""
from pathlib import Path
p=Path(__file__).resolve().parents[1]/"src/onthepitch/match.cpp"
s=p.read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,b,1)
edit("#include <locale>", "#include <locale>\n#include <cstdlib>\n#include <cstdio>")
edit('  bridgeRecord = GetConfiguration()->GetBool("bridge_record", false);\n  if (bridgeRecord) {\n    bridgeTrace.open("soccerhype_match.jsonl", std::ios::out | std::ios::trunc);', '''  const char* traceDir = std::getenv("SOCCERHYPE_TRACE_DIR");
  bridgeRecord = (traceDir && *traceDir) || GetConfiguration()->GetBool("bridge_record", false);
  printf("[bridge] recording enabled=%d\\n", static_cast<int>(bridgeRecord));
  if (bridgeRecord) {
    const std::string path = traceDir && *traceDir
        ? std::string(traceDir) + "/soccerhype_match.jsonl"
        : "soccerhype_match.jsonl";
    bridgeTrace.open(path, std::ios::out | std::ios::trunc);
    printf("[bridge] open %s result=%d\\n", path.c_str(), static_cast<int>(!!bridgeTrace));''')
edit('  if (bridgeFrames % 20 == 0 || bridgeFrames == 1) bridgeTrace.flush();', '''  if (bridgeFrames % 20 == 0 || bridgeFrames == 1) {
    bridgeTrace.flush();
    if (!bridgeTrace) {
      printf("[bridge] trace write failed at frame %u\\n", bridgeFrames);
      bridgeRecord = false;
    } else if (bridgeFrames == 1 || bridgeFrames % 100 == 0) {
      printf("[bridge] saved %u frames, simulation time %lu ms\\n", bridgeFrames, t);
    }
  }''')
p.write_text(s)
print("Bridge recorder v0.2 diagnostics installed")
