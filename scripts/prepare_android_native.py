#!/usr/bin/env python3
"""Prepare an Android-only build tree. No football simulation files are changed."""
from pathlib import Path
import json
import re

root = Path(__file__).resolve().parents[1]
renderer = root / "src/systems/graphics/rendering"

def replace(s, old, new):
    if old not in s:
        raise RuntimeError("Upstream source changed: " + old[:120])
    return s.replace(old, new, 1)

# Android defines __linux__ but bionic does not expose pthread_setaffinity_np.
# This is a disabled-by-default debug CPU-pinning path, not worker scheduling.
p = root / "src/framework/workerthread.cpp"
s = p.read_text()
s = replace(s, "#ifdef __linux__", "#if defined(__linux__) && !defined(__ANDROID__)")
p.write_text(s)

p = renderer / "sdl_glfuncs.h"
s = p.read_text()
# Legacy fixed-function entries are not available in an ES 3 context.
legacy = set("""glBegin glEnd glColor3f glColor4f glColorMaterial glBindFragDataLocation
glClientActiveTexture glLightfv glLoadIdentity glLoadMatrixf glMaterialfv glMateriali
glMatrixMode glNormal3f glOrtho glPolygonMode glPopAttrib glPopClientAttrib
glPopMatrix glPushAttrib glPushClientAttrib glPushMatrix glShadeModel glTexCoord2f
glTexCoord3f glTexEnvf glTranslatef glVertex2f glVertex2i glVertex3f""".split())
s = "\n".join(line for line in s.splitlines()
              if not (re.match(r"SDL_PROC\([^,]+,\s*(\w+),", line) and
                      re.match(r"SDL_PROC\([^,]+,\s*(\w+),", line)[1] in legacy)) + "\n"
s = replace(s, "SDL_PROC(void,glClearDepth,(GLclampd))", "SDL_PROC(void,glClearDepthf,(GLfloat))")
s = replace(s, "SDL_PROC(void,glUnmapBuffer,(GLenum target))", "SDL_PROC(GLboolean,glUnmapBuffer,(GLenum target))")
p.write_text(s)

p = renderer / "opengl_renderer3d.cpp"
s = p.read_text()
s = replace(s, "#include <SDL2/SDL_opengl.h>", "#include <GLES3/gl3.h>\n#include <GLES2/gl2ext.h>\n#ifndef APIENTRY\n#define APIENTRY GL_APIENTRY\n#endif")
s = replace(s, "  SDL_GL_SetAttribute(SDL_GL_RED_SIZE, 8);", """  SDL_GL_SetAttribute(SDL_GL_CONTEXT_PROFILE_MASK, SDL_GL_CONTEXT_PROFILE_ES);
  SDL_GL_SetAttribute(SDL_GL_CONTEXT_MAJOR_VERSION, 3);
  SDL_GL_SetAttribute(SDL_GL_CONTEXT_MINOR_VERSION, 0);
  SDL_GL_SetAttribute(SDL_GL_RED_SIZE, 8);""")
s = replace(s, "  mapping.glClearDepth(1.0);", "  mapping.glClearDepthf(1.0f);")
s = s.replace("  mapping.glDisable(GL_MULTISAMPLE);", "  // ES manages multisampling through the context configuration.")
# These fixed-function compatibility methods have no live renderer callers.
for line in [
    "  mapping.glColor4f(color.coords[0], color.coords[1], color.coords[2], alpha);",
    "  mapping.glClientActiveTexture(GL_TEXTURE0 + (GLuint)textureUnit);",
    "  mapping.glPushAttrib((GLbitfield)attr);",
    "  mapping.glPopAttrib();",
]:
    s = replace(s, line, "  // Unused desktop fixed-function compatibility entry.")
