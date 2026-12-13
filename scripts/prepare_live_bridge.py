#!/usr/bin/env python3
"""Headless League-Soccer simulation and opt-in loopback live snapshots.
No gameplay, AI, animation selection or ball physics is replaced.
The first lab uses a process boundary; an in-process ABI is also exposed.
Run against pristine sources (or after prepare_android_native.py).
"""
from pathlib import Path
import re
root=Path(__file__).resolve().parents[1]
def edit(path,a,b):
    p=root/path
    s=p.read_text()
    assert s.count(a)==1,(str(path),a[:120],s.count(a))
    p.write_text(s.replace(a,b,1))
rd=root/"src/systems/graphics/rendering"
interface=(rd/"interface_renderer3d.hpp").read_text()
body=interface.split("class Renderer3D : public Thread {",1)[1].split("protected:",1)[0]
methods=re.findall(r"(?:virtual\s+)?([\w:&]+)\s+(operator\(\)|\w+)\s*\((.*?)\)\s*=\s*0\s*;",body,re.S)
assert len(methods)>45, len(methods)
# Match operator() before the generic identifier alternative; otherwise its
# empty fallback body exits immediately and the context command waits forever.
assert sum(name == 'operator()' and not args.strip() for _,name,args in methods) == 1, 'Renderer thread entry was not parsed correctly'
special={
 "CreateContext":"w_=width; h_=height; b_=bpp; printf(\"[live init] virtual context ready %dx%d\\n\",w_,h_); fflush(stdout); return true;",
 "CreateView":"""View v{}; v.target=e_ViewRenderTarget_Context;
    v.x=int(x_percent*w_*0.01f); v.y=int(y_percent*h_*0.01f);
    v.width=std::max(1,int(width_percent*w_*0.01f)); v.height=std::max(1,int(height_percent*h_*0.01f));
    v.gBufferID=next_++; v.gBuffer_DepthTexID=next_++; v.gBuffer_AlbedoTexID=next_++;
    v.gBuffer_NormalTexID=next_++; v.gBuffer_AuxTexID=next_++; v.accumBufferID=next_++;
    v.accumBuffer_AccumTexID=next_++; v.accumBuffer_ModifierTexID=next_++;
    views.push_back(v); return int(views.size()-1);""",
 "GetView":"return views.at(viewID);",
 "CreateVertexBuffer":"VertexBufferID id; id.bufferID=next_++; id.vertexArrayID=next_++; id.elementArrayID=next_++; return id;",
 "GetContextSize":"width=w_; height=h_; bpp=b_;",
 "CreatePerspectiveMatrix":"Matrix4 m; m.ConstructProjection(fov_,aspectRatio,nearCap==-1?30.f:nearCap,farCap==-1?270.f:farCap); return m;",
 "CreateOrthoMatrix":"Matrix4 m; m.ConstructOrtho(left,right,bottom,top,nearCap==-1?30.f:nearCap,farCap==-1?270.f:farCap); return m;",
 "SetFOV":"fov_=angle;",
 "operator()":"""printf("[live init] renderer thread entered\\n"); fflush(stdout);
    // Keep SDL's platform initialization, but never create a GL context.
    const int video = SDL_Init(SDL_INIT_VIDEO);
    printf("[live init] SDL video init=%d (%s)\\n",video,SDL_GetError()); fflush(stdout);
    const int images = IMG_Init(IMG_INIT_JPG | IMG_INIT_PNG);
    printf("[live init] IMG init=%d\\n",images); fflush(stdout);
    SetState(e_ThreadState_Idle);
    bool first=true;
    while (true) {
      bool available=false;
      auto message=messageQueue.WaitForMessage(available,10);
      if (!available) continue;
      if (first) { printf("[live init] first renderer command %s\\n",message->GetName().c_str()); fflush(stdout); first=false; }
      SetState(e_ThreadState_Busy);
      bool keep=message->Handle(static_cast<Renderer3D*>(this));
      message.reset();
      SetState(e_ThreadState_Idle);
      if (!keep) break;
    }
    IMG_Quit();
    if (video==0) SDL_QuitSubSystem(SDL_INIT_VIDEO);"""
}
out=['#pragma once','#include "interface_renderer3d.hpp"','#include <SDL2/SDL_image.h>','#include <algorithm>','#include <cstdio>','namespace blunted {','class BridgeNullRenderer final : public Renderer3D {',' public:']
for ret,name,args in methods:
    # Keep the declarations' parameter names; omit defaults on overrides.
    args=re.sub(r'\s*=\s*[^,]+','',args)
    code=special.get(name)
    if code is None:
        code={"void":"","int":"return next_++;","bool":"return true;","float":"return 1.0f;"}.get(ret)
    assert code is not None,(ret,name)
    out.append(f"  {ret} {name}({args}) override {{ {code} }}")
