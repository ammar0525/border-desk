"""Procedural art drawn with the GL renderer: faces, bodies, seals, stamps."""
import math
import random

SKIN = [(0.96, 0.84, 0.72), (0.92, 0.76, 0.62), (0.82, 0.64, 0.48),
        (0.70, 0.52, 0.38), (0.55, 0.39, 0.27), (0.42, 0.29, 0.20)]
HAIR = [(0.10, 0.08, 0.07), (0.32, 0.21, 0.12), (0.56, 0.38, 0.20),
        (0.82, 0.68, 0.38), (0.62, 0.26, 0.12), (0.68, 0.68, 0.68)]
COAT = [(0.30, 0.32, 0.36), (0.42, 0.30, 0.22), (0.22, 0.30, 0.24),
        (0.45, 0.42, 0.36), (0.20, 0.22, 0.32), (0.40, 0.18, 0.18)]

INK_RED = (0.72, 0.10, 0.10, 0.88)
INK_GREEN = (0.10, 0.50, 0.18, 0.88)


def sepia(c):
    a = c[3] if len(c) == 4 else 1.0
    l = 0.30 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    return (min(1, l * 1.0 + 0.06), min(1, l * 0.93 + 0.04), l * 0.80, a)


def shade(c, k):
    return (c[0] * k, c[1] * k, c[2] * k) + ((c[3],) if len(c) == 4 else ())


EYES = [(0.30, 0.20, 0.12), (0.22, 0.34, 0.50), (0.28, 0.40, 0.26), (0.40, 0.36, 0.30)]
LIPS = (0.62, 0.32, 0.30)


def arc_line(g, cx, cy, rx, ry, a0, a1, width, col, n=10):
    """A curved stroke along part of an ellipse (angles in degrees, y down)."""
    pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
            cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        g.line(x0, y0, x1, y1, width, col)
    for x, y in pts[1:-1]:                       # round the joints
        g.circle(x, y, width / 2, col, seg=8)