# Shader outputs have explicit layout(location=...) in the ES shaders.
s, n = re.subn(r"^\s*mapping\.glBindFragDataLocation\([^\n]+\);\n", "\n", s, flags=re.M)
assert n >= 6, n
# ES requires GL_FALSE and a physically transposed matrix.
s = replace(s, "  mapping.glUniformMatrix4fv(location, 1, true, (float*)mat.elements);  // true == transposed",
            "  const Matrix4 transposed = mat.GetTransposed();\n  mapping.glUniformMatrix4fv(location, 1, GL_FALSE, transposed.elements);")
s = s.replace("format = GL_RGB16;", "format = GL_RGB8;")
s = s.replace("format = GL_RGBA16;", "format = GL_RGBA8;")
s = s.replace("format = GL_DEPTH_COMPONENT32;", "format = GL_DEPTH_COMPONENT24;")
s = s.replace("format = GL_ALPHA;", "format = GL_RED;")
s = s.replace("target = GL_FRONT_LEFT;", "target = GL_BACK;").replace("target = GL_BACK_LEFT;", "target = GL_BACK;")
s = replace(s, """    mapping.glTexImage2D(GL_TEXTURE_2D, 0, GetGLInternalPixelFormat(internalPixelFormat), width,
                         height, 0, GetGLPixelFormat(pixelFormat), GL_UNSIGNED_BYTE, nullptr);""",
"""    GLenum dataType = GL_UNSIGNED_BYTE;
    const GLenum internalFormat = GetGLInternalPixelFormat(internalPixelFormat);
    if (internalFormat == GL_DEPTH_COMPONENT16) dataType = GL_UNSIGNED_SHORT;
    else if (internalFormat == GL_DEPTH_COMPONENT24 || internalFormat == GL_DEPTH_COMPONENT)
      dataType = GL_UNSIGNED_INT;
    else if (internalFormat == GL_DEPTH_COMPONENT32F || internalFormat == GL_RGBA32F)
      dataType = GL_FLOAT;
    else if (internalFormat == GL_RGBA16F) dataType = GL_HALF_FLOAT;
    mapping.glTexImage2D(GL_TEXTURE_2D, 0, internalFormat, width,
                         height, 0, GetGLPixelFormat(pixelFormat), dataType, nullptr);""")
# sRGB framebuffer conversion is automatic for sRGB attachments in core ES.
s, n = re.subn(r"void OpenGLRenderer3D::SetFramebufferGammaCorrection\(bool onOff\) \{.*?\n\}",
              "void OpenGLRenderer3D::SetFramebufferGammaCorrection(bool onOff) {\n  // ES core converts sRGB framebuffer attachments automatically.\n}", s, flags=re.S)
assert n == 1
# Optional anisotropic filtering is disabled for the first compatibility build.
s = replace(s, "  mapping.glGetFloatv(GL_MAX_TEXTURE_MAX_ANISOTROPY_EXT, &largest_supported_anisotropy);",
            "  largest_supported_anisotropy = 1;")
s, n = re.subn(r"void OpenGLRenderer3D::SetMaxAnisotropy\(\) \{.*?\n\}",
              "void OpenGLRenderer3D::SetMaxAnisotropy() {\n  // Optional extension deliberately disabled in baseline ES build.\n}", s, flags=re.S)
assert n == 1
# ES guarantees RGBA/UNSIGNED_BYTE reads, not RGB/UNSIGNED_BYTE.
s = replace(s, "    GLubyte pixel[3];", "    GLubyte pixel[4];")
s = replace(s, "mapping.glReadPixels(x, y, 1, 1, GL_RGB, GL_UNSIGNED_BYTE, (void*)pixel);",
            "mapping.glReadPixels(x, y, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, (void*)pixel);")
s = replace(s, "  CaptureFrame();", "  // Desktop diagnostic RGB frame capture disabled for ES.")
p.write_text(s)