out+=[' private:','  int w_=1280,h_=720,b_=32,next_=1;','  float fov_=40;','};','} // namespace blunted']
assert any("void operator()() override" in line and "renderer thread entered" in line and "messageQueue.WaitForMessage" in line for line in out), "Generated null renderer is missing its command loop"
(rd/"bridge_null_renderer.hpp").write_text("\n".join(out)+"\n")
edit("src/systems/graphics/graphics_system.cpp",'#include "graphics_system.hpp"','#include "graphics_system.hpp"\n#include "rendering/bridge_null_renderer.hpp"\n#include <cstdlib>')
edit("src/systems/graphics/graphics_system.cpp",'  if (config.Get("graphics3d_renderer", "opengl") == "opengl")\n    renderer3DTask = new OpenGLRenderer3D();','  if (std::getenv("SOCCERHYPE_LIVE")) {\n    printf("[live init] selecting null renderer\\\\n"); fflush(stdout);\n    renderer3DTask = new BridgeNullRenderer();\n  } else if (config.Get("graphics3d_renderer", "opengl") == "opengl")\n    renderer3DTask = new OpenGLRenderer3D();')
edit("src/systems/graphics/graphics_system.cpp",'#include <cstdlib>','#include <cstdlib>\n#include <cstdio>')
edit("src/systems/graphics/graphics_system.cpp",'  renderer3DTask->Run();','  if (std::getenv("SOCCERHYPE_LIVE")) { printf("[live init] starting renderer thread\\n"); fflush(stdout); }\n  renderer3DTask->Run();')
edit("src/systems/graphics/graphics_system.cpp",'  createContext->Wait();','  if (std::getenv("SOCCERHYPE_LIVE")) { printf("[live init] waiting for virtual context\\n"); fflush(stdout); }\n  createContext->Wait();\n  if (std::getenv("SOCCERHYPE_LIVE")) { printf("[live init] context acknowledged\\n"); fflush(stdout); }')
# Preserve the game task's animation/geometry updates, but avoid collecting/drawing GPU views.
edit("src/systems/graphics/graphics_task.cpp",'#include "graphics_task.hpp"','#include "graphics_task.hpp"\n#include <cstdlib>')
for name in ("GetPhase","ProcessPhase"):
    edit("src/systems/graphics/graphics_task.cpp",f"void GraphicsTask::{name}() {{",f"void GraphicsTask::{name}() {{\n  if (std::getenv(\"SOCCERHYPE_LIVE\")) return;")