def draw_face(g, cx, top, s, f, mono=False, pose=None):
    """Head with its top at `top`. Base head height is 92px at s=1. Shapes are lit from the
    upper left (gfx.ball), with soft shadows for the eye sockets, nose and jaw.

    pose (optional, for the living face at the window):
      blink 0..1 (lids closed), look (dx, dy) in -1..1 (where the eyes point),
      talk 0..1 (mouth open), brow -1..1 (frown .. raised), tilt (head x offset in px)."""
    col = sepia if mono else (lambda c: c)
    pose = pose or {}
    blink = pose.get('blink', 0.0)
    lx, ly = pose.get('look', (0.0, 0.0))
    talk = pose.get('talk', 0.0)
    brow = pose.get('brow', 0.0)
    cx += pose.get('tilt', 0.0)
    hh = 92 * s
    hw = 70 * s * f['head_w']
    cy = top + hh / 2
    skin = SKIN[f['skin']]
    hair = HAIR[f['hair_col']]
    dark = shade(skin, 0.55)
    style = f['hair']
    eye_col = EYES[(f['hair_col'] + f['skin']) % 4 if f['skin'] < 3 else 0]

    # hair behind the head
    if style == 'long':
        g.ball(cx, cy + hh * 0.08, hw * 0.64, hh * 0.62, col(shade(hair, 0.85)))
    elif style == 'bob':
        g.ball(cx, cy + hh * 0.02, hw * 0.62, hh * 0.52, col(shade(hair, 0.85)))
    elif style == 'bun':
        g.ball(cx, top - 1 * s, 16 * s, 14 * s, col(hair))

    # ears, then the head
    for sx in (-1, 1):
        g.ball(cx + sx * hw * 0.49, cy + 3 * s, 7.5 * s, 11.5 * s, col(shade(skin, 0.95)))
        g.glow(cx + sx * hw * 0.50, cy + 3 * s, 3.5 * s, 6.5 * s, col(dark[:3] + (0.35,)))
    g.ball(cx, cy, hw / 2, hh / 2, col(skin))
    # soft modelling: cheeks warm, temples and jaw in shadow
    g.glow(cx - hw * 0.24, cy + hh * 0.14, hw * 0.16, hh * 0.09, col((0.85, 0.35, 0.30, 0.10)))
    g.glow(cx + hw * 0.24, cy + hh * 0.14, hw * 0.16, hh * 0.09, col((0.85, 0.35, 0.30, 0.10)))
    g.glow(cx + hw * 0.30, cy + hh * 0.10, hw * 0.22, hh * 0.32, col(dark[:3] + (0.16,)))

    # hair on top
    if style != 'bald':
        ry = {'crew': 0.11, 'short': 0.15, 'side': 0.16}.get(style, 0.17)
        g.ball(cx, top + hh * ry * 0.62, hw * 0.535, hh * ry, col(hair))
        if style == 'side':                      # a side parting sweeping across
            g.ball(cx - hw * 0.10, top + hh * 0.15, hw * 0.46, hh * 0.10, col(hair))
        if style in ('long', 'bob'):
            ln = hh * (0.66 if style == 'long' else 0.46)
            for sx in (-1, 1):
                g.ball(cx + sx * hw * 0.47, top + hh * 0.14 + ln / 2, hw * 0.11, ln / 2, col(hair))
        # sheen on the hair
        g.glow(cx - hw * 0.16, top + hh * 0.08, hw * 0.20, hh * 0.05, col((1, 1, 1, 0.14)))
    else:
        g.glow(cx - hw * 0.15, top + hh * 0.13, hw * 0.18, hh * 0.06, col((1, 1, 1, 0.22)))

    # eyes: sockets, whites, iris, pupil, catchlight, lid
    ey = top + hh * 0.47
    gap = hw * 0.20 * f['eye_gap']
    for sx in (-1, 1):
        ex = cx + sx * gap
        g.glow(ex, ey - 1 * s, 10 * s, 7 * s, col(dark[:3] + (0.30,)))
        g.ball(ex, ey, 6.6 * s, 3.9 * s, col((0.95, 0.94, 0.90)))
        px, py = ex + (0.6 + 2.6 * lx) * s, ey + (0.2 + 1.3 * ly) * s      # where they are looking
        g.ball(px, py, 3.0 * s, 3.0 * s, col(eye_col))
        g.circle(px, py, 1.4 * s, col((0.05, 0.04, 0.04)), seg=12)
        g.circle(ex - 0.6 * s, ey - 1.0 * s, 0.75 * s, col((1, 1, 1, 0.9)), seg=8)
        if blink > 0.02:                                # the upper lid comes down over the eye
            lid = 4.2 * s * blink
            g.ball(ex, ey - 4.0 * s + lid, 7.2 * s, lid + 0.6 * s, col(shade(skin, 0.93)))
        arc_line(g, ex, ey + 0.8 * s + 7.0 * s * blink, 6.8 * s, 4.6 * s * (1 - 0.8 * blink), 200, 340,
                 max(1.0, 1.3 * s), col(shade(skin, 0.45)), n=6)
        bt = (3.2 if f['brow'] else 2.0) * s           # eyebrows: arched strokes
        by = ey - 4.5 * s - 2.2 * s * brow             # raised when startled, low in a frown
        inner = -1.6 * s * min(0.0, brow) * sx          # a frown pulls the inner ends down
        arc_line(g, ex - inner, by, 7.5 * s, 4 * s, 200, 340, bt, col(shade(hair, 0.75)), n=6)

    # nose: a shadow down one side, a lit bridge, two nostrils
    nl = 17 * s * f['nose']
    g.glow(cx + 3.2 * s, ey + nl * 0.55, 3.4 * s, nl * 0.55, col(dark[:3] + (0.30,)))
    g.glow(cx - 1.0 * s, ey + nl * 0.45, 1.6 * s, nl * 0.45, col((1, 1, 1, 0.16)))
    g.ball(cx, ey + nl - 1 * s, 4.5 * s, 3.4 * s, col(shade(skin, 0.98)))
    for sx in (-1, 1):
        g.glow(cx + sx * 2.6 * s, ey + nl + 0.8 * s, 1.8 * s, 1.1 * s, col(dark[:3] + (0.6,)))

    # beard
    my = top + hh * 0.77
    if f['beard'] in ('full', 'stubble'):
        if f['beard'] == 'full':
            g.ball(cx, top + hh * 0.80, hw * 0.45, hh * 0.22, col(hair))
            for sx in (-1, 1):
                g.ball(cx + sx * hw * 0.40, top + hh * 0.68, hw * 0.08, hh * 0.13, col(hair))
        else:
            g.glow(cx, top + hh * 0.79, hw * 0.48, hh * 0.24, col(hair[:3] + (0.45,)))
    # mouth: shadow line, lips
    mw = 22 * s * f['mouth']
    g.glow(cx, my - 0.2 * s, mw * 0.55, 3.0 * s, col(shade(LIPS, 0.9) + (0.7,)))
    if talk > 0.05:                                     # an open mouth while speaking
        g.ball(cx, my + 0.4 * s + 2.0 * s * talk, mw * 0.30, (1.0 + 3.2 * talk) * s, col((0.22, 0.08, 0.07)))
    jaw = 2.6 * s * talk                                # the lower lip drops as the jaw opens
    g.ball(cx, my + 1.6 * s + jaw, mw * 0.40, 2.4 * s, col(LIPS))
    arc_line(g, cx, my - 3.5 * s, mw * 0.5, 3.4 * s, 25, 155, max(1.0, 1.4 * s), col((0.30, 0.12, 0.10)), n=6)
    g.glow(cx, my + 7 * s + jaw, mw * 0.35, 2.5 * s, col(dark[:3] + (0.18,)))   # under the lip
    if f['beard'] in ('mustache', 'full'):
        for sx in (-1, 1):
            g.ball(cx + sx * mw * 0.30, my - 4.2 * s, mw * 0.34, 3.2 * s, col(shade(hair, 0.9)))

    # glasses: thin round frames, faint lens tint and a reflection
    if f['glasses']:
        fc = col((0.10, 0.09, 0.08))
        lw = max(1.2, 1.7 * s)
        for sx in (-1, 1):
            ex = cx + sx * gap
            g.ellipse(ex, ey, 9.5 * s, 7.0 * s, col((0.80, 0.88, 1.0, 0.14)))
            arc_line(g, ex, ey, 9.5 * s, 7.0 * s, 0, 360, lw, fc, n=16)
            g.line(ex - 5 * s, ey - 4 * s, ex - 1 * s, ey - 5.5 * s, max(1.0, 1.4 * s), col((1, 1, 1, 0.35)))
        g.line(cx - gap + 9.5 * s, ey - 1.5 * s, cx + gap - 9.5 * s, ey - 1.5 * s, lw, fc)


