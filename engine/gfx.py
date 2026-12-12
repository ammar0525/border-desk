"""2D renderer on modern OpenGL (3.3 core: shaders, VBO, FBO).

Frame flow:
  begin_frame()  -> bind an offscreen framebuffer (multisampled if supported)
  draw calls     -> shapes and text become triangles collected on the CPU
  flush()        -> one VBO upload + one glDrawArrays through the scene shader
  present()      -> resolve MSAA, run the post-process shader to the window

Vertex layout (8 floats): x, y, u, v, r, g, b, a.
The u coordinate also selects a material in the scene shader:
  u < 2   normal: sample the atlas (font glyphs or the solid white cell)
  u >= 2  paper:  procedural fibre grain, (u,v)-2 = object-local pos / 1000
  u >= 4  wood:   procedural wood grain,  (u,v)-4 = object-local pos / 1000
"""
import ctypes
import math

import numpy as np
from OpenGL import GL as gl
from OpenGL.GL.shaders import compileProgram, compileShader

from engine.font import GLYPHS, VECTOR

GW, GH = 5, 7     # glyph size in font units (one unit = one pixel at text scale 1)
ADV = 6           # horizontal advance per char (units)
LINE = 9          # line height (units)
PAD = 1           # empty units round each glyph in the atlas (room for the distance field)
RES = 8           # atlas texels per font unit
STROKE = 0.44     # pen radius in font units
SPREAD = 1.0      # distance (units) covered by the 0..1 range of the field

VW, VH = 1280, 800   # virtual canvas the game draws on

SCENE_VERT = """
#version 330 core
layout(location = 0) in vec2 a_pos;
layout(location = 1) in vec2 a_uv;
layout(location = 2) in vec4 a_col;
uniform mat4 u_proj;
out vec2 v_uv;
out vec4 v_col;
void main() {
    v_uv = a_uv;
    v_col = a_col;
    gl_Position = u_proj * vec4(a_pos, 0.0, 1.0);
}
"""

SCENE_FRAG = """
#version 330 core
in vec2 v_uv;
in vec4 v_col;
uniform sampler2D u_tex;
out vec4 frag;

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash(i), b = hash(i + vec2(1.0, 0.0));
    float c = hash(i + vec2(0.0, 1.0)), d = hash(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

void main() {
    if (v_uv.x >= 10.0) {                      // brushed metal
        vec2 p = (v_uv - 10.0) * 1000.0;
        float streak = vnoise(vec2(p.x * 0.015, p.y * 1.7)) * 0.6 + vnoise(vec2(p.x * 0.004, p.y * 0.35)) * 0.4;
        float speck = hash(floor(p * 0.7)) * 0.04;
        frag = vec4(v_col.rgb * (0.86 + 0.20 * streak + speck), v_col.a);
        return;
    }
    if (v_uv.x >= 8.0) {                       // soft glow / blurred blob: light pools, shadows
        float r = length((v_uv - 9.0) / 0.98);
        float a = pow(1.0 - smoothstep(0.0, 1.0, r), 1.6);
        frag = vec4(v_col.rgb, v_col.a * a);
        return;
    }
    if (v_uv.x >= 6.0) {                       // lit ellipse: shaded like a rounded form
        vec2 l = (v_uv - 7.0) / 0.98;
        float r = length(l);
        float aa = max(fwidth(r), 1e-4);
        float a = 1.0 - smoothstep(1.0 - aa * 1.5, 1.0, r);
        vec3 n = vec3(l, sqrt(max(0.0, 1.0 - r * r)));
        vec3 L = normalize(vec3(-0.45, -0.60, 0.68));      // the booth lamp: up and to the left
        float diff = max(dot(n, L), 0.0);
        float shade = 0.70 + 0.38 * diff;
        shade *= 1.0 - 0.16 * smoothstep(0.70, 1.0, r);    // forms turn away at the edge
        float spec = pow(max(reflect(-L, n).z, 0.0), 20.0) * 0.07;
        frag = vec4(v_col.rgb * shade + spec, v_col.a * a);
        return;
    }
    if (v_uv.x >= 4.0) {                       // wood
        vec2 p = (v_uv - 4.0) * 1000.0;
        float warp = vnoise(p * vec2(0.004, 0.02)) * 6.0;
        float rings = vnoise(vec2(p.x * 0.006, (p.y + warp) * 0.22));
        float fine = vnoise(vec2(p.x * 0.05, p.y * 1.1));
        float n = rings * 0.7 + fine * 0.3;
        frag = vec4(v_col.rgb * (0.80 + 0.34 * n), v_col.a);
    } else if (v_uv.x >= 2.0) {                // paper
        vec2 p = (v_uv - 2.0) * 1000.0;
        float n = vnoise(p * 0.08) * 0.45 + vnoise(p * 0.45) * 0.35 + hash(floor(p)) * 0.20;
        float fibre = vnoise(vec2(p.x * 0.9, p.y * 0.07));
        frag = vec4(v_col.rgb * (0.935 + 0.075 * n + 0.02 * fibre), v_col.a);
    } else {
        // the atlas alpha is a distance field (0.5 = the edge of a letter stroke; solid
        // shapes sample a cell that is 1.0 everywhere). Small text is drawn a little bolder.
        float d = texture(u_tex, v_uv).a;
        float w = max(fwidth(d), 1e-4);
        float edge = 0.5 - clamp(w * 0.9, 0.0, 0.16);
        float a = smoothstep(edge - w, edge + w, d);
        frag = vec4(v_col.rgb, v_col.a * a);
    }
}
"""

