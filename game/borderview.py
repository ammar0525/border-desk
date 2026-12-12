"""The window in the side panel: a small perspective view of the border.

Left (outside): a long queue of anonymous silhouettes winding back and forth like a snake
between rope lines, a tent camp, and people pressed against the fence.
Middle: the checkpoint booth and a barbed-wire fence receding to the horizon.
Right (inside Velmora): the border post building with three armed guards facing the fence.

The sky, sun and lit windows follow the shift clock (06:00 dawn to 18:00 dusk).
Everything is drawn with the same GL renderer as the rest of the game.

Hooks for later events (e.g. someone jumping the fence): GUARD_SPOTS / BorderView.guards
(each guard has 'alive'), BUILDING (x0, top, x1, base) and fence_x(y).
"""
import math
import random

import numpy as np

from game import art

W, H = 556, 118          # view size
HZ = 30                  # horizon line
FX_NEAR, FX_FAR = 230, 400   # fence line: x at the bottom edge and at the horizon
ROAD_Y0, ROAD_Y1 = 102, 116
LANE_Q = 113             # queue feet line at the booth
DOOR_X = 258             # booth door on the outside
EXIT_X = 314             # booth exit on the inside
WALK = 26                # walking speed, px/s
GUARD_COAT = (0.20, 0.27, 0.18)
POST_COAT = (0.22, 0.30, 0.55)           # the border post's riflemen
BUILDING = (372, 54, 548, 97)            # border post: x0, roof y, x1, base y
GUARD_SPOTS = [(344, 78), (350, 91), (356, 104)]   # three guards between fence and building
RUN_FROM = (196, 72)     # where the day-3 runner breaks out of the crowd
RUN_TO = (460, 94)       # ... and the border post door he runs for


def lerp(a, b, t):
    return a + (b - a) * t


def lerpc(a, b, t):
    return tuple(lerp(x, y, t) for x, y in zip(a, b))


def mul(c, k):
    return tuple(v * k for v in c[:3]) + tuple(c[3:])


def fence_x(y):
    return FX_NEAR + (FX_FAR - FX_NEAR) * (H - y) / (H - HZ)


def depth(y):
    return (y - HZ) / (H - HZ)


def person_h(y):
    return 2.5 + 7.5 * depth(y)


SKY_KEYS = [  # (day fraction, top colour, horizon colour)
    (0.00, (0.28, 0.28, 0.48), (0.98, 0.62, 0.40)),
    (0.22, (0.36, 0.55, 0.80), (0.80, 0.84, 0.86)),
    (0.78, (0.36, 0.55, 0.80), (0.80, 0.84, 0.86)),
    (1.00, (0.15, 0.14, 0.30), (0.92, 0.45, 0.30)),
]


def sky_at(f):
    for (f0, t0, b0), (f1, t1, b1) in zip(SKY_KEYS, SKY_KEYS[1:]):
        if f <= f1:
            k = (f - f0) / (f1 - f0)
            return lerpc(t0, t1, k), lerpc(b0, b1, k)
    return SKY_KEYS[-1][1], SKY_KEYS[-1][2]


# ------------------------------------------------------------------ the snake queue
# Lanes on the outside, nearest first: (feet y, left x, right x). Lane 0 ends at the booth
# door; the path runs left, U-turns, runs right, U-turns ... into the distance.
LANES = [(113, 34, 246), (97, 42, 228), (83, 50, 220), (71, 58, 212), (61, 66, 204)]
MOB = (40, 190, 40, 56)   # x0, x1, y0, y1: the loose mob at the snake's tail
CROWD_COL = (0.10, 0.10, 0.12)
FAR_COL = (0.30, 0.29, 0.31)


def _turn_x(i):
    """x of the U-turn between lane i and lane i+1 (left for even i, right for odd)."""
    a, b = LANES[i], LANES[i + 1]
    return (a[1] + b[1]) / 2 if i % 2 == 0 else (a[2] + b[2]) / 2


def build_path():
    """The queue's centre line as a polyline, starting at the booth door."""
    pts = [(LANES[0][2], LANES[0][0])]
    for i in range(len(LANES) - 1):
        y0, y1 = LANES[i][0], LANES[i + 1][0]
        cx, cy, ry = _turn_x(i), (y0 + y1) / 2, (y0 - y1) / 2
        rx = ry * 0.8
        side = -1 if i % 2 == 0 else 1
        for j in range(13):
            th = math.pi * j / 12
            pts.append((cx + side * rx * math.sin(th), cy + ry * math.cos(th)))
    last = LANES[-1]
    pts.append((last[2] if len(LANES) % 2 == 0 else last[1], last[0]))
    return pts


PATH = build_path()


def build_slots():
    """Standing spots along the snake (single file), front (door) first, then the mob."""
    r = random.Random(7)
    dense = []                                   # the path sampled every 0.5 px
    for (x0, y0), (x1, y1) in zip(PATH, PATH[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 0.5))
        for j in range(n):
            dense.append((lerp(x0, x1, j / n), lerp(y0, y1, j / n), x1 - x0, y1 - y0))
    slots, acc, px, py = [], 0.0, None, None
    for x, y, dx, dy in dense:
        if px is not None:
            acc += math.hypot(x - px, y - py)
        px, py = x, y
        k = depth(y)
        if acc < 1.8 + 3.4 * k and slots:
            continue
        acc = 0.0
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        side = r.uniform(-1, 1)
        slots.append(dict(x=x + side * nx * (0.8 + 1.4 * k), y=y + side * ny * (0.5 + 0.8 * k),
                          h=person_h(y) * r.uniform(0.88, 1.05), k=k,
                          ph=r.uniform(0, 6.28), shade=r.randrange(3)))
    global N_PATH
    N_PATH = len(slots)
    # the tail: a loose mob still waiting to get into the lanes, nearest the snake's end first
    ex, ey = PATH[-1]
    mob = []
    for _ in range(220):
        mx, my = r.uniform(MOB[0], MOB[1]), r.uniform(MOB[2], MOB[3])
        mob.append((math.hypot(mx - ex, (my - ey) * 3), mx, my))
    for _, mx, my in sorted(mob):
        slots.append(dict(x=mx, y=my, h=person_h(my) * r.uniform(0.85, 1.05), k=depth(my),
                          ph=r.uniform(0, 6.28), shade=r.randrange(3)))
    return slots


SLOTS = build_slots()
S_X = np.array([s['x'] for s in SLOTS], np.float32)
S_Y = np.array([s['y'] for s in SLOTS], np.float32)
S_H = np.array([s['h'] for s in SLOTS], np.float32)
S_K = np.array([s['k'] for s in SLOTS], np.float32)
S_PH = np.array([s['ph'] for s in SLOTS], np.float32)
S_SHADE = np.array([s['shade'] for s in SLOTS])
SHADE_MUL = np.array([0.85, 1.0, 1.3], np.float32)


