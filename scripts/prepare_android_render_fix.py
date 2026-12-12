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


# Android 0.5: match upload format to texture storage, not the SDL alpha flag.
# The desktop permits conversions that ES rejects with GL_INVALID_OPERATION.
s = renderer.read_text()
edit("int OpenGLRenderer3D::CreateTexture(e_InternalPixelFormat internalPixelFormat,", """namespace {
std::map<GLuint, GLenum> androidUploadFormats;

GLenum AndroidUploadFormat(GLenum internal, GLenum fallback) {
  switch (internal) {
    case GL_RGB8:
    case GL_SRGB8: return GL_RGB;
    case GL_RGBA8:
    case GL_SRGB8_ALPHA8:
    case GL_RGBA4:
    case GL_RGB5_A1:
    case GL_RGBA16F:
    case GL_RGBA32F: return GL_RGBA;
    default: return fallback;
  }
}
}

int OpenGLRenderer3D::CreateTexture(e_InternalPixelFormat internalPixelFormat,""")
edit("""    mapping.glTexImage2D(GL_TEXTURE_2D, 0, internalFormat, width,
                         height, 0, GetGLPixelFormat(pixelFormat), dataType, nullptr);""",
     """    const GLenum uploadFormat = AndroidUploadFormat(internalFormat, GetGLPixelFormat(pixelFormat));
    androidUploadFormats[texID] = uploadFormat;
    ReportAndroidGLErrors("before texture allocation");
    mapping.glTexImage2D(GL_TEXTURE_2D, 0, internalFormat, width,
                         height, 0, uploadFormat, dataType, nullptr);
    GLenum allocationError = mapping.glGetError();
    if (allocationError != GL_NO_ERROR) {
      printf("[GLES] alloc id=%u internal=0x%x format=0x%x type=0x%x %dx%d error=0x%x\\n",
             texID, internalFormat, uploadFormat, dataType, width, height, allocationError);
    }""")
edit("""  const GLenum uploadFormat = GetGLPixelFormat(pixelFormat);
  const auto packed = PackAndroidSurface(source, uploadFormat);""",
     """  const GLenum uploadFormat = AndroidUploadFormat(GetGLInternalPixelFormat(internalPixelFormat),
                                                   GetGLPixelFormat(pixelFormat));
  androidUploadFormats[textureID] = uploadFormat;
  ReportAndroidGLErrors("before resize");
  const auto packed = PackAndroidSurface(source, uploadFormat);""")
edit("""  GLint type2 = (alpha) ? GL_RGBA : GL_RGB;""",
     """  const auto formatIt = androidUploadFormats.find(textureID);
  const GLenum type2 = formatIt == androidUploadFormats.end()
      ? (alpha ? GL_RGBA : GL_RGB) : formatIt->second;
  ReportAndroidGLErrors("before texture update");""")
edit("""  ReportAndroidGLErrors("update texture");""", """  const GLenum updateError = mapping.glGetError();
  if (updateError != GL_NO_ERROR) {
    static unsigned failures = 0;
    if (failures++ < 24)
      printf("[GLES] upload id=%d format=0x%x source=0x%x %dx%d pitch=%d error=0x%x\\n",
             textureID, type2, source->format->format, w, h, source->pitch, updateError);
  }""")
edit("""  mapping.glDeleteTextures(1, &texID);""", """  androidUploadFormats.erase(texID);
  mapping.glDeleteTextures(1, &texID);""")
edit("""  mapping.glDrawBuffers(static_cast<GLsizei>(targetAttachments.size()), targets.data());
  ReportAndroidGLErrors("draw buffers");""", """  ReportAndroidGLErrors("before draw buffers");
  mapping.glDrawBuffers(static_cast<GLsizei>(targetAttachments.size()), targets.data());
  GLenum error = mapping.glGetError();
  if (error != GL_NO_ERROR) {
    static unsigned failures = 0;
    if (failures++ < 12) {
      GLint framebuffer = 0;
      mapping.glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &framebuffer);
      printf("[GLES] draw buffers fbo=%d count=%zu error=0x%x targets=", framebuffer, targets.size(), error);
      for (GLenum target : targets) printf(" 0x%x", target);
      printf("\\n");
    }
  }""")
# Ensure the lighting shader uses the same attribute slot as the quad.
import re
s, n = re.subn(r'  if \(name == "lighting"\) \{\s*\}\n  if \(name == "postprocess"\)', '  if (name == "lighting") {\n    mapping.glBindAttribLocation(shader.programID, 0, "position");\n  }\n  if (name == "postprocess")', s, count=1)
assert n == 1, "lighting attribute block"
edit("""void OpenGLRenderer3D::UseShader(const std::string& name) {
  std::map""", """void OpenGLRenderer3D::UseShader(const std::string& name) {
  if (currentShader != shaders.end())
    ReportAndroidGLErrors(currentShader->first.c_str());
  std::map""")
renderer.write_text(s)

# Diagnostic views: 0 original; 1 raw geometry/albedo; 2 lighting buffer;
# 3 SSAO modifier. Optional file in app-private runtime directory.
p = root / "src/systems/graphics/rendering/r3d_messages.cpp"
src = p.read_text()
def message_edit(old, new):
    global src
    assert src.count(old) == 1, (old[:100], src.count(old))
    src = src.replace(old, new, 1)
message_edit('#include "r3d_messages.hpp"', '#include "r3d_messages.hpp"\n#include <fstream>')
message_edit('  renderer->UseShader("postprocess");', '''  renderer->UseShader("postprocess");
  static const int labDebugMode = []() {
    int mode = 0;
    std::ifstream input("render_debug.txt");
    if (!(input >> mode) || mode < 0 || mode > 3) mode = 0;
    printf("[GLES] render debug mode %d\\n", mode);
    return mode;
  }();
  renderer->SetUniformInt("postprocess", "labDebugMode", labDebugMode);''')
message_edit('  renderer->BindTexture(view.accumBuffer_AccumTexID);',
             '  renderer->BindTexture(labDebugMode == 1 ? view.gBuffer_AlbedoTexID : view.accumBuffer_AccumTexID);')
p.write_text(src)

p = shaders / "postprocess.frag"
src = p.read_text()
assert src.count("uniform float fogScale;") == 1
src = src.replace("uniform float fogScale;", "uniform float fogScale;\nuniform int labDebugMode;")
old = "  vec3 base = accum.rgb;"
assert src.count(old) == 1
src = src.replace(old, """  if (labDebugMode == 1 || labDebugMode == 2) {
    stdout = vec4(pow(clamp(accum.rgb, 0.0, 1.0), vec3(1.0 / 2.2)), 1.0);
    return;
  }
  if (labDebugMode == 3) {
    stdout = vec4(vec3(texture(map_modifier, texCoord).g), 1.0);
    return;
  }
  vec3 base = accum.rgb;""")
p.write_text(src)
print("Android 0.5 storage format and diagnostic views prepared.")