POST_VERT = """
#version 330 core
out vec2 v_uv;
void main() {
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);   // fullscreen triangle
    v_uv = p;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""

POST_FRAG = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_scene;
uniform vec2 u_res;
uniform float u_time;
uniform float u_flash;
uniform float u_fx;
uniform int u_cb;          // colour-blind mode: 0 off, 1 deuteranopia, 2 protanopia, 3 tritanopia
out vec4 frag;

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

// Daltonization: simulate how the colour-blind eye sees the image (in LMS cone space),
// take the information that is lost, and shift it into channels that eye can still tell apart.
vec3 daltonize(vec3 c) {
    if (u_cb == 0) return c;
    vec3 lms = vec3(17.8824 * c.r + 43.5161 * c.g + 4.11935 * c.b,
                    3.45565 * c.r + 27.1554 * c.g + 3.86714 * c.b,
                    0.0299566 * c.r + 0.184309 * c.g + 1.46709 * c.b);
    vec3 sim = lms;
    if (u_cb == 1) sim.y = 0.494207 * lms.x + 1.24827 * lms.z;                 // no M cones
    else if (u_cb == 2) sim.x = 2.02344 * lms.y - 2.52581 * lms.z;            // no L cones
    else sim.z = -0.395913 * lms.x + 0.801109 * lms.y;                        // no S cones
    vec3 rgb = vec3(0.0809444479 * sim.x - 0.130504409 * sim.y + 0.116721066 * sim.z,
                    -0.0102485335 * sim.x + 0.0540193266 * sim.y - 0.113614708 * sim.z,
                    -0.000365296938 * sim.x - 0.00412161469 * sim.y + 0.693511405 * sim.z);
    vec3 err = c - rgb;
    return clamp(c + vec3(0.0, 0.7 * err.r + err.g, 0.7 * err.r + err.b), 0.0, 1.0);
}

void main() {
    vec2 uv = v_uv;
    if (u_fx < 0.5) {
        frag = vec4(daltonize(texture(u_scene, uv).rgb), 1.0);
        return;
    }
    vec2 d = uv - 0.5;
    float r2 = dot(d, d);

    // a lens: very slight colour fringing toward the edges
    vec2 off = d * r2 * 0.004;
    vec3 col;
    col.r = texture(u_scene, uv + off).r;
    col.g = texture(u_scene, uv).g;
    col.b = texture(u_scene, uv - off).b;

    // soft bloom: bright things (lamps, paper in the light) bleed a little light
    vec2 px = 1.0 / u_res;
    vec3 bloom = vec3(0.0);
    for (int i = 0; i < 12; i++) {
        float a = 6.2831853 * float(i) / 12.0;
        float rad = (i % 2 == 0) ? 3.0 : 7.0;
        bloom += max(texture(u_scene, uv + vec2(cos(a), sin(a)) * px * rad).rgb - 0.62, 0.0);
    }
    col += bloom / 12.0 * 0.55;

    // filmic contrast: deeper shadows, softer highlights
    col = mix(col, col * col * (3.0 - 2.0 * col), 0.30);

    // the faintest scanlines (3 window pixels per line)
    float s = 0.5 + 0.5 * sin(gl_FragCoord.y * 2.0943951);
    col *= 1.0 - 0.018 * s;

    // warm, slightly faded print
    col = mix(col, col * vec3(1.03, 1.0, 0.94), 0.6);
    col = col * 0.96 + 0.02;

    // vignette
    float vig = smoothstep(0.85, 0.25, sqrt(r2) * 1.15);
    col *= mix(0.70, 1.0, vig);

    // animated film grain
    float grain = hash(gl_FragCoord.xy + fract(u_time * 7.3) * 113.0) - 0.5;
    col += grain * 0.018;

    // red pulse from the edges when a citation prints
    // (above 1 the red floods in from the edges to the whole screen: the day 3 attack)
    float fl = min(0.85, u_flash * 0.45) * mix(1.0 - vig * 0.75, 1.0, clamp(u_flash - 1.0, 0.0, 1.0));
    col = mix(col, vec3(0.85, 0.08, 0.06), fl);

    frag = vec4(daltonize(col), 1.0);
}
"""