def _sil_template():
    """One silhouette (feet at 0,0, height 1) as a flat list of triangle corners."""
    pts = []
    sw, hw = 0.21, 0.15
    a, b, c, d = (-sw, -0.80), (sw, -0.80), (hw, 0.0), (-hw, 0.0)
    pts += [a, b, c, a, c, d]
    r, cy, n = 0.14, -0.90, 7
    prev = (r, cy)
    for i in range(1, n + 1):
        t = 2 * math.pi * i / n
        cur = (math.cos(t) * r, cy + math.sin(t) * r)
        pts += [(0.0, cy), prev, cur]
        prev = cur
    return np.array(pts, np.float32)


SIL_T = _sil_template()


class BorderView:
    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.crowd = 0        # how many of SLOTS are filled
        self.advance = 0.0    # 1 right after someone is called: the crowd shuffles forward
        self.walkers = []     # people moving in or out of the booth
        self.smoke = []
        self.t = 0.0
        self.frac = 1.0
        r = random.Random(42)
        self.rocks = [(r.uniform(8, 240), r.uniform(HZ + 8, 98), r.uniform(2, 5)) for _ in range(14)]
        self.window_seed = [r.random() for _ in range(80)]
        # the desperate: people pressed against the fence, and a tent camp
        self.clingers = []
        for _ in range(34):
            y = r.uniform(46, 78)
            self.clingers.append(dict(y=y, dx=r.uniform(2, 14), ph=r.uniform(0, 6.28),
                                      arm=r.random() < 0.55, h=person_h(y) * 1.1))
        self.tents = [(r.uniform(10, 150), r.uniform(HZ + 5, HZ + 14)) for _ in range(6)]
        self.tents.sort(key=lambda t: t[1])
        # the border post's guards, rifles aimed at the fence
        self.guards = [dict(x=x, y=y, h=person_h(y) * 1.6, alive=True, ph=i * 1.7)
                       for i, (x, y) in enumerate(GUARD_SPOTS)]
        # day 3: the fence runner / bomber
        self.runner = None
        self.alarm = False
        self.sniper = False    # the inspector took the rifle: the guards only miss, the shot is yours
        self.shots = []        # [x0, y0, x1, y1, life]
        self.blast = None      # dict(t, x, y) once the bomb goes off
        self.debris = []       # [x, y, vx, vy, life]
        self.black = []        # smoke from the burning post: [x, y, r, a]
        self.damaged = False
        self.breach = None     # (x, y) where the fence was blown open
        self.impacts = []      # missed bullets: [x, y, life, kind] kind 0 = dust, 1 = spark on wire
        self.fire = []         # burning bits flung by the blast: [x, y, vx, vy, life]
        self.events = []       # 'down' / 'boom' for the game to pick up
        self.anger = 0.0       # 0..1 from the People meter: fists and placards in the line

    # ------------------------------------------------------- the bomber
    def start_runner(self):
        """Someone breaks from the line, runs at the fence, climbs it and heads for the post."""
        fx = fence_x(RUN_FROM[1])
        self.runner = dict(x=RUN_FROM[0], y=RUN_FROM[1], phase='approach', t=0.0, walk=0.0,
                           fx=fx, h=person_h(RUN_FROM[1]) * 1.1, lift=0.0)

    def raise_alarm(self):
        self.alarm = True

    def pop_events(self):
        ev, self.events = self.events, []
        return ev

    def _update_runner(self, dt):
        """approach -> plant (a charge on the fence) -> breach (it blows a hole) -> run -> boom,
        or 'down' if the guards, alerted by your alarm, finally hit him."""
        r = self.runner
        if r is None:
            return
        r['t'] += dt
        r['walk'] += dt * 12
        if r['phase'] == 'approach':
            r['x'] += 44 * dt
            if r['x'] >= r['fx'] - 6:
                r['x'], r['phase'], r['t'] = r['fx'] - 6, 'plant', 0.0
        elif r['phase'] == 'plant':                       # crouched at the wire, sparks from the fuse
            r['walk'] = 0.0
            if self.rng.random() < dt * 30:
                self.impacts.append([r['fx'] + self.rng.uniform(-2, 2), r['y'] - self.rng.uniform(2, 8), 0.25, 1])
            if r['t'] > 1.3:
                r['phase'], r['t'] = 'back', 0.0
        elif r['phase'] == 'back':                        # steps away from the charge...
            r['x'] -= 22 * dt
            if r['t'] > 0.45:
                self._breach(r['fx'], r['y'])
                r['phase'], r['t'] = 'run', 0.0
        elif r['phase'] == 'run':                         # ...and runs through the hole for the door
            dx, dy = RUN_TO[0] - r['x'], RUN_TO[1] - r['y']
            dist = math.hypot(dx, dy)
            step = 36 * dt
            if dist <= step:
                r['x'], r['y'] = RUN_TO
                self._explode(r['x'], r['y'] - 4)
                self.runner = None
                return
            r['x'] += dx / dist * step
            r['y'] += dy / dist * step + math.sin(r['t'] * 7) * 14 * dt     # zig-zags under fire
            r['h'] = person_h(r['y']) * 1.1
        # gunfire: with your alarm the guards open up as soon as he is at the wire, and after a
        # few missed volleys they hit him short of the door. Without it they react late, and miss.
        if r['phase'] in ('plant', 'back', 'run'):
            firing = self.alarm or (r['phase'] == 'run' and r['t'] > 0.9)
            if firing:
                if 'fire_t' not in r:
                    r['fire_t'] = 0.0
                    left = math.hypot(RUN_TO[0] - r['x'], RUN_TO[1] - r['y']) / 36 + (1.8 if r['phase'] != 'run' else 0)
                    r['hit_at'] = max(0.7, min(2.6, left - 0.35)) if self.alarm and not self.sniper else None
                r['fire_t'] += dt
                if self.rng.random() < dt * 11:
                    self._shoot(r, hit=False)
                if r['hit_at'] is not None and r['fire_t'] >= r['hit_at'] and r['phase'] == 'run':
                    self._shoot(r, hit=True)
                    r['phase'], r['lift'] = 'down', 0.0
                    self.events.append('down')

    def rifle_shot(self, x, y):
        """The inspector fires at (x, y) in view units. True if it hits the runner."""
        r = self.runner
        if r and r['phase'] in ('plant', 'back', 'run'):
            h = r['h']
            top, foot = r['y'] - r['lift'] - h * 1.1, r['y'] - r['lift'] + 1.5
            if abs(x - r['x']) < max(3.0, h * 0.45) and top < y < foot:
                r['phase'], r['lift'] = 'down', 0.0
                self.events.append('down')
                self.impacts.append([r['x'], r['y'] - h * 0.6, 0.5, 0])
                return True
        if y > HZ:
            self.impacts.append([x, y, 0.7, 0])          # dust where the round lands
        return False

    def _shoot(self, r, hit):
        """A rifle shot from one of the guards. A miss kicks up dust or sparks off the wire."""
        gd = self.rng.choice([g for g in self.guards if g['alive']] or self.guards)
        h = gd['h']
        x0, y0 = gd['x'] - h * 0.70, gd['y'] - h * 0.68
        if hit:
            x1, y1 = r['x'], r['y'] - r['h'] * 0.6
        elif self.rng.random() < 0.35:                    # pings off the fence
            y1 = r['y'] - self.rng.uniform(2, 20) * depth(r['y'])
            x1 = fence_x(r['y']) + self.rng.uniform(-6, 6)
            self.impacts.append([x1, y1, 0.3, 1])
        else:                                             # into the ground around him
            x1 = r['x'] + self.rng.uniform(-14, 14)
            y1 = r['y'] + self.rng.uniform(-3, 4)
            self.impacts.append([x1, y1, 0.7, 0])
        self.shots.append([x0, y0, x1, y1, 0.12])
        self.events.append('shot')

    def _breach(self, x, y):
        """The charge on the fence goes off: a hole torn through the wire."""
        self.breach = (x, y)
        self.events.append('breach')
        for _ in range(26):
            a = self.rng.uniform(math.pi * 1.05, math.pi * 1.95)
            sp = self.rng.uniform(15, 60)
            self.debris.append([x, y - 6, math.cos(a) * sp, math.sin(a) * sp, self.rng.uniform(0.4, 0.9)])
        for _ in range(8):
            self.black.append([x + self.rng.uniform(-4, 4), y - self.rng.uniform(2, 10), 3.0, 0.7])
        self.blast_small = dict(t=0.0, x=x, y=y - 8)

    def _explode(self, x, y):
        self.blast = dict(t=0.0, x=x, y=y)
        self.events.append('boom')
        for _ in range(90):
            a = self.rng.uniform(math.pi, 2 * math.pi)
            sp = self.rng.uniform(25, 150)
            self.debris.append([x, y, math.cos(a) * sp, math.sin(a) * sp, self.rng.uniform(0.6, 1.8)])
        for _ in range(24):                               # burning bits arcing out
            a = self.rng.uniform(math.pi * 1.1, math.pi * 1.9)
            sp = self.rng.uniform(30, 110)
            self.fire.append([x, y - 4, math.cos(a) * sp, math.sin(a) * sp, self.rng.uniform(0.8, 1.8)])
        for i in range(26):                               # a column of black smoke
            self.black.append([x + self.rng.uniform(-14, 14), y - self.rng.uniform(0, 30), 4 + self.rng.random() * 6, 1.0])

    def _update_blast(self, dt):
        for s in self.shots:
            s[4] -= dt
        self.shots = [s for s in self.shots if s[4] > 0]
        for m in self.impacts:
            m[2] -= dt
        self.impacts = [m for m in self.impacts if m[2] > 0]
        for p in self.debris:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 120 * dt
            p[4] -= dt
        self.debris = [p for p in self.debris if p[4] > 0]
        for p in self.fire:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 90 * dt
            p[4] -= dt
        self.fire = [p for p in self.fire if p[4] > 0]
        bs = getattr(self, 'blast_small', None)
        if bs:
            bs['t'] += dt
            if bs['t'] > 0.8:
                self.blast_small = None
        if self.blast:
            self.blast['t'] += dt
            if self.blast['t'] > 0.12 and not self.damaged:
                self.damaged = True
                for gd in self.guards:
                    gd['alive'] = False
        if self.damaged and self.rng.random() < dt * 14:           # the post burns for the rest of the day
            self.black.append([self.rng.uniform(440, 482), BUILDING[3] - 14, 2.5 + self.rng.random() * 2, 0.9])
        if self.breach and self.rng.random() < dt * 2:             # the torn wire smoulders
            self.black.append([self.breach[0] + self.rng.uniform(-2, 2), self.breach[1] - 6, 1.5, 0.4])
        for s in self.black:
            s[0] += dt * 5
            s[1] -= dt * 9
            s[2] += dt * 3
            s[3] -= dt * 0.18
        self.black = [s for s in self.black if s[3] > 0 and s[1] > -10]

    def _draw_anger(self, g, light):
        """An angry crowd: raised fists and protest placards along the front lanes."""
        n = int(self.anger * 14)
        if n == 0:
            return
        arm_c = mul(CROWD_COL, light)
        for i in range(n):
            j = (i * 11 + 3) % min(self.crowd, 120) if self.crowd else 0
            if j >= self.crowd:
                continue
            s = SLOTS[j]
            x, y, h = s['x'], s['y'], s['h']
            wave = math.sin(self.t * 5 + s['ph']) * 0.3
            top = (x + h * (0.15 + wave * 0.3), y - h * 1.35)
            if i % 3 == 0:                                   # placard on a stick
                g.line(x + h * 0.1, y - h * 0.8, top[0], top[1], max(0.5, h * 0.06), (0.35, 0.28, 0.20))
                g.rect(top[0] - h * 0.3, top[1] - h * 0.3, h * 0.6, h * 0.32, mul((0.92, 0.90, 0.84), light))
                g.rect(top[0] - h * 0.22, top[1] - h * 0.2, h * 0.44, h * 0.08, (0.75, 0.15, 0.12))
            else:                                            # raised fist
                g.line(x + h * 0.12, y - h * 0.78, top[0], top[1] + h * 0.2, max(0.6, h * 0.09), arm_c)
                g.circle(top[0], top[1] + h * 0.18, h * 0.08, arm_c, seg=6)

    def _draw_event(self, g, light):
        """Runner, gunfire, explosion, fire and smoke."""
        self._draw_anger(g, light)
        r = self.runner
        if r is not None:
            p = dict(x=r['x'], y=r['y'] - r['lift'], h=r['h'], coat=(0.45, 0.12, 0.10),
                     skin=art.SKIN[1], walk=r['walk'], moving=r['phase'] != 'down')
            if r['phase'] == 'down':
                g.rect(r['x'] - r['h'] * 0.5, r['y'] - 2, r['h'], 2.2, mul((0.45, 0.12, 0.10), light))
                g.circle(r['x'] + r['h'] * 0.55, r['y'] - 1.2, r['h'] * 0.12, mul(art.SKIN[1], light), seg=8)
            else:
                self._draw_person(g, p, light)
                if r['phase'] == 'plant':                       # arms out to the wire, a lit fuse
                    hx, hy = p['x'], p['y'] - p['h'] * 0.6
                    g.line(hx, hy, hx + 5, hy - 1, 1.2, mul((0.45, 0.12, 0.10), light))
                    g.rect(r['fx'] - 1.5, r['y'] - 6, 3, 2.4, (0.30, 0.22, 0.12))
        for x, y, life, kind in self.impacts:
            if kind == 0:                                       # dust kicked up by a miss
                k = 1 - life / 0.7
                g.circle(x, y - 2 * k, 1.2 + 3 * k, (0.62, 0.58, 0.50, 0.7 * (1 - k)), seg=10)
            else:                                               # sparks off the wire
                a = life / 0.3
                for j in range(3):
                    ang = j * 2.1 + x
                    g.line(x, y, x + math.cos(ang) * 3 * a, y + math.sin(ang) * 3 * a, 0.6, (1.0, 0.85, 0.4, a))
        for x0, y0, x1, y1, life in self.shots:
            a = life / 0.12
            g.line(x0, y0, x1, y1, 0.8, (1.0, 0.92, 0.55, 0.85 * a))
            g.circle(x0, y0, 2.2, (1.0, 0.85, 0.40, a), seg=8)
        for gd in self.guards:
            if not gd['alive']:                                 # fallen at their post
                h = gd['h']
                g.rect(gd['x'] - h * 0.5, gd['y'] - 2.2, h, 2.4, mul((0.10, 0.12, 0.22), light))
        if self.damaged:                                        # fire in the doorway
            for i in range(5):
                fl = 0.6 + 0.4 * math.sin(self.t * (9 + i) + i)
                g.circle(452 + i * 4.5, BUILDING[3] - 8 - fl * 3, 2.5 + fl * 2, (1.0, 0.45 + 0.1 * i, 0.15, 0.75), seg=10)
        for sx, sy, rr, a in self.black:
            g.circle(sx, sy, rr, (0.10, 0.10, 0.10, 0.55 * a), seg=12)
        bs = getattr(self, 'blast_small', None)
        if bs:                                                  # the fence charge
            t = bs['t']
            g.circle(bs['x'], bs['y'], 3 + 30 * t, (1.0, 0.95, 0.8, max(0.0, 0.4 - t)), seg=20)
            g.circle(bs['x'], bs['y'], 2 + 10 * min(t, 0.3), (1.0, 0.6, 0.2, max(0.0, 1 - 1.6 * t)), seg=16)
        b = self.blast
        if b and b['t'] < 2.4:                                  # the main blast: flash, fireball, rising mushroom
            t = b['t']
            if t < 0.15:
                g.rect(0, 0, W, H, (1.0, 0.95, 0.85, 0.7 * (1 - t / 0.15)))
            g.circle(b['x'], b['y'], 10 + 160 * t, (1.0, 0.95, 0.8, max(0.0, 0.45 - 0.5 * t)), seg=32)
            for j in range(4):
                rise = 30 * min(t, 1.2) * (j / 3)
                rr = (8 + 30 * min(t, 0.6)) * (1 - 0.18 * j)
                a = max(0.0, 1 - 0.55 * t)
                g.circle(b['x'] + (j - 1.5) * 3, b['y'] - rise, rr, (1.0, 0.45 + 0.12 * j, 0.12, a), seg=24)
            g.circle(b['x'], b['y'] - 2, 4 + 18 * min(t, 0.4), (1.0, 0.95, 0.65, max(0.0, 1 - 1.4 * t)), seg=20)
        for x, y, vx, vy, life in self.fire:
            g.circle(x, y, 1.2, (1.0, 0.6, 0.15, min(1.0, life)), seg=6)
            t = b['t']
            g.circle(b['x'], b['y'], 6 + 70 * t, (1.0, 0.95, 0.8, max(0.0, 0.5 - t)), seg=28)       # shock ring
            g.circle(b['x'], b['y'], 4 + 26 * min(t, 0.5), (1.0, 0.55, 0.15, max(0.0, 1 - t)), seg=24)
            g.circle(b['x'], b['y'], 2 + 14 * min(t, 0.4), (1.0, 0.90, 0.55, max(0.0, 1 - 1.5 * t)), seg=20)
        for x, y, vx, vy, life in self.debris:
            g.rect(x, y, 1.6, 1.6, (0.15, 0.13, 0.12, min(1.0, life)))

    @staticmethod
    def crowd_for(n_queue):
        """Queue size 1..16 -> how many silhouettes stand in the snake."""
        frac = max(0.0, min(1.0, n_queue / 16))
        return int(24 + (len(SLOTS) - 24) * frac) if n_queue else 0

    # ----------------------------------------------------------- people
    def _person(self, x, y=LANE_Q, coat=None, skin=None):
        r = self.rng
        return dict(x=x, y=y, h=person_h(y) * r.uniform(1.0, 1.12),
                    coat=coat if coat is not None else r.choice(art.COAT),
                    skin=skin if skin is not None else r.choice(art.SKIN),
                    walk=r.uniform(0, 6), moving=False, vx=0.0)

    def fill(self, n):
        """Start of a shift: the crowd is already waiting."""
        self.crowd = self.crowd_for(n)
        self.frac = n / 16
        self.walkers = []

    def call(self, coat_idx, skin_idx):
        """Someone from the front of the crowd steps into the booth."""
        s = SLOTS[0]
        p = self._person(s['x'], LANE_Q)
        p.update(vx=WALK, stop=DOOR_X + 3, sil=True, h=s['h'])
        self.walkers.append(p)
        self.advance = 1.0

    def leave(self, decision, coat_idx, skin_idx):
        coat, skin = art.COAT[coat_idx], art.SKIN[skin_idx]
        if decision == 'approve':          # into Velmora
            self.walkers.append(dict(self._person(EXIT_X, 112, coat, skin), vx=WALK))
        elif decision == 'deny':           # turned back, out past the crowd
            p = self._person(DOOR_X - 2, 117)
            p.update(vx=-WALK, sil=True)
            self.walkers.append(p)
        else:                              # detained: escorted inside by a guard
            self.walkers.append(dict(self._person(EXIT_X, 112, coat, skin), vx=WALK * 0.8))
            g = self._person(EXIT_X - 9, 109, GUARD_COAT, art.SKIN[2])
            g.update(vx=WALK * 0.8, h=person_h(109) * 1.2, guard=True)
            self.walkers.append(g)

    def update(self, dt, n):
        self.t += dt
        self.frac = n / 16
        target = self.crowd_for(n)
        if self.crowd < target:            # newcomers arrive at the back
            self.crowd = min(target, self.crowd + max(1, int(dt * 30)))
        elif self.crowd > target:          # the back gives up
            self.crowd = max(target, self.crowd - max(1, int(dt * 30)))
        self.advance = max(0.0, self.advance - dt * 1.6)
        keep = []
        for w in self.walkers:
            w['x'] += w['vx'] * dt
            w['walk'] += dt * 9
            w['moving'] = True
            if 'stop' in w and w['x'] >= w['stop']:
                continue
            if -12 < w['x'] < W + 12:
                keep.append(w)
        self.walkers = keep
        # stove-pipe smoke from the border post
        if self.rng.random() < dt * 2.2:
            self.smoke.append([539.5, BUILDING[1] - 12.0, 2.0, 1.0])
        for s in self.smoke:
            s[0] += dt * 6
            s[1] -= dt * 7
            s[2] += dt * 2.2
            s[3] -= dt * 0.22
        self.smoke = [s for s in self.smoke if s[3] > 0 and s[1] > 1]
        self._update_runner(dt)
        self._update_blast(dt)

    # -------------------------------------------------------------- draw
    def draw(self, g, ox, oy, day_frac, scale=1.0):
        """Static scenery is drawn once into cached vertex arrays and rebuilt only when the
        light changes (240 steps per shift); people, smoke, flag and lights are drawn live.
        Everything is drawn in the view's own 556x118 units, then scaled and moved in one go."""
        f = max(0.0, min(1.0, day_frac))
        sun_h = math.sin(math.pi * f)              # 0 at dawn/dusk, 1 at noon
        light = 0.70 + 0.30 * sun_h
        dark = 1.0 - sun_h
        start = len(g.parts)
        key = (int(f * 240), self._clinger_count(), self.damaged, self.breach)
        if getattr(self, '_key', None) != key:
            self._key = key
            self._back = self._capture(g, lambda: self._static_back(g, f, light, dark))
            self._front = self._capture(g, lambda: self._static_front(g, light, dark))
            self._ropes = [(self._rope_y(li), self._capture(g, lambda li=li: self._draw_rope(g, li, light)))
                           for li in range(len(LANES) - 2, -1, -1)]          # far first

        g.parts.append(self._back)
        self._draw_fire(g, dark)
        self._draw_searchlight(g, dark)
        g.parts.append(self._front)
        for sx, sy, r, a in self.smoke:
            g.circle(sx, sy, r, (0.80, 0.80, 0.82, 0.45 * a), seg=14)
        self._draw_flag(g, light)
        self._draw_crowd(g, light)
        self._draw_guards(g, light)
        self._draw_event(g, light)

        # people walking in or out of the booth, back lane first
        for p in sorted(self.walkers, key=lambda p: p['y']):
            if 2 < p['x'] < W - 2:
                if p.get('sil'):
                    pts = []
                    bob = abs(math.sin(p['walk'])) * 0.6
                    self._sil(pts, p['x'], p['y'] - bob, p['h'], math.sin(p['walk']) * 1.6)
                    g.triangles(pts, mul(CROWD_COL, light))
                else:
                    self._draw_person(g, p, light)

        g.frame(-3, -3, W + 6, H + 6, 3, (0.06, 0.07, 0.07))
        arr = np.concatenate(g.parts[start:])
        del g.parts[start:]
        arr[:, 0] = arr[:, 0] * scale + ox
        arr[:, 1] = arr[:, 1] * scale + oy
        g.parts.append(arr)

    @staticmethod
    def _capture(g, fn):
        """Run draw calls and return their triangles as one array instead of drawing them."""
        start = len(g.parts)
        fn()
        arr = np.concatenate(g.parts[start:]) if len(g.parts) > start else np.zeros((0, 8), np.float32)
        del g.parts[start:]
        return arr

    def _static_back(self, g, f, light, dark):
        sun_h = math.sin(math.pi * f)
        # sky, sun, hills, a distant city skyline inside Velmora
        top, bot = sky_at(f)
        g.vgrad(0, 0, W, HZ, top, bot)
        sx, sy = 30 + f * (W - 60), HZ + 4 - sun_h * 30
        g.glow(sx, sy, 60, 34, (1.0, 0.75, 0.45, 0.22 + 0.25 * dark))     # the sky lit around the sun
        g.glow(sx, sy, 20, 20, (1.0, 0.88, 0.60, 0.55))
        g.ball(sx, sy, 6, 6, (1.0, 0.94, 0.76))
        g.glow(W / 2, HZ, W * 0.7, 10, (1.0, 0.80, 0.60, 0.18 * (0.4 + dark)))   # horizon glow
        hill = mul((0.42, 0.40, 0.46), light)
        g.polygon([(0, HZ), (0, HZ - 9), (50, HZ - 14), (120, HZ - 6), (180, HZ)], hill)
        g.polygon([(140, HZ), (210, HZ - 11), (290, HZ - 4), (300, HZ)], mul(hill, 0.95))
        city = mul((0.50, 0.52, 0.58), light)
        for bx, bw, bh in ((410, 14, 10), (426, 9, 16), (437, 18, 8), (470, 11, 13), (484, 22, 6),
                           (512, 8, 18), (522, 16, 11)):
            g.rect(bx, HZ - bh, bw, bh, city)
        g.text('OUTSIDE', 6, 15, 1, (1, 1, 1, 0.75))
        g.text('VELMORA', W - 6, 21, 1, (1, 1, 1, 0.75), 'right')

        # ground: barren outside; grass, then the concrete yard of the border post inside
        out_g, in_g = mul((0.56, 0.50, 0.39), light), mul((0.40, 0.50, 0.34), light)
        g.polygon([(0, HZ), (FX_FAR, HZ), (FX_NEAR, H), (0, H)], out_g)
        g.polygon([(FX_FAR, HZ), (W, HZ), (W, H), (FX_NEAR, H)], in_g)
        g.polygon([(fence_x(60), 60), (W, 60), (W, H), (FX_NEAR, H)], mul((0.55, 0.55, 0.53), light))
        for yy in (72, 86):                                    # expansion joints in the concrete
            g.rect(fence_x(yy), yy, W - fence_x(yy), 0.8, mul((0.46, 0.46, 0.44), light))
        g.vgrad(0, HZ, W, 18, (0.7, 0.75, 0.85, 0.28), (0.7, 0.75, 0.85, 0.0))   # haze
        g.vgrad(0, H - 34, W, 34, (0, 0, 0, 0.0), (0, 0, 0, 0.16))              # foreground falls into shade
        sx = 30 + f * (W - 60)                                                  # warm light on the ground
        g.glow(sx, HZ + 14, 150, 24, (1.0, 0.85, 0.6, 0.10 + 0.10 * dark))
        for rx, ry, rr in self.rocks:
            k = depth(ry)
            g.ellipse(rx, ry, rr * (0.6 + k), rr * 0.5 * (0.6 + k), mul((0.42, 0.38, 0.32), light), seg=10)
        # dead tree
        tc = mul((0.30, 0.24, 0.18), light)
        g.line(10, 60, 12, 38, 2.0, tc)
        g.line(11, 47, 4, 41, 1.2, tc)
        g.line(11, 44, 18, 38, 1.2, tc)
        self._draw_camp(g, light, dark)

        # road: dirt outside, asphalt inside, concrete apron at the booth
        g.rect(0, ROAD_Y0 + 6, 262, ROAD_Y1 - ROAD_Y0 - 6, mul((0.47, 0.42, 0.34), light))
        g.rect(310, ROAD_Y0, W - 310, ROAD_Y1 - ROAD_Y0, mul((0.32, 0.33, 0.35), light))
        g.rect(250, ROAD_Y0 - 2, 70, ROAD_Y1 - ROAD_Y0 + 2, mul((0.58, 0.57, 0.54), light))
        for x in range(330, W, 18):
            g.rect(x, 108.5, 9, 1.5, mul((0.9, 0.88, 0.7), light))
        # the trodden walkway the queue snakes along
        path_c = mul((0.62, 0.56, 0.45), light)
        for (x0, y0), (x1, y1) in zip(PATH, PATH[1:]):
            k = depth((y0 + y1) / 2)
            g.line(x0, y0, x1, y1, 3 + 6 * k, path_c)
            g.circle(x1, y1, (3 + 6 * k) / 2, path_c, seg=8)

    def _static_front(self, g, light, dark):
        self._draw_fence(g, light)             # back to front
        self._draw_clingers(g, light)          # on the outside face of the fence
        self._draw_post(g, light, dark)
        self._draw_booth(g, light, dark)

    # ---------------------------------------------------------- the crowd
    @staticmethod
    def _sil(pts, x, y, h, step=0.0):
        """Append triangles for one dark silhouette standing with feet at (x, y)."""
        sw, hw = h * 0.21, h * 0.15
        top = y - h * 0.80
        a, b, c, d = (x - sw, top), (x + sw, top), (x + hw + step * 0.3, y), (x - hw - step * 0.3, y)
        pts += [a, b, c, a, c, d]
        r = h * 0.14
        cy = y - h * 0.90
        n = 7
        prev = (x + r, cy)
        for i in range(1, n + 1):
            t = 2 * math.pi * i / n
            cur = (x + math.cos(t) * r, cy + math.sin(t) * r)
            pts += [(x, cy), prev, cur]
            prev = cur

    @staticmethod
    def _rope_y(li):
        return (LANES[li][0] + LANES[li + 1][0]) / 2 + 0.5

    def _draw_rope(self, g, li, light):
        """Rope with posts between lane li and li+1, open at the U-turn end."""
        (_, a0, b0), (_, a1, b1) = LANES[li], LANES[li + 1]
        ry = self._rope_y(li)
        k = depth(ry)
        lo, hi = min(a0, a1) - 4, max(b0, b1) + 4
        if li % 2 == 0:
            lo = _turn_x(li) + 4
        else:
            hi = _turn_x(li) - 4
        ph = 1.5 + 3.5 * k
        g.rect(lo, ry - ph * 0.8, hi - lo, max(0.7, 1.1 * k), mul((0.70, 0.18, 0.13), light))
        n = max(3, int((hi - lo) / 22))
        for i in range(n + 1):
            px = lerp(lo, hi, i / n)
            g.rect(px - 0.6, ry - ph, 1.2, ph + 0.4, mul((0.62, 0.60, 0.52), light))

    def _draw_crowd(self, g, light):
        """Hundreds of anonymous silhouettes packed along the snake.
        Built with numpy in one go: every silhouette is the same unit template, scaled and
        moved, coloured per person, sorted back to front and interleaved with the ropes."""
        n = min(self.crowd, len(SLOTS))
        if n == 0:
            for _, rope in self._ropes:
                g.parts.append(rope)
            return
        idx = np.arange(n)
        nxt = np.where(idx < N_PATH - 1, idx + 1, idx)   # start one step back, shuffle forward
        a = self.advance
        sway = np.sin(self.t * 1.1 + S_PH[idx]) * 0.35 * S_K[idx]
        x = S_X[idx] + (S_X[nxt] - S_X[idx]) * a + sway
        y = S_Y[idx] + (S_Y[nxt] - S_Y[idx]) * a
        h = S_H[idx]
        k = S_K[idx]
        nv = len(SIL_T)
        arr = np.empty((n, nv, 8), np.float32)
        arr[:, :, 0] = x[:, None] + SIL_T[None, :, 0] * h[:, None]
        arr[:, :, 1] = y[:, None] + SIL_T[None, :, 1] * h[:, None]
        arr[:, :, 2:4] = g.white_uv
        far, near = np.array(FAR_COL, np.float32), np.array(CROWD_COL, np.float32)
        col = (far[None] + (near - far)[None] * k[:, None]) * (light * SHADE_MUL[S_SHADE[idx]])[:, None]
        arr[:, :, 4:7] = np.minimum(col, 1.0)[:, None, :]
        arr[:, :, 7] = 1.0
        order = np.argsort(y, kind='stable')
        ys = y[order]
        prev = 0
        for ry, rope in self._ropes:
            cut = int(np.searchsorted(ys, ry))
            if cut > prev:
                g._push(arr[order[prev:cut]].reshape(-1, 8))
            g.parts.append(rope)
            prev = max(prev, cut)
        if prev < n:
            g._push(arr[order[prev:]].reshape(-1, 8))

    def _clinger_count(self):
        return int(6 + (len(self.clingers) - 6) * self.frac)

    def _draw_clingers(self, g, light):
        """People pressed up against the fence on the outside, some reaching up the wire."""
        col = mul((0.16, 0.16, 0.18), light)
        pts = []
        for c in self.clingers[:self._clinger_count()]:
            y = c['y']
            x = fence_x(y) - c['dx'] * (0.5 + depth(y))
            h = c['h']
            self._sil(pts, x, y, h)
            if c['arm']:
                g.line(x + h * 0.12, y - h * 0.78, x + h * 0.35, y - h * 1.18, max(0.7, h * 0.08), col)
        g.triangles(pts, col)

    def _draw_camp(self, g, light, dark):
        """Makeshift tents of people who have been waiting for days."""
        for i, (x, y) in enumerate(self.tents):
            k = depth(y)
            s = 5 + 9 * k
            cloth = mul([(0.46, 0.42, 0.34), (0.38, 0.40, 0.36), (0.50, 0.36, 0.30)][i % 3], light)
            g.polygon([(x - s, y), (x, y - s * 0.8), (x + s, y)], cloth)
            g.polygon([(x - s * 0.25, y), (x, y - s * 0.55), (x + s * 0.25, y)], (0.08, 0.07, 0.07))

    def _draw_fire(self, g, dark):
        fx, fy = 92, HZ + 12
        flick = 0.8 + 0.2 * math.sin(self.t * 13) * math.sin(self.t * 7.3)
        g.circle(fx, fy, 6, (1.0, 0.55, 0.2, (0.10 + 0.25 * dark) * flick), seg=14)
        g.circle(fx, fy - 0.5, 1.4, (1.0, 0.75, 0.3, 0.6 + 0.4 * dark), seg=8)

    def _draw_guards(self, g, light):
        """One guard keeping the queue in line at the door, and the border post's three
        guards standing in a column with rifles aimed at the fence."""
        col = mul(GUARD_COAT, light)
        x, y, h = 250, 106, person_h(106) * 1.2
        pts = []
        self._sil(pts, x, y, h)
        g.triangles(pts, col)
        g.rect(x - h * 0.17, y - h * 1.05, h * 0.34, h * 0.08, (0.10, 0.13, 0.09))
        g.line(x + h * 0.22, y - h * 0.35, x + h * 0.32, y - h * 1.05, max(0.8, h * 0.07), (0.08, 0.08, 0.08))
        for gd in self.guards:
            if gd['alive']:
                self._draw_rifleman(g, gd, light)

    def _draw_rifleman(self, g, gd, light):
        x, y, h = gd['x'], gd['y'], gd['h']
        sway = math.sin(self.t * 0.9 + gd['ph']) * 0.25
        coat, dark_c = mul(POST_COAT, light), mul((0.10, 0.12, 0.22), light)
        g.ellipse(x, y + 0.4, h * 0.30, 1.1, (0, 0, 0, 0.25), seg=10)          # shadow
        g.line(x - h * 0.08, y - h * 0.45, x - h * 0.16, y, max(1.0, h * 0.11), dark_c)   # legs, braced
        g.line(x + h * 0.06, y - h * 0.45, x + h * 0.14, y, max(1.0, h * 0.11), dark_c)
        g.rect(x - h * 0.17, y - h * 0.85, h * 0.34, h * 0.44, coat)           # body
        g.circle(x, y - h * 0.93, h * 0.12, mul(art.SKIN[2], light), seg=10)  # head
        g.polygon([(x - h * 0.17, y - h * 0.96), (x - h * 0.10, y - h * 1.10),
                   (x + h * 0.12, y - h * 1.10), (x + h * 0.18, y - h * 0.96)], dark_c)   # helmet
        ry = y - h * 0.68 + sway                                              # rifle, aimed left
        g.line(x - h * 0.06, ry + h * 0.04, x - h * 0.70, ry, max(0.8, h * 0.08), (0.08, 0.08, 0.08))
        g.line(x + h * 0.10, y - h * 0.74, x - h * 0.30, ry + h * 0.02, max(0.8, h * 0.08), coat)  # arm

    def _draw_person(self, g, p, light):
        x, y, h = p['x'], p['y'], p['h']
        step = math.sin(p['walk']) * 1.8 if p['moving'] else 0.0
        bob = abs(math.sin(p['walk'])) * 0.6 if p['moving'] else math.sin(self.t * 1.3 + p['x']) * 0.25
        hip = y - h * 0.45 - bob
        leg = mul((0.18, 0.17, 0.17), light)
        g.ellipse(x, y + 0.5, h * 0.25, 1.2, (0, 0, 0, 0.25), seg=10)       # shadow
        g.line(x - 1, hip, x - 1 + step, y, 1.6, leg)
        g.line(x + 1, hip, x + 1 - step, y, 1.6, leg)
        g.rect(x - h * 0.18, y - h * 0.84 - bob, h * 0.36, h * 0.42, mul(p['coat'], light))
        g.circle(x, y - h * 0.94 - bob, h * 0.13, mul(p['skin'], light), seg=12)
        if p.get('guard'):
            g.rect(x - h * 0.15, y - h * 1.07 - bob, h * 0.30, h * 0.07, (0.12, 0.16, 0.10))

    def _draw_post(self, g, light, dark):
        """The border post building: a long concrete block with barred windows,
        a sign, a roof searchlight, flag pole and stove pipe."""
        x0, top, x1, base = BUILDING
        wall = mul((0.62, 0.60, 0.56), light)
        g.glow((x0 + x1) / 2 + 6, base + 1, (x1 - x0) * 0.62, 5, (0, 0, 0, 0.35))   # contact shadow
        g.polygon([(x1, top), (x1 + 6, top - 4), (x1 + 6, base - 4), (x1, base)], mul(wall, 0.72))   # side
        g.polygon([(x0, top), (x0 + 6, top - 4), (x1 + 6, top - 4), (x1, top)], mul(wall, 1.12))    # roof
        g.rect(x0, top, x1 - x0, base - top, wall)
        g.rect(x0, top, x1 - x0, 2, mul(wall, 0.8))                       # parapet line
        g.rect(x0, base - 4, x1 - x0, 4, mul(wall, 0.75))                 # plinth
        g.rect(x0, top + 17, x1 - x0, 1.5, mul(wall, 0.82))               # floor band
        wi = 0
        for row_y in (top + 6, top + 22):
            for wx in range(x0 + 8, x1 - 8, 18):
                if 444 < wx + 10 and wx < 476:
                    continue                                             # leave room for the door
                lit = self.window_seed[wi % len(self.window_seed)] < 0.15 + 0.75 * dark
                wi += 1
                if lit:
                    g.glow(wx + 5, row_y + 3.5, 11, 8, (1.0, 0.80, 0.45, 0.10 + 0.30 * dark))
                    g.vgrad(wx, row_y, 10, 7, (1.0, 0.90, 0.60), (0.92, 0.72, 0.38))
                else:
                    g.vgrad(wx, row_y, 10, 7, mul((0.40, 0.46, 0.54), light), mul((0.24, 0.28, 0.34), light))
                for bx in (wx + 3, wx + 6.5):
                    g.rect(bx, row_y, 0.8, 7, mul(wall, 0.5))            # bars
        # entrance with canopy
        g.rect(450, base - 19, 20, 15, mul((0.22, 0.20, 0.19), light))
        g.rect(459.5, base - 19, 1, 15, mul((0.4, 0.38, 0.36), light))
        g.rect(445, base - 22, 30, 3, mul((0.30, 0.30, 0.32), light))
        # roof: sign, searchlight, flag pole, stove pipe
        g.rect(428, top - 4, 1.5, 4, mul((0.3, 0.3, 0.3), light))
        g.rect(490, top - 4, 1.5, 4, mul((0.3, 0.3, 0.3), light))
        g.rect(422, top - 14, 76, 10, mul((0.18, 0.34, 0.22), light))
        g.text('BORDER POST', 460, top - 12, 1, (0.95, 0.93, 0.85), 'center')
        g.rect(380, top - 8, 9, 8, mul((0.30, 0.30, 0.32), light))
        g.circle(384.5, top - 6, 2.2, lerpc((0.75, 0.75, 0.70), (1.0, 0.97, 0.80), dark), seg=10)
        g.rect(512, top - 28, 1.5, 28, mul((0.75, 0.75, 0.75), light))
        g.rect(536, top - 12, 7, 12, mul((0.40, 0.36, 0.34), light))
        g.rect(535, top - 13, 9, 2, mul((0.30, 0.27, 0.25), light))
        if self.damaged:                         # after the blast: blown-in door, scorch marks
            g.ellipse(460, base - 13, 24, 12, (0.10, 0.09, 0.08, 0.45), seg=24)     # scorch
            g.ellipse(460, base - 12, 15, 9, (0.08, 0.07, 0.06, 0.55), seg=20)
            g.rect(448, base - 20, 24, 16, (0.05, 0.04, 0.04))                        # blown-in door
            crack = (0.12, 0.11, 0.10)
            for x0, y0, x1, y1 in ((446, base - 20, 438, base - 30), (438, base - 30, 441, top + 6),
                                   (474, base - 20, 483, base - 27), (483, base - 27, 480, top + 3)):
                g.line(x0, y0, x1, y1, 0.9, crack)
            for wx in (436, 476):                                                     # shattered windows
                g.rect(wx, top + 22, 10, 7, (0.06, 0.06, 0.07))
        # sandbag wall in front of the guards
        bag = mul((0.58, 0.52, 0.38), light)
        for gx, gy in GUARD_SPOTS:
            k = depth(gy)
            for j in range(3):
                g.ellipse(gx - 7 * k - 2, gy - 1 - j * 2.6 * k, 3 + 2 * k, 1.2 + 0.9 * k, mul(bag, 1 - 0.08 * j), seg=10)

    def _draw_fence(self, g, light):
        """Chain-link fence with barbed coils, receding from the booth to the horizon."""
        post_c = mul((0.22, 0.23, 0.25), light)
        mesh_c = mul((0.30, 0.32, 0.35), light) + (0.38,)
        wire_c = mul((0.62, 0.64, 0.68), light)
        ys = [HZ + (88 - HZ) * 0.83 ** i for i in range(22)]
        pts = []
        for y in ys:
            k = depth(y)
            pts.append((fence_x(y), y, 2 + 52 * k, k))
        torn = None
        if self.breach:                                   # the segment the charge tore open
            by = self.breach[1]
            torn = next((i for i, (a, b) in enumerate(zip(pts, pts[1:])) if a[1] >= by >= b[1]), None)
        for i, ((x0, y0, h0, k0), (x1, y1, h1, k1)) in enumerate(zip(pts, pts[1:])):
            if i == torn:
                self._draw_tear(g, x0, y0, h0, x1, y1, h1, k0, mesh_c, wire_c)
                continue
            g.polygon([(x0, y0), (x0, y0 - h0), (x1, y1 - h1), (x1, y1)], mesh_c)
            for frac in (0.33, 0.66):
                g.line(x0, y0 - h0 * frac, x1, y1 - h1 * frac, max(0.6, 1.3 * k0), wire_c)
            if k0 > 0.25:                     # diagonal chain-link hatching on the near panels
                for s in (0.25, 0.5, 0.75):
                    xa, ya = lerp(x0, x1, s), lerp(y0, y1, s)
                    ha = lerp(h0, h1, s)
                    g.line(xa, ya, lerp(x0, x1, s + 0.2), lerp(y0, y1, s + 0.2) - ha * 0.9, 0.7,
                           wire_c[:3] + (0.5,))
        for i, (x, y, h, k) in enumerate(pts):
            lean = 0.45 * h if torn is not None and i == torn + 1 else 0.0   # bent outward by the blast
            g.line(x, y, x - lean, y - h * (1 - 0.12 * (lean > 0)), max(1.0, 3.6 * k), post_c)
            tx, ty = x - lean, y - h * (1 - 0.12 * (lean > 0))
            g.line(tx, ty, tx - 5 * k, ty - 4 * k, max(0.8, 2.2 * k), post_c)   # outrigger arm
        for i, ((x0, y0, h0, k0), (x1, y1, h1, k1)) in enumerate(zip(pts, pts[1:])):   # barbed coils
            if i == torn:                                 # snapped: what is left sags into the gap
                for s, drop in ((0.08, 0.15), (0.9, 0.3)):
                    cx, cy = lerp(x0, x1, s) - 3 * k0, lerp(y0 - h0, y1 - h1, s) + h0 * drop
                    r = 1.4 + 4.5 * k0
                    g.ring(cx, cy, r, r - max(0.7, 1.0 * k0), wire_c, seg=14)
                continue
            for s in (0.0, 0.33, 0.66):
                cx, cy = lerp(x0, x1, s) - 2.5 * k0, lerp(y0 - h0, y1 - h1, s) - 2.5 * k0
                r = 1.4 + 4.5 * k0
                g.ring(cx, cy, r, r - max(0.7, 1.0 * k0), wire_c, seg=14)
                g.line(cx - r, cy, cx + r, cy, max(0.5, 0.6 * k0), wire_c)

    @staticmethod
    def _draw_tear(g, x0, y0, h0, x1, y1, h1, k, mesh_c, wire_c):
        """A blown-open fence panel: ragged mesh at the edges, wire peeled back and dangling."""
        # what is left of the mesh: a strip at the top and ragged flaps at each side
        g.polygon([(x0, y0 - h0 * 0.78), (x0, y0 - h0), (x1, y1 - h1), (x1, y1 - h1 * 0.8)], mesh_c)
        g.polygon([(x0, y0), (x0, y0 - h0 * 0.78), (lerp(x0, x1, 0.22), lerp(y0, y1, 0.22) - h0 * 0.5),
                   (lerp(x0, x1, 0.12), lerp(y0, y1, 0.12) - h0 * 0.15)], mesh_c)
        g.polygon([(x1, y1), (x1, y1 - h1 * 0.8), (lerp(x0, x1, 0.8), lerp(y0, y1, 0.8) - h1 * 0.45),
                   (lerp(x0, x1, 0.9), lerp(y0, y1, 0.9) - h1 * 0.1)], mesh_c)
        # torn wire ends curling outward (towards the camp side)
        for j, s in enumerate((0.2, 0.3, 0.7, 0.8)):
            for frac in (0.33, 0.66):
                xa, ya = lerp(x0, x1, s), lerp(y0, y1, s) - lerp(h0, h1, s) * frac
                curl = (6 + 4 * j) * k
                g.line(xa, ya, xa - curl, ya + curl * (0.4 if frac > 0.5 else -0.2), max(0.6, 1.1 * k), wire_c)
        # scorched ground under the hole
        g.ellipse(lerp(x0, x1, 0.5), lerp(y0, y1, 0.5), 16 * k + 4, 4 * k + 1.5, (0.08, 0.07, 0.06, 0.55), seg=16)
        for j in range(5):                                # mesh scraps on the ground
            fx = lerp(x0, x1, 0.25 + 0.12 * j) - (3 + 2 * j) * k
            g.line(fx, lerp(y0, y1, 0.5) + 1, fx + 4 * k, lerp(y0, y1, 0.5) - 1, max(0.6, k), wire_c)

    def _draw_searchlight(self, g, dark):
        """Sweeping light from the border post roof over the outside."""
        ang = math.sin(self.t * 0.5) * 0.45
        lx, ly = 384.5, BUILDING[1] - 6
        tx = 140 + math.sin(ang) * 120
        g.polygon([(lx, ly), (tx - 24, 96), (tx + 24, 96)], (1.0, 0.96, 0.75, 0.04 + 0.15 * dark))
        g.ellipse(tx, 96, 26, 4, (1.0, 0.96, 0.75, 0.05 + 0.18 * dark), seg=16)

    def _draw_flag(self, g, light):
        top = BUILDING[1] - 27
        wave = math.sin(self.t * 3.0) * 1.5
        g.polygon([(513.5, top), (528, top + 1 + wave), (528, top + 8 + wave), (513.5, top + 7)],
                  mul((0.18, 0.40, 0.24), light))
        g.polygon([(513.5, top + 3), (528, top + 4 + wave), (528, top + 5 + wave), (513.5, top + 4)],
                  (0.95, 0.93, 0.85))

    def _draw_booth(self, g, light, dark):
        wall = mul((0.64, 0.62, 0.57), light)
        g.polygon([(308, 86), (317, 79), (317, 107), (308, 114)], mul(wall, 0.72))       # side
        g.rect(258, 86, 50, 28, wall)                                                     # front
        g.polygon([(255, 86), (311, 86), (319, 79), (263, 79)], mul((0.40, 0.36, 0.32), light))  # roof
        glow = lerpc((0.75, 0.72, 0.55), (1.0, 0.85, 0.45), dark)
        g.rect(279, 92, 20, 11, glow)                                                     # window
        g.rect(288, 92, 1, 11, mul(wall, 0.6))
        g.rect(262, 100, 9, 14, mul((0.25, 0.22, 0.20), light))                           # door
        g.rect(258, 113, 50, 1, (0, 0, 0, 0.3))
        # striped barrier arm on the Velmora side
        g.rect(318, 98, 3, 10, mul((0.3, 0.3, 0.3), light))
        for i in range(5):
            c = (0.85, 0.15, 0.12) if i % 2 == 0 else (0.95, 0.93, 0.88)
            g.rect(321 + i * 5, 99, 5, 2.5, mul(c, light))