# Reuse the same six shader programs, translated only for GLSL ES syntax.
shaders = root / "data/media/shaders"
files = sorted([*shaders.glob("*.vert"), *shaders.glob("*.frag")])
assert len(files) == 12, len(files)
for p in files:
    src = p.read_text()
    src = replace(src, "#version 150", "#version 300 es\nprecision highp float;\nprecision highp int;\nprecision highp sampler2DShadow;")
    src = re.sub(r"\btexture2D\s*\(", "texture(", src)
    if p.suffix == ".frag":
        src = re.sub(r"^out vec4 stdout(\d*);",
                     lambda m: f"layout(location = {m[1] or 0}) out vec4 stdout{m[1]};",
                     src, flags=re.M)
    src = re.sub(r"\bsample\b", "samplePos", src)
    src = src.replace(" * 2 - 1", " * 2.0 - 1.0").replace(" / 3);", " / 3.0);")
    src = re.sub(r"(-?1) / (contextWidth|contextHeight)", r"\1.0 / \2", src)
    src = src.replace("SSAO_kernelSize * 1.0f", "float(SSAO_kernelSize) * 1.0f")
    p.write_text(src)

p = root / "vcpkg.json"
manifest = json.loads(p.read_text())
manifest["dependencies"] = [d for d in manifest["dependencies"] if d not in ("opengl", "openal-soft")]
p.write_text(json.dumps(manifest, indent=2) + "\n")

p = root / "CMakeLists.txt"
s = p.read_text()
s = replace(s, "  find_package(OpenGL REQUIRED)", """  find_library(GF_GLES_LIBRARY GLESv3 REQUIRED)
  add_library(OpenGL::GL UNKNOWN IMPORTED)
  set_target_properties(OpenGL::GL PROPERTIES IMPORTED_LOCATION "${GF_GLES_LIBRARY}")
  set(OPENGL_INCLUDE_DIR "")""".replace(r"\$", "$"))
# This initial target is a native shared library, not a packaged Android app.
s = replace(s, "  add_executable(gameplayfootball ${CORE_SOURCES} ${CORE_HEADERS})".replace(r"\$", "$"),
            """  add_library(gameplayfootball SHARED ${CORE_SOURCES} ${CORE_HEADERS})
  set_target_properties(gameplayfootball PROPERTIES OUTPUT_NAME main)
  set(CMAKE_POSITION_INDEPENDENT_CODE ON)""".replace(r"\$", "$"))
s = replace(s, "# Source files\ninclude(sources.cmake)", '# Source files\ninclude_directories(SYSTEM "${VCPKG_INSTALLED_DIR}/${VCPKG_TARGET_TRIPLET}/include")\ninclude(sources.cmake)')
s = replace(s, "set(CMAKE_CXX_STANDARD 17)", "set(CMAKE_POSITION_INDEPENDENT_CODE ON)\nset(CMAKE_CXX_STANDARD 17)")
s = replace(s, "  if(GF_SDL2MAIN_TARGET AND NOT WIN32)", "  if(GF_SDL2MAIN_TARGET AND NOT WIN32 AND NOT ANDROID)")
s = replace(s, "  find_package(OpenAL QUIET)", "  # First Android build uses the existing NullAudioRenderer.")
s = replace(s, "    RUNTIME DESTINATION bin", "    RUNTIME DESTINATION bin\n    LIBRARY DESTINATION lib")
p.write_text(s)
p = root / "src/main.cpp"
s = p.read_text()
s = replace(s, "int main(int argc, const char** argv) {", "static int LeagueMain(int argc, const char** argv) {")
# SDLActivity will later unpack runtime assets into app-private storage and set cwd.
s = replace(s, "  if (argc > 0) {", "  if (false && argc > 0) {")
s += """
extern "C" __attribute__((visibility("default"))) int SDL_main(int argc, char** argv) {
  std::vector<const char*> args;
  for (int i = 0; i < argc; ++i) args.push_back(argv[i]);
  args.push_back(nullptr);
  return LeagueMain(argc, args.data());
}
"""
s = replace(s, "#include <cstdlib>", "#include <cstdlib>\n#include <vector>")
p.write_text(s)
print("Prepared Android renderer, 12 shaders, dependencies and SDL entry point.")
