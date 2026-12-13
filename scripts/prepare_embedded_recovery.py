#!/usr/bin/env python3
"""Follow-up to embedded kickoff: use standard file handles, not SDLActivity JNI."""
from pathlib import Path
import re
root=Path(__file__).resolve().parents[1]
src=root/"src"
header=src/"base/embedded_file_io.hpp"
header.write_text(r'''#pragma once
#include <SDL2/SDL.h>
#include <SDL2/SDL_image.h>
#include <SDL2/SDL_ttf.h>
#include <cstdio>
#include <cstdlib>
inline SDL_RWops* football_local_rw(const char* path,const char* mode) {
  if (!std::getenv("FOOTBALL_EMBEDDED")) return SDL_RWFromFile(path,mode);
  FILE* fp=std::fopen(path,mode);
  if (!fp) { SDL_SetError("Cannot open local file: %s",path); return nullptr; }
  SDL_RWops* rw=SDL_RWFromFP(fp,SDL_TRUE);
  if (!rw) std::fclose(fp);
  return rw;
}
inline SDL_Surface* football_local_image(const char* path) {
  if (!std::getenv("FOOTBALL_EMBEDDED")) return IMG_Load(path);
  SDL_RWops* rw=football_local_rw(path,"rb");
  return rw?IMG_Load_RW(rw,1):nullptr;
}
inline TTF_Font* football_local_font(const char* path,int size) {
  if (!std::getenv("FOOTBALL_EMBEDDED")) return TTF_OpenFont(path,size);
  SDL_RWops* rw=football_local_rw(path,"rb");
  return rw?TTF_OpenFontRW(rw,1,size):nullptr;
}
inline SDL_AudioSpec* football_local_wav(const char* path,SDL_AudioSpec* spec,Uint8** data,Uint32* len) {
  if (!std::getenv("FOOTBALL_EMBEDDED")) return SDL_LoadWAV(path,spec,data,len);
  SDL_RWops* rw=football_local_rw(path,"rb");
  return rw?SDL_LoadWAV_RW(rw,1,spec,data,len):nullptr;
}
''')
mapping={"IMG_Load":"football_local_image","TTF_OpenFont":"football_local_font","SDL_LoadWAV":"football_local_wav","SDL_RWFromFile":"football_local_rw"}
for p in sorted(src.rglob("*.cpp")):
    s=p.read_text()
    n=re.sub(r'\b(IMG_Load|TTF_OpenFont|SDL_LoadWAV|SDL_RWFromFile)\s*\(',lambda m:mapping[m[1]]+"(",s)
    if n!=s:
        p.write_text('#include "base/embedded_file_io.hpp"\n'+n)
        print("POSIX file path:",p.relative_to(root))
p=src/"main.cpp"
s=p.read_text()
anchors=[
("  audioSystem->Initialize(*config);","audio initialization returned"),
("  SceneManager::GetInstance().RegisterScene(scene2D);","scene2D registered"),
("  SceneManager::GetInstance().RegisterScene(scene3D);","scene3D registered"),
("  // debug pilons","loading debug geometry"),
('  greenPilon->SetGeometryData(geometry);',"first debug geometry assigned"),
("  geometry.reset();","debug geometry complete"),
("  // controllers","initializing controllers"),
("  controllers.insert(controllers.begin(), keyboard);","keyboard created"),
("  gameTask = std::shared_ptr<GameTask>(new GameTask());","game task created"),
("  TTF_SetFontOutline(defaultOutlineFont, 2);","fonts opened"),
("  gameSequence = std::shared_ptr<TaskSequence>(new TaskSequence","before task sequences"),
("  Run();","scheduler starting")]
for anchor,msg in anchors:
    assert s.count(anchor)==1,(anchor,s.count(anchor))
    line='  if (std::getenv("FOOTBALL_EMBEDDED")) Log(e_Notice,"EmbeddedKickoff","stage","'+msg+'");\n'
    if anchor.startswith("  //") or anchor.startswith("  gameSequence") or anchor=="  Run();":
        s=s.replace(anchor,line+anchor,1)
    else:
        s=s.replace(anchor,anchor+'\n'+line,1)
p.write_text(s)
print("Added filesystem-only SDL loaders and persistent startup checkpoints.")
