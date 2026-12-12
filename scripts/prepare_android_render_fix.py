#!/usr/bin/env python3
"""Android lab 0.4: GLES transfer and presentation correctness, no simulation changes.
Run after prepare_android_native.py in a fresh checkout.
"""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
renderer = root / "src/systems/graphics/rendering/opengl_renderer3d.cpp"
s = renderer.read_text()

def edit(old, new):
    global s
    assert s.count(old) == 1, ("Unexpected renderer source", old[:120], s.count(old))
    s = s.replace(old, new, 1)

edit("#include <cmath>", "#include <cmath>\n#include <cstring>\n#include <cstdio>")

# SDL_image can return indexed, RGB24, RGB888 (4 bytes), or other formats.
# Always provide the exact byte layout expected by ES and remove SDL row padding.
edit("namespace {\n\nSDL_Surface* CreateFallbackNoiseSurface()", """namespace {

void ReportAndroidGLErrors(const char* stage) {
  static std::map<std::string, unsigned> reports;
  GLenum err;
  while ((err = mapping.glGetError()) != GL_NO_ERROR) {
    if (reports[stage]++ < 8)
      printf("[GLES] %s error 0x%04x\\n", stage, static_cast<unsigned>(err));
  }
}

std::vector<Uint8> PackAndroidSurface(SDL_Surface* source, GLenum format) {
  const bool rgba = format == GL_RGBA;
  const bool red = format == GL_RED;
  const int channels = rgba ? 4 : (red ? 1 : 3);
  if (!rgba && !red && format != GL_RGB) {
    Log(e_FatalError, "AndroidGLES", "PackSurface", "Unsupported upload pixel format");
  }
  const Uint32 target = rgba ? SDL_PIXELFORMAT_RGBA32 : SDL_PIXELFORMAT_RGB24;
  SDL_Surface* converted = SDL_ConvertSurfaceFormat(source, target, 0);
  if (!converted)
    Log(e_FatalError, "AndroidGLES", "PackSurface", SDL_GetError());
  if (SDL_LockSurface(converted) != 0)
    Log(e_FatalError, "AndroidGLES", "PackSurface", SDL_GetError());
  const size_t row = static_cast<size_t>(source->w) * channels;
  std::vector<Uint8> packed(row * source->h);
  for (int y = 0; y < source->h; ++y) {
    const auto* input = static_cast<const Uint8*>(converted->pixels) +
                        static_cast<size_t>(y) * converted->pitch;
    auto* output = packed.data() + static_cast<size_t>(y) * row;
    if (red) {
      for (int x = 0; x < source->w; ++x) output[x] = input[x * 3];
    } else {
      std::memcpy(output, input, row);
    }
  }
  SDL_UnlockSurface(converted);
  SDL_FreeSurface(converted);
  return packed;
}

SDL_Surface* CreateFallbackNoiseSurface()""")

edit("""  SDL_LockSurface(source);
  mapping.glTexImage2D(GL_TEXTURE_2D, 0, GetGLInternalPixelFormat(internalPixelFormat), width,
                       height, 0, GetGLPixelFormat(pixelFormat), GL_UNSIGNED_BYTE, source->pixels);
  SDL_UnlockSurface(source);""", """  const GLenum uploadFormat = GetGLPixelFormat(pixelFormat);
  const auto packed = PackAndroidSurface(source, uploadFormat);
  mapping.glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
  mapping.glPixelStorei(GL_UNPACK_ROW_LENGTH, 0);
  mapping.glTexImage2D(GL_TEXTURE_2D, 0, GetGLInternalPixelFormat(internalPixelFormat), width,
                       height, 0, uploadFormat, GL_UNSIGNED_BYTE, packed.data());
  mapping.glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
  ReportAndroidGLErrors("resize texture");""")

