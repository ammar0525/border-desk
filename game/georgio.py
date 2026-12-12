"""Georgio: an accordion player who wants to reach his sister's wedding in the capital.

He comes to your booth once a day (the 4th person you call) until you let him in or detain
him, and his papers are always hopeless: a passport drawn in pencil on day 1, an "ID card"
cut from a cereal box on day 2, and on day 3 no papers at all, just a napkin to stamp.

Letting him in is always a citation, but the line cheers (+1 People) and the papers write
about the wedding. Turning him away means he tries again tomorrow.
"""
import datetime as dt
import math
import random

from game import world as W

SERVED = 4                      # he is the 4th entrant you call each day
NAME = 'GEORGIO'

FACE = dict(skin=2, hair='side', hair_col=0, head_w=1.04, eye_gap=1.12, brow=True, nose=1.25,
            mouth=1.15, beard='mustache', glasses=False)

DAYS = {
    1: dict(paper='notebook',
            reason='THE PASSPORT WAS DRAWN BY HAND IN PENCIL',
            hello='HELLO, FRIEND! GEORGIO IS HERE. HERE ARE MY VERY REAL PAPERS.',
            qa=[('PURPOSE OF YOUR VISIT?', 'MY SISTER MARRIES ON SUNDAY. I PLAY THE ACCORDION.'),
                ('THIS PASSPORT IS DRAWN IN PENCIL.', 'IT IS A VERY GOOD PENCIL.'),
                ('WHERE ARE YOU COMING FROM?', 'HERE. THERE. MOSTLY THE BUS STATION.'),
                ('ANYTHING TO DECLARE?', 'ONLY MY LOVE FOR VELMORA. AND ONE ACCORDION.')]),
    2: dict(paper='cardboard',
            reason='THE ID CARD WAS CUT FROM A CEREAL BOX',
            hello='IT IS ME, GEORGIO! TODAY THE PAPERS ARE PERFECT. VERY OFFICIAL.',
            qa=[('YOU AGAIN?', 'GEORGIO NEVER GIVES UP. THE WEDDING IS IN FOUR DAYS!'),
                ('THIS IS A CEREAL BOX.', 'IT WAS A CEREAL BOX. NOW IT IS AN ID CARD.'),
                ('WHO STAMPED THIS SEAL?', 'THE MINISTRY OF YES. A SMALL MINISTRY. VERY NEW.'),
                ('WHY DOES IT SAY NOT GEORGIO?', 'DISGUISE. YESTERDAY YOU KNEW MY FACE.')]),
    3: dict(paper='napkin',
            reason='ENTRANT HAD NO DOCUMENTS AT ALL',
            hello='GEORGIO AGAIN! SMALL PROBLEM TODAY: MY PAPERS ARE AT HOME.',
            qa=[('WHERE ARE YOUR PAPERS?', 'ON THE KITCHEN TABLE. YOU CAN TRUST GEORGIO.'),
                ('AND THE WEDDING?', 'TOMORROW. MY SISTER WILL CRY IF I MISS IT.'),
                ('WHAT IS THIS NAPKIN?', 'FOR THE STAMP. I KNOW YOU NEED TO STAMP SOMETHING.'),
                ('ANYTHING TO DECLARE?', 'I DECLARE THAT I AM A GOOD MAN.')]),
}

OUTCOME = {
    'approve': 'GEORGIO KISSES THE GLASS AND DANCES THROUGH THE GATE. THE WHOLE LINE CHEERS.',
    'deny': 'NO PROBLEM! GEORGIO COMES BACK TOMORROW WITH BETTER PAPERS.',
    'deny3': 'THEN I PLAY THE WEDDING SONG FROM THIS SIDE OF THE FENCE. GOODBYE, FRIEND.',
    'detain': 'GEORGIO IS LED AWAY BY THE GUARDS. HE WAVES AT YOU ALL THE WAY.',
}

NEWS = {
    'in': ('ACCORDION MYSTERY AT WEDDING', 'A MAN CALLED GEORGIO PLAYED FOR SIX HOURS AT A WEDDING '
           'IN THE CAPITAL. NO ONE KNOWS HOW HE CROSSED THE BORDER.'),
    'detained': ('CRAYON FORGER IN CUSTODY', 'A MAN CARRYING A PASSPORT DRAWN BY HAND IS HELD BY THE '
                 'MINISTRY. HE HAS ASKED ONLY FOR HIS ACCORDION.'),
    'waiting': ('MAN SLEEPS BY FENCE WITH ACCORDION', 'HE TELLS EVERYONE IN THE CAMP THAT HE WILL '
                'CROSS TOMORROW. HE PLAYS FOR THEM UNTIL MIDNIGHT.'),
}