# Snapshot is taken after each real engine tick, at most 20Hz.
edit("src/onthepitch/match.hpp","  void CaptureReplayFrame(unsigned long replayTime_ms);","  void CaptureReplayFrame(unsigned long replayTime_ms);\n  void PublishBridgeFrame();\n  unsigned long bridgeLast_ms=0;\n  unsigned int bridgeSequence=0;")
edit("src/onthepitch/match.cpp","#include <random>",'''#include <random>
#include <cstdlib>
#include <sstream>
#include <locale>
#include <mutex>
#include <cstring>
#include <cmath>
#include <cstdio>
#if defined(__linux__)
#include <sys/socket.h>
#include <netinet/in.h>
#include <unistd.h>
#endif

namespace {
std::mutex bridgeMutex;
std::string bridgeLatest;
#if defined(__linux__)
int bridgeSocket=-1;
#endif
}

// Copy-out API, no C++ object pointers cross the engine boundary.
// Returns byte count, 0 before kickoff, or negative required capacity.
extern "C" __attribute__((visibility("default"))) int soccerhype_snapshot(char* dst, int capacity) {
  std::lock_guard<std::mutex> lock(bridgeMutex);
  const int n=static_cast<int>(bridgeLatest.size());
  if (n==0) return 0;
  if (!dst || capacity<n+1) return -(n+1);
  std::memcpy(dst,bridgeLatest.data(),n);
  dst[n]=0;
  return n;
}''')
edit("src/onthepitch/match.cpp","  iterations.Lock();\n  iterations.data++;\n  iterations.Unlock();\n}\n\nvoid Match::PreparePutBuffers()",'''  if (std::getenv("SOCCERHYPE_LIVE") && !pause) PublishBridgeFrame();
  iterations.Lock();
  iterations.data++;
  iterations.Unlock();
}

void Match::PublishBridgeFrame() {
  const auto t=GetActualTime_ms();
  if (bridgeSequence && t<bridgeLast_ms+50) return;
  bridgeLast_ms=t;
  std::ostringstream o;
  o.imbue(std::locale::classic());
  o.precision(6);
  auto vec=[&](const Vector3& v) {
    o << '[';
    for (int k=0;k<3;++k) {
      if (k) o << ',';
      o << (std::isfinite(v.coords[k])?v.coords[k]:0);
    }
    o << ']';
  };
  o << "{\\"schema\\":1,\\"seq\\":" << bridgeSequence
    << ",\\"sim_ms\\":" << t << ",\\"match_ms\\":" << GetMatchTime_ms()
    << ",\\"score\\":[" << GetScore(0) << ',' << GetScore(1) << ']'
    << ",\\"in_play\\":" << (IsInPlay()?"true":"false")
    << ",\\"set_piece\\":" << (IsInSetPiece()?"true":"false")
    << ",\\"phase\\":" << static_cast<int>(GetMatchPhase())
    << ",\\"ball\\":{\\"pos\\":";
  vec(GetBall()->Predict(0));
  o << ",\\"vel\\":";
  vec(GetBall()->GetMovement());
  o << "},\\"players\\":[";
  bool first=true;
  for (int team=0;team<2;++team) {
    std::vector<Player*> active;
    GetActiveTeamPlayers(team,active);
    for (Player* p:active) {
      if (!first) o << ',';
      first=false;
      o << "{\\"id\\":" << p->GetID() << ",\\"team\\":" << team << ",\\"pos\\":";
      vec(p->GetPosition());
      o << ",\\"vel\\":";
      vec(p->GetMovement());
      o << ",\\"facing\\":";
      vec(p->GetBodyDirectionVec());
      o << ",\\"action\\":" << static_cast<int>(p->GetCurrentFunctionType())
        << ",\\"anim_frame\\":" << p->GetFrameNum();
      // Names are source paths, mirrored source paths, or generated descriptors.
      // Keep schema 1 and old fields intact for the Soccer Hype viewer.
      const Anim* current=p->GetCurrentAnim();
      if (current && current->anim) {
        std::string clip=current->anim->GetName();
        // Known names are ASCII paths/descriptors. Sanitize JSON delimiters.
        for (char& c:clip) {
          const unsigned char u=static_cast<unsigned char>(c);
          if (u<32 || u>=127 || u==34 || u==92) c='_';
        }
        o << ",\\"anim_clip\\":\\"" << clip << '"'
          << ",\\"anim_id\\":" << current->id
          << ",\\"anim_frames\\":" << current->anim->GetFrameCount();
      }
      o << '}';
    }
  }
  o << "]}";
  const std::string packet=o.str();
  {
    std::lock_guard<std::mutex> lock(bridgeMutex);
    bridgeLatest=packet;
  }
#if defined(__linux__)
  if (bridgeSocket<0) bridgeSocket=socket(AF_INET,SOCK_DGRAM,0);
  if (bridgeSocket>=0) {
    sockaddr_in address{};
    address.sin_family=AF_INET;
    address.sin_port=htons(47831);
    address.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    sendto(bridgeSocket,packet.data(),packet.size(),MSG_DONTWAIT,
           reinterpret_cast<sockaddr*>(&address),sizeof(address));
  }
#endif
  if (bridgeSequence==0 || bridgeSequence%200==0)
    printf("[live bridge] snapshot %u, sim %lu ms, bytes %zu\\n",bridgeSequence,t,packet.size());
  ++bridgeSequence;
}

void Match::PreparePutBuffers()''')
print("Headless renderer, live loopback and snapshot ABI prepared.")