def draw_photo(g, x, y, w, h, face):
    """Passport-style mono photo: studio backdrop, shoulders and a lit head."""
    g.vgrad(x, y, w, h, (0.80, 0.82, 0.84), (0.62, 0.66, 0.68))
    g.glow(x + w * 0.5, y + h * 0.40, w * 0.55, h * 0.45, (1, 1, 1, 0.25))       # studio light
    s = h / 128
    top = y + 10 * s
    cx = x + w / 2
    skin = SKIN[face['skin']]
    g.rect(cx - 9 * s, top + 78 * s, 18 * s, 20 * s, sepia(shade(skin, 0.85)))
    ecy, rx, ry = y + h + 4 * s, w * 0.48, 30 * s
    arc = [(cx + math.cos(math.pi + math.pi * i / 16) * rx,
            min(y + h, ecy + math.sin(math.pi + math.pi * i / 16) * ry)) for i in range(17)]
    g.polygon(arc, sepia((0.33, 0.33, 0.36)))
    g.glow(cx, top + 92 * s, 16 * s, 6 * s, (0, 0, 0, 0.35))                     # under the chin
    draw_face(g, cx, top, s, face, mono=True)
    g.frame(x, y, w, h, 2, (0.25, 0.22, 0.2))


def draw_body(g, cx, top, f, coat_idx):
    """Neck, shoulders and coat: lit from the upper left like the head."""
    hh = 92
    skin = SKIN[f['skin']]
    coat = COAT[coat_idx]
    g.hgrad(cx - 14, top + hh - 16, 28, 36, shade(skin, 0.92), shade(skin, 0.72))      # neck
    g.glow(cx, top + hh - 4, 20, 9, (0, 0, 0, 0.35))                                     # chin shadow
    g.soft_shadow(cx - 96, top + hh + 40, 192, 420, 26, 0.30)
    g.ball(cx, top + hh + 60, 96, 54, coat)                                              # shoulders
    g.hgrad(cx - 96, top + hh + 60, 96, 400, shade(coat, 1.05), coat)
    g.hgrad(cx, top + hh + 60, 96, 400, coat, shade(coat, 0.70))
    # shirt and lapels
    g.polygon([(cx - 18, top + hh + 14), (cx, top + hh + 50), (cx + 18, top + hh + 14)], (0.86, 0.84, 0.80))
    g.polygon([(cx - 26, top + hh + 10), (cx - 4, top + hh + 52), (cx - 12, top + hh + 90),
               (cx - 40, top + hh + 30)], shade(coat, 0.82))
    g.polygon([(cx + 26, top + hh + 10), (cx + 40, top + hh + 30), (cx + 12, top + hh + 90),
               (cx + 4, top + hh + 52)], shade(coat, 0.62))
    g.line(cx - 26, top + hh + 10, cx - 4, top + hh + 52, 1.5, shade(coat, 0.55))
    g.line(cx + 26, top + hh + 10, cx + 4, top + hh + 52, 1.5, shade(coat, 0.45))
    g.glow(cx - 46, top + hh + 40, 30, 14, (1, 1, 1, 0.07))                               # light on the shoulder