EPILOGUE = {
    'in': "GEORGIO PLAYED AT HIS SISTER'S WEDDING. HE STILL TALKS ABOUT THE KIND INSPECTOR.",
    'detained': 'GEORGIO WAS NEVER SEEN AGAIN. HIS ACCORDION SITS IN A MINISTRY STOREROOM.',
    'waiting': 'GEORGIO MISSED THE WEDDING. HE IS STILL DRAWING PASSPORTS BY THE FENCE.',
}


def make_entrant(day):
    truth = dict(name=NAME, sex='M', dob=dt.date(1949, 4, 1), nation='HOLLIN', citizen=False,
                 height=168, weight=82, face=dict(FACE), purpose='VISIT', coat=4, passno='NONE')
    e = W.Entrant(truth, {}, 'georgio')
    e.valid, e.reason = False, DAYS[day]['reason']
    return e


# ------------------------------------------------------------- hand-drawn art
class Pencil:
    """Draws with a shaky hand: every line and letter is jittered (the same way each frame)."""

    def __init__(self, g, seed, col, width=2.0):
        self.g, self.seed, self.col, self.w = g, seed, col, width

    def _j(self, *k):
        r = random.Random(hash((self.seed,) + k))
        return r.uniform(-1, 1)

    def line(self, x0, y0, x1, y1, w=None):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 14))
        pts = []
        for i in range(n + 1):
            t = i / n
            pts.append((x0 + (x1 - x0) * t + self._j(x0, y0, i, 1) * 1.6,
                        y0 + (y1 - y0) * t + self._j(x0, y0, i, 2) * 1.6))
        for (a, b), (c, d) in zip(pts, pts[1:]):
            self.g.line(a, b, c, d, w or self.w, self.col)

    def box(self, x, y, w, h):
        self.line(x, y, x + w, y)
        self.line(x + w, y, x + w, y + h)
        self.line(x + w, y + h, x, y + h)
        self.line(x, y + h, x, y)

    def circle(self, cx, cy, r, w=None):
        n = 14
        pts = [(cx + math.cos(2 * math.pi * i / n) * r * (1 + 0.06 * self._j(cx, i)),
                cy + math.sin(2 * math.pi * i / n) * r * (1 + 0.06 * self._j(cy, i))) for i in range(n + 1)]
        for (a, b), (c, d) in zip(pts, pts[1:]):
            self.g.line(a, b, c, d, w or self.w, self.col)

    def text(self, s, x, y, scale=2, col=None):
        """Letters drawn one by one, each a little off the line."""
        cw = self.g.text_width('M', scale) + scale
        for i, ch in enumerate(s):
            if ch != ' ':
                self.g.text(ch, x + i * cw + self._j(x, i, 3) * 0.6 * scale, y + self._j(y, i, 4) * 1.1 * scale,
                            scale, col or self.col)
        return x + len(s) * cw


def stick_photo(p, x, y, w, h, glasses=False):
    """A stick-figure self-portrait with an enormous moustache."""
    p.box(x, y, w, h)
    cx, cy = x + w / 2, y + h * 0.36
    p.circle(cx, cy, h * 0.2)
    p.g.circle(cx - 6, cy - 3, 1.8, p.col, seg=6)
    p.g.circle(cx + 6, cy - 3, 1.8, p.col, seg=6)
    p.line(cx - 12, cy + 5, cx, cy + 3, 3.2)                   # the moustache
    p.line(cx, cy + 3, cx + 12, cy + 5, 3.2)
    p.line(cx - 5, cy + 10, cx + 5, cy + 10)
    if glasses:
        p.circle(cx - 6, cy - 3, 5, 1.4)
        p.circle(cx + 6, cy - 3, 5, 1.4)
    p.line(cx, cy + h * 0.2, cx, y + h * 0.82)                 # body
    p.line(cx, y + h * 0.62, cx - 14, y + h * 0.5)
    p.line(cx, y + h * 0.62, cx + 14, y + h * 0.48)