def rgba(c):
    if len(c) == 4:
        return c
    return (c[0], c[1], c[2], 1.0)


def ortho(l, r, b, t):
    return np.array([[2 / (r - l), 0, 0, -(r + l) / (r - l)],
                     [0, 2 / (t - b), 0, -(t + b) / (t - b)],
                     [0, 0, -1, 0],
                     [0, 0, 0, 1]], dtype=np.float32)


class Renderer:
    def __init__(self, win_w=VW, win_h=VH, view=None):
        """view = (x, y, w, h): the letterboxed area of the window the game fills."""
        self.parts = []
        self.ox = 0.0
        self.oy = 0.0
        self.sc = 1.0
        self._offsets = []
        self.text_cache = {}
        self.colour_mode = 0          # colour-blind correction in the post shader (0 = off)
        self.win_w, self.win_h = win_w, win_h
        self.view = view or (0, 0, win_w, win_h)
        self.w, self.h = self.view[2], self.view[3]   # offscreen scene size
        self._build_atlas()
        self._build_programs()
        self._build_targets()

    # ------------------------------------------------------------- pipeline
    def _build_programs(self):
        self.scene_prog = compileProgram(compileShader(SCENE_VERT, gl.GL_VERTEX_SHADER),
                                         compileShader(SCENE_FRAG, gl.GL_FRAGMENT_SHADER))
        self.post_prog = compileProgram(compileShader(POST_VERT, gl.GL_VERTEX_SHADER),
                                        compileShader(POST_FRAG, gl.GL_FRAGMENT_SHADER))
        # scene geometry: one streamed VBO
        self.vao = gl.glGenVertexArrays(1)
        self.vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        stride = 8 * 4
        for loc, size, offset in ((0, 2, 0), (1, 2, 8), (2, 4, 16)):
            gl.glEnableVertexAttribArray(loc)
            gl.glVertexAttribPointer(loc, size, gl.GL_FLOAT, gl.GL_FALSE, stride, ctypes.c_void_p(offset))
        gl.glBindVertexArray(0)
        # the post pass builds its triangle from gl_VertexID; core profile still needs a VAO
        self.post_vao = gl.glGenVertexArrays(1)

        gl.glUseProgram(self.scene_prog)
        gl.glUniformMatrix4fv(gl.glGetUniformLocation(self.scene_prog, 'u_proj'), 1, gl.GL_TRUE,
                              ortho(0, VW, VH, 0))
        gl.glUniform1i(gl.glGetUniformLocation(self.scene_prog, 'u_tex'), 0)
        gl.glUseProgram(self.post_prog)
        self.u_post = {n: gl.glGetUniformLocation(self.post_prog, n)
                       for n in ('u_scene', 'u_res', 'u_time', 'u_flash', 'u_fx', 'u_cb')}
        gl.glUniform1i(self.u_post['u_scene'], 0)

    def _build_targets(self):
        w, h = self.w, self.h
        # resolved scene texture, read by the post pass
        self.scene_tex = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.scene_tex)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, w, h, 0, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
        for p, v in ((gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR), (gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR),
                     (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE), (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, p, v)
        self.scene_fbo = gl.glGenFramebuffers(1)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.scene_fbo)
        gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D,
                                  self.scene_tex, 0)
        # multisampled target for smooth shape edges, resolved into scene_tex
        self.ms_fbo = None
        self.ms_rb = None
        samples = min(4, int(gl.glGetIntegerv(gl.GL_MAX_SAMPLES)))
        if samples > 1:
            rb = gl.glGenRenderbuffers(1)
            gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, rb)
            gl.glRenderbufferStorageMultisample(gl.GL_RENDERBUFFER, samples, gl.GL_RGBA8, w, h)
            fbo = gl.glGenFramebuffers(1)
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
            gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_RENDERBUFFER, rb)
            if gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER) == gl.GL_FRAMEBUFFER_COMPLETE:
                self.ms_fbo = fbo
                self.ms_rb = rb
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    def resize(self, win_w, win_h, view):
        """The window changed size (resized, maximised, restored): rebuild the offscreen targets
        at the new size so the scene stays sharp."""
        self.win_w, self.win_h = win_w, win_h
        self.view = view
        if (view[2], view[3]) == (self.w, self.h):
            return                                     # same scene size, just moved
        gl.glDeleteFramebuffers(2 if self.ms_fbo else 1,
                                [self.scene_fbo] + ([self.ms_fbo] if self.ms_fbo else []))
        gl.glDeleteTextures([self.scene_tex])
        if self.ms_rb:
            gl.glDeleteRenderbuffers(1, [self.ms_rb])
        self.w, self.h = view[2], view[3]
        self._build_targets()

    def begin_frame(self):
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.ms_fbo or self.scene_fbo)
        gl.glViewport(0, 0, self.w, self.h)
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        gl.glClearColor(0.05, 0.05, 0.05, 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)

    def present(self, time=0.0, flash=0.0, fx=True):
        """Resolve the scene and draw it to the window through the post shader."""
        w, h = self.w, self.h
        if self.ms_fbo:
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, self.ms_fbo)
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, self.scene_fbo)
            gl.glBlitFramebuffer(0, 0, w, h, 0, 0, w, h, gl.GL_COLOR_BUFFER_BIT, gl.GL_NEAREST)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glViewport(0, 0, self.win_w, self.win_h)
        gl.glClearColor(0.0, 0.0, 0.0, 1.0)            # black letterbox bars
        gl.glClear(gl.GL_COLOR_BUFFER_BIT)
        vx, vy, _, _ = self.view
        gl.glViewport(vx, self.win_h - vy - h, w, h)   # GL counts y from the bottom
        gl.glDisable(gl.GL_BLEND)
        gl.glUseProgram(self.post_prog)
        gl.glUniform2f(self.u_post['u_res'], w, h)
        gl.glUniform1f(self.u_post['u_time'], time % 1000.0)
        gl.glUniform1f(self.u_post['u_flash'], flash)
        gl.glUniform1f(self.u_post['u_fx'], 1.0 if fx else 0.0)
        gl.glUniform1i(self.u_post['u_cb'], int(self.colour_mode))
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.scene_tex)
        gl.glBindVertexArray(self.post_vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        gl.glBindVertexArray(0)

    # ------------------------------------------------------------------ atlas
    @staticmethod
    def glyph_strokes(rows):
        """Turn a 5x7 pixel glyph into pen strokes: segments between neighbouring ink pixels.
        Diagonal neighbours are joined only where no corner pixel already joins them, so
        staircases become clean diagonals and corners become rounded turns."""
        on = {(c, r) for r, row in enumerate(rows) for c, px in enumerate(row) if px == '#'}
        segs = []
        for (c, r) in on:
            linked = False
            for dc, dr in ((1, 0), (0, 1)):
                if (c + dc, r + dr) in on:
                    segs.append((c, r, c + dc, r + dr))
                    linked = True
            for dc in (-1, 1):
                if (c + dc, r + 1) in on and (c + dc, r) not in on and (c, r + 1) not in on:
                    segs.append((c, r, c + dc, r + 1))
                    linked = True
            if not linked:
                segs.append((c, r, c, r))                 # a dot (or a stroke's end, joined from above)
        return [(a + 0.5, b + 0.5, cc + 0.5, d + 0.5) for a, b, cc, d in segs]

    def _build_atlas(self):
        """Signed-distance-field font atlas: each glyph's strokes stored as a distance field,
        so the shader draws smooth, sharp letters at any size (no blocky pixels)."""
        chars = list(GLYPHS.keys())
        cols = 16
        cw, ch_ = (GW + 2 * PAD) * RES, (GH + 2 * PAD) * RES      # cell size in texels
        rows = (len(chars) + 1 + cols - 1) // cols
        w, h = 1, 1
        while w < cols * cw:
            w *= 2
        while h < rows * ch_:
            h *= 2
        data = np.zeros((h, w, 4), dtype=np.uint8)
        data[:, :, 0:3] = 255
        # texel centres of one cell, in glyph units (pixel grid of the 5x7 font)
        yy, xx = np.mgrid[0:ch_, 0:cw]
        pts = np.stack([(xx + 0.5) / RES - PAD, (yy + 0.5) / RES - PAD], -1).reshape(-1, 2)
        self.uv = {}
        for i, ch in enumerate(chars):
            cx, cy = (i % cols) * cw, (i // cols) * ch_
            if ch in VECTOR:                              # smooth hand-drawn strokes
                segs = [(x0 + 0.5, y0 + 0.5, x1 + 0.5, y1 + 0.5) for stroke in VECTOR[ch]
                        for (x0, y0), (x1, y1) in zip(stroke, stroke[1:])]
            else:                                         # traced from the pixel glyph
                segs = self.glyph_strokes(GLYPHS[ch])
            segs = np.array(segs, dtype=np.float64).reshape(-1, 4)
            if len(segs):
                a, b = segs[None, :, 0:2], segs[None, :, 2:4]
                ab = b - a
                ap = pts[:, None, :] - a
                t = np.clip((ap * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-9), 0, 1)
                d = np.linalg.norm(ap - ab * t[..., None], axis=-1).min(1) - STROKE
            else:
                d = np.full(len(pts), 9.0)
            alpha = np.clip(0.5 - d / (2 * SPREAD), 0, 1).reshape(ch_, cw)
            data[cy:cy + ch_, cx:cx + cw, 3] = (alpha * 255).astype(np.uint8)
            self.uv[ch] = (cx / w, cy / h, (cx + cw) / w, (cy + ch_) / h)
        i = len(chars)                                    # a solid cell for untextured shapes
        cx, cy = (i % cols) * cw, (i // cols) * ch_
        data[cy:cy + ch_, cx:cx + cw, 3] = 255
        self.white_uv = ((cx + cw / 2) / w, (cy + ch_ / 2) / h)

        self.tex = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.tex)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, w, h, 0,
                        gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, data.tobytes())

    # -------------------------------------------------------------- offsets
    def push_offset(self, dx, dy, scale=1.0):
        """Draw relative to (dx, dy), optionally scaled (e.g. the rulebook is drawn at 78%)."""
        self._offsets.append((self.ox, self.oy, self.sc))
        self.ox += dx * self.sc
        self.oy += dy * self.sc
        self.sc *= scale

    def pop_offset(self):
        self.ox, self.oy, self.sc = self._offsets.pop()

    # ------------------------------------------------------------ primitives
    def _push(self, arr):
        if self.ox or self.oy or self.sc != 1.0:
            arr = arr.copy()
            if self.sc != 1.0:
                arr[:, 0:2] *= self.sc
            arr[:, 0] += self.ox
            arr[:, 1] += self.oy
        self.parts.append(arr)

    def triangles(self, pts, col):
        """pts: flat list of (x, y), 3 per triangle."""
        if len(pts) == 0:
            return
        r, g, b, a = rgba(col)
        u, v = self.white_uv
        arr = np.empty((len(pts), 8), dtype=np.float32)
        arr[:, 0:2] = pts
        arr[:, 2] = u
        arr[:, 3] = v
        arr[:, 4:8] = (r, g, b, a)
        self._push(arr)

    def rect(self, x, y, w, h, col):
        self.triangles([(x, y), (x + w, y), (x + w, y + h),
                        (x, y), (x + w, y + h), (x, y + h)], col)

    def _material_rect(self, x, y, w, h, col, base, seed=0.0):
        """Rect whose uv carries its own local pixel coords for a procedural material."""
        r, g, b, a = rgba(col)
        s = (seed * 97.0) % 300.0          # shifts the pattern so documents don't look identical
        u0, v0 = base + s / 1000, base + s / 1000
        u1, v1 = u0 + w / 1000, v0 + h / 1000
        arr = np.array([(x, y, u0, v0, r, g, b, a), (x + w, y, u1, v0, r, g, b, a),
                        (x + w, y + h, u1, v1, r, g, b, a), (x, y, u0, v0, r, g, b, a),
                        (x + w, y + h, u1, v1, r, g, b, a), (x, y + h, u0, v1, r, g, b, a)],
                       dtype=np.float32)
        self._push(arr)

    def paper(self, x, y, w, h, col, seed=0.0):
        self._material_rect(x, y, w, h, col, 2.0, seed)

    def wood(self, x, y, w, h, col):
        self._material_rect(x, y, w, h, col, 4.0)

    def metal(self, x, y, w, h, col):
        self._material_rect(x, y, w, h, col, 10.0)

    def _ellipse_quad(self, cx, cy, rx, ry, col, base):
        r, g, b, a = rgba(col)
        lo, hi = base + 1 - 0.98, base + 1 + 0.98
        arr = np.array([(cx - rx, cy - ry, lo, lo, r, g, b, a), (cx + rx, cy - ry, hi, lo, r, g, b, a),
                        (cx + rx, cy + ry, hi, hi, r, g, b, a), (cx - rx, cy - ry, lo, lo, r, g, b, a),
                        (cx + rx, cy + ry, hi, hi, r, g, b, a), (cx - rx, cy + ry, lo, hi, r, g, b, a)],
                       dtype=np.float32)
        self._push(arr)

    def ball(self, cx, cy, rx, ry, col):
        """An ellipse lit like a rounded form (heads, eyes, knobs): light from the upper left."""
        self._ellipse_quad(cx, cy, rx, ry, col, 6.0)

    def glow(self, cx, cy, rx, ry, col):
        """A soft-edged blob: pools of light, blurred shadows, blush."""
        self._ellipse_quad(cx, cy, rx, ry, col, 8.0)

    def soft_shadow(self, x, y, w, h, blur, alpha, col=(0, 0, 0)):
        """Blurred drop shadow of a rectangle: a solid core fading out over `blur` pixels."""
        b = blur / 2
        xs = (x - b, x + b, x + w - b, x + w + b)
        ys = (y - b, y + b, y + h - b, y + h + b)
        if xs[1] > xs[2]:
            xs = (xs[0], x + w / 2, x + w / 2, xs[3])
        if ys[1] > ys[2]:
            ys = (ys[0], y + h / 2, y + h / 2, ys[3])
        u, v = self.white_uv
        rows = []
        for j in range(3):
            for i in range(3):
                quad = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                pts = [(xs[a], ys[c], alpha if (a in (1, 2) and c in (1, 2)) else 0.0) for a, c in quad]
                for k in (0, 1, 2, 0, 2, 3):
                    px, py, al = pts[k]
                    rows.append((px, py, u, v, col[0], col[1], col[2], al))
        self._push(np.array(rows, dtype=np.float32))

    def rrect(self, x, y, w, h, rad, col, seg=5):
        """Rounded rectangle."""
        rad = max(0.0, min(rad, w / 2, h / 2))
        if rad < 0.5:
            return self.rect(x, y, w, h, col)
        pts = []
        for cx, cy, a0 in ((x + w - rad, y + rad, -90), (x + w - rad, y + h - rad, 0),
                           (x + rad, y + h - rad, 90), (x + rad, y + rad, 180)):
            for i in range(seg + 1):
                t = math.radians(a0 + 90 * i / seg)
                pts.append((cx + math.cos(t) * rad, cy + math.sin(t) * rad))
        self.polygon(pts, col)

    def hgrad(self, x, y, w, h, left, right):
        l, rr = rgba(left), rgba(right)
        u, v = self.white_uv
        rows = [(x, y, *l), (x + w, y, *rr), (x + w, y + h, *rr),
                (x, y, *l), (x + w, y + h, *rr), (x, y + h, *l)]
        self._push(np.array([(px, py, u, v, r, g, bb, a) for (px, py, r, g, bb, a) in rows],
                            dtype=np.float32))

    def vgrad(self, x, y, w, h, top, bottom):
        t, b = rgba(top), rgba(bottom)
        u, v = self.white_uv
        rows = [(x, y, *t), (x + w, y, *t), (x + w, y + h, *b),
                (x, y, *t), (x + w, y + h, *b), (x, y + h, *b)]
        arr = np.array([(px, py, u, v, r, g, bb, a) for (px, py, r, g, bb, a) in rows],
                       dtype=np.float32)
        self._push(arr)

    def frame(self, x, y, w, h, t, col):
        self.rect(x, y, w, t, col)
        self.rect(x, y + h - t, w, t, col)
        self.rect(x, y + t, t, h - 2 * t, col)
        self.rect(x + w - t, y + t, t, h - 2 * t, col)

    def line(self, x1, y1, x2, y2, w, col):
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * w / 2, dx / ln * w / 2
        a, b = (x1 + nx, y1 + ny), (x2 + nx, y2 + ny)
        c, d = (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)
        self.triangles([a, b, c, a, c, d], col)

    def ellipse(self, cx, cy, rx, ry, col, seg=36):
        pts = []
        prev = (cx + rx, cy)
        for i in range(1, seg + 1):
            t = 2 * math.pi * i / seg
            cur = (cx + math.cos(t) * rx, cy + math.sin(t) * ry)
            pts += [(cx, cy), prev, cur]
            prev = cur
        self.triangles(pts, col)

    def circle(self, cx, cy, r, col, seg=36):
        self.ellipse(cx, cy, r, r, col, seg)

    def ring(self, cx, cy, r_out, r_in, col, seg=40):
        pts = []
        for i in range(seg):
            t0 = 2 * math.pi * i / seg
            t1 = 2 * math.pi * (i + 1) / seg
            a = (cx + math.cos(t0) * r_out, cy + math.sin(t0) * r_out)
            b = (cx + math.cos(t1) * r_out, cy + math.sin(t1) * r_out)
            c = (cx + math.cos(t1) * r_in, cy + math.sin(t1) * r_in)
            d = (cx + math.cos(t0) * r_in, cy + math.sin(t0) * r_in)
            pts += [a, b, c, a, c, d]
        self.triangles(pts, col)

    def polygon(self, points, col):
        """Convex polygon as a fan."""
        pts = []
        for i in range(1, len(points) - 1):
            pts += [points[0], points[i], points[i + 1]]
        self.triangles(pts, col)

    def star(self, cx, cy, r_out, r_in, n, col, rot=-math.pi / 2):
        verts = []
        for i in range(2 * n):
            r = r_out if i % 2 == 0 else r_in
            t = rot + math.pi * i / n
            verts.append((cx + math.cos(t) * r, cy + math.sin(t) * r))
        pts = []
        for i in range(len(verts)):
            pts += [(cx, cy), verts[i], verts[(i + 1) % len(verts)]]
        self.triangles(pts, col)

    def ngon(self, cx, cy, r, n, col, rot=-math.pi / 2):
        pts = [(cx + math.cos(rot + 2 * math.pi * i / n) * r,
                cy + math.sin(rot + 2 * math.pi * i / n) * r) for i in range(n)]
        self.polygon(pts, col)

    # ------------------------------------------------------------------ text
    @staticmethod
    def text_width(s, scale=2):
        scale = Renderer.boosted(scale)
        return max(0, len(s) * ADV * scale - scale)

    small_boost = 1.0                 # large-text option: the smallest print grows by this much

    @staticmethod
    def boosted(scale):
        return scale * Renderer.small_boost if scale < 1.5 else scale

    @staticmethod
    def line_height(scale=2):
        return LINE * scale

    def text(self, s, x, y, scale=2, col=(0, 0, 0), align='left'):
        s = str(s).upper()
        if align == 'center':
            x -= self.text_width(s, scale) / 2
        elif align == 'right':
            x -= self.text_width(s, scale)
        scale = Renderer.boosted(scale)
        x, y = round(x), round(y)
        key = (s, scale, rgba(col))
        base = self.text_cache.get(key)
        if base is None:
            if len(self.text_cache) > 6000:
                self.text_cache.clear()
            rows = []
            r, g, b, a = rgba(col)
            for i, ch in enumerate(s):
                if ch == ' ':
                    continue
                u0, v0, u1, v1 = self.uv.get(ch, self.uv['?'])
                x0, y0 = (i * ADV - PAD) * scale, -PAD * scale
                x1, y1 = x0 + (GW + 2 * PAD) * scale, (GH + PAD) * scale
                rows += [(x0, y0, u0, v0, r, g, b, a), (x1, y0, u1, v0, r, g, b, a),
                         (x1, y1, u1, v1, r, g, b, a), (x0, y0, u0, v0, r, g, b, a),
                         (x1, y1, u1, v1, r, g, b, a), (x0, y1, u0, v1, r, g, b, a)]
            base = np.array(rows, dtype=np.float32).reshape(-1, 8)
            self.text_cache[key] = base
        if len(base) == 0:
            return
        arr = base.copy()
        if self.sc != 1.0:
            arr[:, 0] = (arr[:, 0] + x) * self.sc + self.ox
            arr[:, 1] = (arr[:, 1] + y) * self.sc + self.oy
        else:
            arr[:, 0] += x + self.ox
            arr[:, 1] += y + self.oy
        self.parts.append(arr)

    def text_lines(self, lines, x, y, scale=2, col=(0, 0, 0), gap=0):
        for i, ln in enumerate(lines):
            self.text(ln, x, y + i * (LINE * scale + gap), scale, col)

    # ----------------------------------------------------------------- frame
    def flush(self):
        if not self.parts:
            return
        data = np.ascontiguousarray(np.concatenate(self.parts), dtype=np.float32)
        self.parts = []
        gl.glUseProgram(self.scene_prog)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.tex)
        gl.glBindVertexArray(self.vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, data.nbytes, data, gl.GL_STREAM_DRAW)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, len(data))
        gl.glBindVertexArray(0)


def wrap(text, max_chars):
    """Greedy word wrap for the fixed-width font."""
    out = []
    for para in str(text).upper().split('\n'):
        cur = ''
        for word in para.split(' '):
            if not cur:
                cur = word
            elif len(cur) + 1 + len(word) <= max_chars:
                cur += ' ' + word
            else:
                out.append(cur)
                cur = word
        out.append(cur)
    return out