def draw_seal(g, cx, cy, r, design, ink=INK_RED, paper=(0.9, 0.86, 0.92)):
    points, inner = design
    g.ring(cx, cy, r, r - max(2.0, r * 0.08), ink)
    g.star(cx, cy, r * 0.80, r * 0.40, points, ink)
    if inner == 'dot':
        g.circle(cx, cy, r * 0.20, paper, seg=20)
    elif inner == 'ring':
        g.ring(cx, cy, r * 0.26, r * 0.14, paper, seg=24)
    elif inner == 'square':
        g.rect(cx - r * 0.17, cy - r * 0.17, r * 0.34, r * 0.34, paper)


STAMP_W, STAMP_H = 132, 54


def draw_stamp_mark(g, x, y, kind, date='', paper=(0.93, 0.90, 0.80)):
    """An inked rubber-stamp impression: heavy double border, bold label, date line,
    and a scatter of paper-coloured specks where the ink did not take."""
    ink = INK_GREEN if kind == 'approve' else INK_RED
    label = 'APPROVED' if kind == 'approve' else 'DENIED'
    w, h = STAMP_W, STAMP_H
    g.rect(x, y, w, h, ink[:3] + (0.10,))                     # faint ink wash
    g.frame(x, y, w, h, 4, ink)
    g.frame(x + 7, y + 7, w - 14, h - 14, 1.5, ink)
    cx = x + w / 2
    for dx in (0, 1):                                        # bold: print the label twice
        g.text(label, cx + dx, y + 12, 2, ink, align='center')
    if date:
        g.rect(x + 14, y + 31, w - 28, 1, ink)
        g.text(date, cx, y + 35, 1, ink, align='center')
    r = random.Random(int(x * 7 + y * 13 + (kind == 'approve')))
    speck = paper[:3] + (0.75,)
    for _ in range(26):                                      # worn ink
        sx, sy = x + r.uniform(1, w - 3), y + r.uniform(1, h - 3)
        s = r.choice((1.0, 1.0, 1.5, 2.0))
        g.rect(sx, sy, s, s, speck)


def draw_figure(g, x, y, h, col):
    """Small queue silhouette."""
    g.circle(x, y + h * 0.15, h * 0.13, col, seg=14)
    g.rect(x - h * 0.16, y + h * 0.30, h * 0.32, h * 0.70, col)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])