edit("""  SDL_LockSurface(source);
  mapping.glTexSubImage2D(GL_TEXTURE_2D, 0, x, y, w, h, type2, GL_UNSIGNED_BYTE, source->pixels);
  SDL_UnlockSurface(source);""", """  const auto packed = PackAndroidSurface(source, type2);
  mapping.glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
  mapping.glPixelStorei(GL_UNPACK_ROW_LENGTH, 0);
  mapping.glTexSubImage2D(GL_TEXTURE_2D, 0, x, y, w, h, type2, GL_UNSIGNED_BYTE, packed.data());
  mapping.glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
  ReportAndroidGLErrors("update texture");""")

# The previous draw-range arguments were offsets, not min/max vertex indices.
# ES allows a driver to rely on the declared range, so use an ordinary indexed draw.
edit("""    mapping.glDrawRangeElements(GL_TRIANGLES, startIndex, startIndex + count, count,
                                GL_UNSIGNED_INT, BUFFER_OFFSET(startIndex * sizeof(unsigned int)));""",
     """    ::glDrawElements(GL_TRIANGLES, count, GL_UNSIGNED_INT,
                     BUFFER_OFFSET(startIndex * sizeof(unsigned int)));""")

# Check actual GPU program linkage, not just individual shader compilation.
edit("""  mapping.glLinkProgram(shader.programID);

  mapping.glUseProgram(shader.programID);""", """  mapping.glLinkProgram(shader.programID);
  GLint linked = GL_FALSE;
  ::glGetProgramiv(shader.programID, GL_LINK_STATUS, &linked);
  if (linked != GL_TRUE) {
    GLchar details[4096] = {};
    ::glGetProgramInfoLog(shader.programID, sizeof(details), nullptr, details);
    Log(e_FatalError, "AndroidGLES", "LinkShader", name + ": " + details);
  }
  printf("[GLES] linked shader %s\\n", name.c_str());

  mapping.glUseProgram(shader.programID);""")

edit("""  SDL_GL_SwapWindow(window);
}""", """  ReportAndroidGLErrors("before swap");
  SDL_GL_SwapWindow(window);
}""")
edit("""  mapping.glBindVertexArray(0);

  mapping.glEnable(GL_DEPTH_TEST);""", """  mapping.glBindVertexArray(0);
  ReportAndroidGLErrors("2D overlay");

  mapping.glEnable(GL_DEPTH_TEST);""")
edit("""  mapping.glDrawBuffers(static_cast<GLsizei>(targetAttachments.size()), targets.data());
}""", """  mapping.glDrawBuffers(static_cast<GLsizei>(targetAttachments.size()), targets.data());
  ReportAndroidGLErrors("draw buffers");
}""")
edit("""  mapping.glClearColor(0, 0, 0, 0);""", """  mapping.glClearColor(0, 0, 0, 1);""")
edit("""  return true;
}

void OpenGLRenderer3D::Exit()""", """  ReportAndroidGLErrors("context setup");
  return true;
}

void OpenGLRenderer3D::Exit()""")
renderer.write_text(s)

# Mobile texture samplers need explicit precision; initialize all MRT output channels.
shaders = root / "data/media/shaders"
for p in sorted(shaders.glob("*.frag")):
    src = p.read_text()
    assert "#version 300 es" in src, p
    src = src.replace("precision highp float;", "precision highp float;\nprecision highp sampler2D;", 1)
    if p.name == "ambient.frag":
        old = "  stdout1.r = GetEdge(texCoord); // AA\n  stdout1.g = SSAO;"
        assert src.count(old) == 1
        src = src.replace(old, "  stdout1 = vec4(GetEdge(texCoord), SSAO, 0.0, 1.0);")
    if p.name == "postprocess.frag":
        old = "  stdout = vec4(fragColor, 0);"
        assert src.count(old) == 1
        src = src.replace(old, "  stdout = vec4(fragColor, 1.0);")
    p.write_text(src)
print("Android 0.4 renderer corrections applied.")