def draw_doc(g, d, date_text, stamp_fn):
    """Georgio's document for the day (drawn at the doc's origin)."""
    day = d.data['day']
    paper = DAYS[day]['paper']
    w, h = d.w, d.h
    if paper == 'notebook':
        g.paper(0, 0, w, h, (0.97, 0.97, 0.94), d.seed)
        for i in range(1, 12):
            g.rect(0, i * 17, w, 1, (0.55, 0.68, 0.85, 0.45))       # ruled lines
        g.rect(26, 0, 1.5, h, (0.85, 0.35, 0.35, 0.6))               # margin
        g.glow(w * 0.7, h * 0.35, 60, 40, (0.80, 0.72, 0.50, 0.18))  # a greasy thumbprint
        g.glow(w - 30, h - 24, 46, 30, (0.55, 0.50, 0.42, 0.14))     # grubby corner
        for i in range(3):                                           # torn-out ring-binder holes
            g.ball(10, 31 + i * 70, 5, 5, (0.86, 0.85, 0.80))
            g.ball(10, 30 + i * 70, 4, 4, (0.22, 0.21, 0.20))
        p = Pencil(g, 11, (0.30, 0.30, 0.34))
        p.text('PASPORT', 70, 10, 3)
        p.text('REPUBLIK OF VELMORRA', 40, 40, 1)
        p.line(118, 44, 128, 44)                                     # crossed-out letter
        stick_photo(p, 38, 60, 80, 96)
        p.text('NAME: GEORGIO', 130, 66, 2)
        p.text('BORN: YES', 130, 92, 2)
        p.text('FROM: HERE', 130, 118, 2)
        p.text('ENDS: NEVER', 130, 144, 2)
        red = Pencil(g, 12, (0.80, 0.20, 0.18), 2.4)
        red.circle(250, 170, 20)
        red.text('OK', 238, 163, 2)
        p.text('OFISHAL', 222, 192 - 8, 1)
    elif paper == 'cardboard':
        g.paper(0, 0, w, h, (0.72, 0.58, 0.40), d.seed)
        for i in range(0, int(w), 7):                                # corrugation showing through
            g.rect(i, 0, 2, h - 40, (0.60, 0.46, 0.30, 0.18))
        g.hgrad(0, h - 40, w, 40, (0.95, 0.80, 0.30), (0.84, 0.66, 0.20))   # the box's printed side
        g.text('CRUNCHY OATS', w - 12, h - 30, 2, (0.75, 0.25, 0.15, 0.8), 'right')
        g.ball(36, h - 22, 13, 13, (0.95, 0.88, 0.55))               # the cereal-box sun
        g.glow(w * 0.4, h * 0.5, 70, 46, (0.35, 0.22, 0.10, 0.16))   # a damp patch
        g.rect(w - 2, 0, 2, h, (0.40, 0.28, 0.16, 0.6))              # torn edge
        p = Pencil(g, 21, (0.18, 0.15, 0.40), 2.6)                    # blue crayon
        p.text('ID KARD + PERMIT', 14, 10, 2)
        p.text('(BOTH)', 220, 12, 1)
        stick_photo(p, 16, 34, 76, 92, glasses=True)
        p.text('NAME:', 104, 38, 2)
        p.text('NOT GEORGIO', 112, 58, 2)
        p.text('HEIGHT: NORMAL', 104, 84, 2)
        p.text('JOB: MUSIC', 104, 106, 2)
        red = Pencil(g, 22, (0.80, 0.15, 0.15), 3.0)
        red.circle(262, 140, 20)
        for k in range(5):                                           # a crayon "seal"
            a = k * 2 * math.pi / 5 - math.pi / 2
            red.line(262, 140, 262 + math.cos(a) * 14, 140 + math.sin(a) * 14)
        p.text('MINISTRY OF YES', 104, 132, 1)
    else:                                                            # napkin
        g.paper(0, 0, w, h, (0.98, 0.98, 0.97), d.seed)
        for i in range(0, int(w), 10):                               # embossed edge
            g.circle(i + 5, 5, 2, (0.88, 0.88, 0.86), seg=6)
            g.circle(i + 5, h - 5, 2, (0.88, 0.88, 0.86), seg=6)
        g.glow(220, 70, 40, 40, (0.70, 0.52, 0.32, 0.12))            # coffee soaked in
        g.ring(220, 70, 34, 30, (0.60, 0.45, 0.30, 0.35), seg=28)    # coffee ring
        g.ring(216, 74, 33, 31.5, (0.55, 0.40, 0.26, 0.25), seg=28)  # ... set down twice
        for i in range(1, 4):                                        # soft fold creases
            g.rect(0, i * h / 4, w, 1, (0.80, 0.80, 0.78, 0.5))
        p = Pencil(g, 31, (0.15, 0.20, 0.45), 1.8)
        p.text('MY PAPERS ARE AT HOME.', 16, 18, 2)
        p.text('PLEASE STAMP HERE:', 16, 44, 2)
        p.box(60, 80, 160, 76)
        p.line(20, 118, 54, 118)
        p.line(44, 110, 54, 118)
        p.line(44, 126, 54, 118)
        p.text('- G.', 230, 172, 2)
    for lx, ly, k in d.stamps:
        stamp_fn(lx, ly, k)
