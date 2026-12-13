#!/usr/bin/env python3
"""Lean 0.3.1: omit unused procedural pitch textures in the null renderer only."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=root/"src/onthepitch/match.cpp"
s=p.read_text()
a='''  if (IsReleaseVersion()) {
    GeneratePitch(2048, 1024, 1024, 512, 2048, 1024);
  } else {
    GeneratePitch(1024, 512, 1024, 512, 2048, 1024);
  }'''
b='''  if (std::getenv("FOOTBALL_EMBEDDED") &&
      GetConfiguration()->GetBool("embedded_skip_pitch_textures", false)) {
    Log(e_Notice, "LeanCore", "Match", "Skipping unused procedural pitch textures");
  } else if (IsReleaseVersion()) {
    GeneratePitch(2048, 1024, 1024, 512, 2048, 1024);
  } else {
    GeneratePitch(1024, 512, 1024, 512, 2048, 1024);
  }'''
assert s.count(a)==1
p.write_text(s.replace(a,b,1))
print("Lean mode preserves stadium, goals, ball physics, animation and AI.")
