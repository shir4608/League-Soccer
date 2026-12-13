#!/usr/bin/env python3
"""Isolated experimental same-process startup; original gameplay unchanged."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def edit(path,a,b):
    p=root/path
    s=p.read_text()
    assert s.count(a)==1,(path,a,s.count(a))
    p.write_text(s.replace(a,b,1))
edit("src/managers/usereventmanager.cpp",'#include "environmentmanager.hpp"','#include "environmentmanager.hpp"\n#include <cstdlib>')
edit("src/managers/usereventmanager.cpp",'  // init the joy and gamecontroller subsystems!','  if (std::getenv("FOOTBALL_EMBEDDED")) return;\n  // init the joy and gamecontroller subsystems!')
edit("src/systems/graphics/rendering/bridge_null_renderer.hpp",'#include <cstdio>','#include <cstdio>\n#include <cstdlib>')
edit("src/systems/graphics/rendering/bridge_null_renderer.hpp",'const int video = SDL_Init(SDL_INIT_VIDEO);','const int video = std::getenv("FOOTBALL_EMBEDDED") ? -1 : SDL_Init(SDL_INIT_VIDEO);')
edit("src/blunted.cpp",'#include "SDL2/SDL_ttf.h"','#include "SDL2/SDL_ttf.h"\n#include <cstdlib>')
edit("src/blunted.cpp",'  SDL_Quit();','  if (!std::getenv("FOOTBALL_EMBEDDED")) SDL_Quit();')
edit("src/onthepitch/match.cpp",'if (bridgeSocket<0) bridgeSocket=socket(AF_INET,SOCK_DGRAM,0);','if (!std::getenv("FOOTBALL_EMBEDDED") && bridgeSocket<0) bridgeSocket=socket(AF_INET,SOCK_DGRAM,0);')
edit("src/onthepitch/match.cpp",'if (!pause && std::getenv("SOCCERHYPE_LIVE")) PublishBridgePose();','if (!pause && std::getenv("SOCCERHYPE_LIVE") && !std::getenv("FOOTBALL_EMBEDDED")) PublishBridgePose();')
edit("src/framework/scheduler.cpp",'#include "scheduler.hpp"','#include "scheduler.hpp"\nextern "C" int football_embedded_stop_requested();')
edit("src/framework/scheduler.cpp",'  while (EnvironmentManager::GetInstance().GetQuit() == false || GetSequenceCount() > 0) {','  while (EnvironmentManager::GetInstance().GetQuit() == false || GetSequenceCount() > 0) {\n    if (football_embedded_stop_requested()) EnvironmentManager::GetInstance().SignalQuit();')
p=root/"src/main.cpp"
s=p.read_text()
s+="""
#include <atomic>
#include <unistd.h>
namespace {
std::atomic<bool> embedded_started{false};
std::atomic<bool> embedded_stop{false};
}
extern "C" int football_embedded_stop_requested() { return embedded_stop.load()?1:0; }
extern "C" __attribute__((visibility("default"))) void football_embedded_stop() { embedded_stop.store(true); }
extern "C" __attribute__((visibility("default"))) int football_embedded_run(const char* dir) {
  if (!dir || access(dir,R_OK|X_OK)!=0) return -1;
  if (embedded_started.exchange(true)) return -2;
  char previous[4096];
  if (!getcwd(previous,sizeof(previous)) || chdir(dir)!=0) return -3;
  setenv("FOOTBALL_EMBEDDED","1",1);
  setenv("SOCCERHYPE_LIVE","1",1);
  setenv("SDL_NO_SIGNAL_HANDLERS","1",1);
  setenv("SOCCERHYPE_TRACE_DIR",dir,1);
  const char* args[]={"football","football.config",nullptr};
  int rc=-4;
  try { rc=LeagueMain(2,args); } catch (...) { rc=-5; }
  chdir(previous);
  return rc;
}
"""
p.write_text(s)
edit("CMakeLists.txt",'  set_target_properties(gameplayfootball PROPERTIES OUTPUT_NAME main)','  set_target_properties(gameplayfootball PROPERTIES OUTPUT_NAME main)\n  target_link_options(gameplayfootball PRIVATE "-Wl,-z,max-page-size=16384")')
