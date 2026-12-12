"""Game states, desk / booth UI, inspect mode, stamping, scoring."""
import math
import random

import numpy as np
import pygame

import settings
from settings import T
from ai import attention as AT
from ai import director as DR
from ai import forgers as FB
from ai import ministry as MC
from engine import audio as AU
from engine.gfx import wrap
from game import art
from game import demo as DEMO
from game import family as F
from game import georgio as GIO
from game import story as STORY
from game import world as W
from game.borderview import BorderView

VW, VH = 1280, 800

# ------------------------------------------------------------- tunables
# All difficulty numbers live in settings.py (T.PAY, T.RENT, ...).
TOTAL_DAYS = 3                 # the main game; then the final day, shaped by how day 3 ended
EPILOGUE_DAY = 4
EPILOGUE_LEN = 1.0             # the final day is a full shift (06:00-18:00)


# ------------------------------------------------------------- layout
#  +--------------------------- border view (full width) ---------------------------+
#  | booth window (entrant, shutter, bubbles) |                                      |
#  |------------- counter + lever ------------|              desk                    |
#  | newspaper | speaker | rulebook           |                                      |
#  | date                          scale      |                                      |
VIEW_S = VW / 556                 # border view is drawn 556x118 and scaled to full width
TOP_H = round(118 * VIEW_S)       # 272: bottom of the border view
BOOTH_W = 480
COUNTER_Y = 560                   # bottom of the booth window
PANEL_Y = 604                     # bottom of the counter, top of the booth panel
DESK_Y = TOP_H
ENTRANT_CX = 200
CHART_RECT = (6, TOP_H, 84, COUNTER_Y - TOP_H)
NEWS_RECT = (14, PANEL_Y + 12, 128, 122)
SPEAKER_RECT = (170, PANEL_Y + 14, 140, 108)
BOOK_RECT = (338, PANEL_Y + 12, 128, 122)
DATE_RECT = (14, VH - 38, 140, 28)
SCALE_RECT = (BOOTH_W - 154, VH - 38, 140, 28)
DETAIN_RECT = (14, COUNTER_Y + 8, 132, 28)
ALARM_RECT = (156, COUNTER_Y + 8, 120, 28)     # day 3 only
PC_RECT = (10, TOP_H + 10, 164, 168)            # the Ministry Computer terminal in the booth
PC_MIN_H = 22                                    # ... its height when minimised
PHOTO_RECT = (166, VH - 50, 148, 44)
FAMILY_FACES = [  # spouse, son, mother - as seen in the photo in the booth
    dict(skin=1, hair='bob', hair_col=1, head_w=0.95, eye_gap=1.0, brow=False, nose=0.9, mouth=0.9,
         beard='none', glasses=False),
    dict(skin=1, hair='short', hair_col=2, head_w=0.92, eye_gap=1.0, brow=False, nose=0.8, mouth=0.8,
         beard='none', glasses=False),
    dict(skin=0, hair='bun', hair_col=5, head_w=0.95, eye_gap=1.0, brow=True, nose=1.1, mouth=0.8,
         beard='none', glasses=True),
]
LEVER_PIVOT = (BOOTH_W - 30, COUNTER_Y + 22)
LEVER_RECT = (BOOTH_W - 96, COUNTER_Y - 52, 94, 116)
INSPECT_RECT = (VW - 76, VH - 76, 64, 64)
BUBBLE_X1 = BOOTH_W - 10          # dialogue bubbles: right edge
BUBBLE_Y1 = TOP_H + 200           # ... and where the newest one sits
BUBBLE_CHARS = 22
BUBBLE_GAP = 4
BUBBLE_SCALE = 1.5               # bubble text size
BUBBLE_LH = 13                   # bubble line height
BUBBLE_PAD = 6                   # bubble padding (top / bottom); sides are BUBBLE_PAD + 2

INK = (0.12, 0.10, 0.10)
LABEL = (0.45, 0.40, 0.34)
LIGHT = (0.93, 0.92, 0.86)
AMBER = (0.98, 0.78, 0.36)
DIM = (0.62, 0.64, 0.60)

DOC_SIZES = {'passport': (310, 200), 'idcard': (290, 160), 'permit': (290, 240),
             'workpass': (290, 200), 'rulebook': (676, 440), 'newspaper': (400, 470),
             'bribe': (210, 110), 'note': (290, 170), 'gio': (300, 210)}
# rulebook: spiral-bound, two pages side by side, index tabs on the right edge
RB_LX, RB_RX, RB_PW = 8, 342, 310           # left page x, right page x, page width
RB_TOP, RB_BOTTOM = 10, 430
RB_SCALE = 0.78                              # the rulebook is drawn smaller than its layout
RB_PAPER = (0.90, 0.88, 0.78)
RB_COVER = (0.20, 0.30, 0.24)
RB_PAGES = ['CONTENTS', 'BASIC RULES', 'REGIONAL MAP', 'OFFICIAL SEALS', 'BOOTH PROCEDURE']
RB_TABS = [(1, 'RULES'), (2, 'MAP'), (3, 'SEALS'), (4, 'HELP')]
MAP_SHAPES = {   # rough country outlines on the map page (left page coordinates)
    'DRASSK': [(60, 80), (250, 70), (270, 140), (170, 150), (70, 140)],
    'CORVAIN': [(20, 150), (70, 140), (110, 220), (80, 300), (24, 290)],
    'VELMORA': [(70, 140), (170, 150), (220, 210), (190, 280), (110, 290), (80, 300), (110, 220)],
    'TESHAR': [(170, 150), (270, 140), (290, 260), (240, 290), (190, 280), (220, 210)],
    'HOLLIN': [(80, 300), (110, 290), (190, 280), (240, 290), (260, 350), (60, 352)],
}
NEWS_TOP = 84                     # newspaper: scrolling area inside the page
NEWS_BOTTOM = 470 - 40
TOPIC_NAMES = {'name': 'NAME', 'passno': 'PASSPORT NO.', 'dob': 'DATE OF BIRTH', 'photo': 'PHOTO',
               'height': 'HEIGHT', 'weight': 'WEIGHT', 'expiry': 'EXPIRED DOCUMENT',
               'city': 'ISSUING CITY', 'seal': 'FORGED SEAL', 'req': 'MISSING DOCUMENT',
               'ban': 'BANNED NATION', 'age': 'UNDERAGE', 'district': 'FAKE DISTRICT',
               'martial': 'MARTIAL LAW'}
GREETINGS = ['GOOD MORNING.', 'HERE ARE MY PAPERS.', 'HELLO, INSPECTOR.', 'LONG LINE TODAY.',
             'I HOPE THIS IS QUICK.', '...', 'EVERYTHING IS IN ORDER.', 'PAPERS, AS REQUESTED.']
THANKS = ['THANK YOU.', 'FINALLY.', 'GLORY TO VELMORA.', 'HAVE A GOOD DAY.']
DENIED = ['THIS IS AN OUTRAGE.', 'YOU WILL REGRET THIS.', 'I WILL TRY AGAIN TOMORROW.', 'UNBELIEVABLE.']


# Day 1: the chief inspector walks up to the window and explains the booth.
# Each line can point at a part of the screen (see Game.tutor_target).
TUTOR_FACE = dict(skin=1, hair='short', hair_col=5, head_w=1.02, eye_gap=0.95, brow=True,
                  nose=1.2, mouth=0.85, beard='mustache', glasses=False)
# the epilogue's newspaper, by ending
EPILOGUE_NEWS = {
    'gate': [('THE GATE IS OPEN', ['CROWDS DANCED AT THE FENCE AS THE OPEN GATE TOOK THE CHECKPOINT. '
                                   'THE PEOPLE\'S COMMITTEE PROMISES "NO MORE WALLS".']),
             ('MINISTRY MEN IN HIDING', ['FORMER OFFICIALS ARE SAID TO BE TRYING TO SLIP OUT IN THE CROWDS.'])],
    'hero': [('MARTIAL LAW DECLARED', ['AFTER THE FOILED ATTACK THE MINISTRY HAS SUSPENDED ALL VISITS. '
                                      'THE CAMP OUTSIDE THE FENCE IS TO BE CLEARED.']),
             ('INSPECTOR TO BE DECORATED', ['THE MINISTRY WILL HONOUR THE OFFICER WHO KEPT THE BORDER SAFE.'])],
    'grey': [('NOTHING TO REPORT', ['THE CHECKPOINT OPENS AS USUAL. THE LINE IS AS LONG AS EVER.']),
             ('HOLLIN BORDER CLOSED', ['AFTER A DISPUTE OVER GRAIN, NO CITIZEN OF HOLLIN MAY ENTER.'])],
}
EPILOGUE_NEWS['double'] = EPILOGUE_NEWS['grey']

# endings: (title, colour, text)
ENDINGS = {
    'gate': ('THE GATE IS OPEN', (0.55, 0.85, 0.55),
             'THE BORDER POST BURNED. IN THE CONFUSION HUNDREDS CROSSED THE WIRE, AND NO ONE ASKED '
             'WHY YOUR RIFLE STAYED SILENT. BY SPRING A NEW FLAG FLIES OVER VELMORA - AND THE GATE '
             'REMEMBERS ITS FRIENDS.'),
    'hero': ('HERO OF THE MINISTRY', AMBER,
             'THE MINISTRY PINS A MEDAL TO YOUR COAT AND GIVES YOU A WARMER FLAT. THE OPEN GATE IS '
             'BROKEN. OUTSIDE, THE LINE GROWS LONGER EVERY DAY.'),
    'double': ('PLAYING BOTH SIDES', (0.80, 0.70, 0.95),
               'THE MINISTRY PINNED A MEDAL ON YOU. THE OPEN GATE LEFT PARCELS AT YOUR DOOR. '
               'ONE DAY ONE OF THEM WILL FIND OUT ABOUT THE OTHER.'),
    'grey': ('JUST ANOTHER INSPECTOR', LIGHT,
             'YOU KEPT YOUR HEAD DOWN. NEITHER THE MINISTRY NOR THE OPEN GATE TRUSTS YOU. '
             'TOMORROW THE SHUTTER GOES UP AGAIN, AND THE LINE IS STILL THERE.'),
}

# the report card's names for each kind of forgery
FAULT_LABELS = {
    'passport_expired': 'EXPIRED PASSPORT', 'bad_city': 'FAKE ISSUING CITY', 'wrong_photo': 'WRONG PHOTO',
    'underage': 'UNDER 18', 'missing_doc': 'MISSING DOCUMENT', 'permit_expired': 'EXPIRED PERMIT',
    'permit_name': 'PERMIT NAME', 'permit_passno': 'PERMIT PASSPORT NO.', 'permit_seal': 'FORGED PERMIT SEAL',
    'id_name': 'ID CARD NAME', 'id_dob': 'ID CARD BIRTH DATE', 'id_district': 'FAKE DISTRICT',
    'id_height': 'ID CARD HEIGHT', 'permit_weight': 'PERMIT WEIGHT', 'workpass_missing': 'NO WORK PASS',
    'workpass_expired': 'EXPIRED WORK PASS', 'workpass_name': 'WORK PASS NAME',
    'workpass_seal': 'FORGED LABOUR SEAL', 'banned': 'BANNED NATION', 'clean': 'VALID PAPERS',
}

COLOUR_MODES = ['OFF', 'DEUTERANOPIA (RED-GREEN)', 'PROTANOPIA (RED-GREEN)', 'TRITANOPIA (BLUE-YELLOW)']
PRESENTER = [('gio', 'GEORGIO'), ('contact', 'OPEN GATE CONTACT'), ('bribe', 'A BRIBE'),
             ('return', 'A RETURNING ENTRANT'), ('attack', 'SKIP TO 13:55 (DAY 3 ATTACK)'),
             ('endshift', 'END THE SHIFT NOW'), ('unlock', 'SKIP BRIEFING, OPEN SHUTTER'),
             ('rep', 'FLIP REPUTATION METERS'),
             ('adversary', 'A FORGERY BUILT TO FOOL THE COMPUTER'),
             ('blindspot', 'A FORGERY IN YOUR BLIND SPOT')]

REP_METERS = [('ministry', 'MINISTRY'), ('rebels', 'OPEN GATE'), ('people', 'PEOPLE')]
METER_COLS = {'ministry': (0.98, 0.78, 0.36), 'rebels': (0.55, 0.88, 0.55), 'people': (0.55, 0.75, 1.0)}
TL_LETTERS = {'georgio': 'G', 'bribe': 'B', 'gate': 'R', 'attack': 'X', 'audit': 'A', 'home': 'H',
              'machine': 'M', 'eyes': 'E', 'regular': 'S', 'final': 'F'}
END_TAB = (VW - 254, 14, 236, 36)
END_PAGES = ['SUMMARY', 'TIMELINE', 'THE COMPUTER', 'BLIND SPOTS']
EPILOGUE = {'high': 'YEARS LATER, TRAVELLERS STILL TELL OF THE KIND INSPECTOR AT VELMORA.',
            'low': 'IN THE BORDER CAMP, THEY STILL SPIT WHEN THEY SAY THE NAME OF YOUR BOOTH.'}

# shouted from the line when the People meter is low
JEERS = ['HEARTLESS! MY CHILDREN ARE OUT HERE!', 'HOW DO YOU SLEEP AT NIGHT?', 'LET US THROUGH!',
         'WE KNOW YOUR FACE, INSPECTOR!', 'SHAME ON THAT BOOTH!']

# notes slipped across the counter by Open Gate contacts
NOTES = {
    'contact': 'MY PAPERS ARE FALSE. LET ME THROUGH AND THE GATE WILL FEED YOUR FAMILY.',
    'runner': 'AT 14:00 A FRIEND CROSSES THE WIRE. LEAVE YOUR RIFLE WHERE IT IS. CLOSE YOUR SHUTTER.',
}

TUTOR_LINES = [
    ("MORNING, INSPECTOR. I AM CHIEF HALVOR. LET ME SHOW YOU THE BOOTH.", None),
    ("THE LEVER OPENS THE SHUTTER. TROUBLE OUTSIDE? SHUT IT.", 'lever'),
    ("THE SPEAKER CALLS THE NEXT PERSON. PRESS AGAIN TO QUESTION THEM.", 'speaker'),
    ("THE COMPUTER [M] CHECKS PAPERS. IT IS USUALLY RIGHT. USUALLY.", 'computer'),
    ("READ THE HERALD EVERY MORNING.", 'news'),
    ("THE RULEBOOK HAS THE RULES, THE CITIES AND THE SEALS.", 'book'),
    ("TODAY: PASSPORTS ONLY. CHECK EXPIRY, CITY, PHOTO AND AGE.", None),
    ("NOBODY UNDER 18. TODAY'S DATE IS HERE.", 'date'),
    ("THE ? BUTTON COMPARES ANY TWO THINGS.", 'inspect'),
    ("PULL THIS TAB FOR STAMPS. PASSPORT UNDER ONE, THEN CLICK.", 'stamps'),
    ("THEN HAND EVERY PAPER BACK.", 'window'),
    ("{PAY} CREDITS PER CORRECT CALL. MISTAKES COST YOU.", 'status'),
    ("RENT IS {RENT} A NIGHT, PLUS FOOD AND HEAT. GLORY TO VELMORA.", None),
]


def Ycm(cm):
    """Screen y of a height on the booth's back-wall chart (3 px per cm)."""
    return COUNTER_Y - 110 - (cm - 150) * 3


def inside(r, x, y):
    return r[0] <= x <= r[0] + r[2] and r[1] <= y <= r[1] + r[3]


def lerp(a, b, t):
    return a + (b - a) * t


def mul3(c, k):
    return tuple(v * k for v in c[:3])


def clamp(v, a, b):
    return max(a, min(b, v))


def ease(t):
    t = clamp(t, 0, 1)
    return t * t * (3 - 2 * t)


class Field:
    def __init__(self, kind, value, rect, label, doc=None):
        self.kind, self.value, self.rect, self.label, self.doc = kind, value, rect, label, doc

    def same(self, o):
        return self.kind == o.kind and self.doc is o.doc and self.rect == o.rect


class DeskDoc:
    def __init__(self, kind, data, x, y, owner):
        self.kind, self.data, self.x, self.y, self.owner = kind, data, x, y, owner
        self.lw, self.lh = DOC_SIZES[kind]                   # size in its own drawing units
        self.scale = RB_SCALE if kind == 'rulebook' else 1.0
        self.w, self.h = self.lw * self.scale, self.lh * self.scale     # size on the desk
        self.stamps = []
        self.page = 0
        self.sub = 0                         # rulebook map: 0 = regions, 1 = Velmora's districts
        self.scroll = 0                      # newspaper: first visible line
        self.seed = random.random() * 1000   # varies the paper grain per document

    def contains(self, x, y):
        return inside((self.x, self.y, self.w, self.h), x, y)


# ======================================================================
class Game:
    def __init__(self, g):
        self.g = g
        self.rng = random.Random()
        self.state = 'title'
        self.mouse = (0, 0)
        self.t = 0.0
        self.drag = None
        self.flash = 0.0           # red screen pulse when a citation prints (post shader)
        self.fx = True             # post-processing effects on/off [V]
        self.pick = 1              # starting day chosen on the title screen
        self.presenter = False     # F2: presenter menu (jump to the interesting moments)
        self.force = None          # presenter: who the next call brings
        self.audio = AU.Audio()    # synthesised sound effects and music (F3 cycles the sound)
        self.pc_min = True         # Ministry Computer starts minimised to a small bar (click it to open)
        self.adaptive = True       # F4: adaptive difficulty (ai/director.py) on / off
        self.face = self.fresh_face()   # the entrant's living face: blinks, glances, talking
        self.vol_drag = False      # dragging the volume slider
        self.nerve = 0.15          # the current entrant's temperament (faces, voices)
        self.entrant = None
        self.ticker = []           # normal play: system messages as a fading line, not bubbles
        self.revealed = set()      # normal play: which kinds of forger plan you have been told about
        self.scope = None          # day 3 rifle state (reset each day in start_day)
        self.rifle_t = 0.0
        self.demo = None           # demo mode (game/demo.py): the guided tour, or None
        self.demo_clock = False    # demo mode freezes the clock, except when this is set
        self.auto = None           # demo mode's autoplayer: dict(mode, left, total, t)
        self.reset_run()

    def sfx(self, name, vol=1.0):
        self.audio.play(name, vol)

    def voice(self, who, text):
        """Each speaker 'talks' in synthetic babble through the intercom."""
        if who == 'ENTRANT' and self.entrant is not None:
            female = self.entrant.truth.get('sex') == 'F' and not self.gio
            nervous = self.nerve > 0.6                       # a jittery few stammer
            self.sfx('voice_' + ('n' if nervous else '') + ('f' if female else 'm'), 0.8)
        elif who == 'GUARD':
            self.sfx('voice_guard', 0.9)
        elif who == 'CHIEF':
            self.sfx('voice_chief', 0.8)
        elif who == 'CROWD':
            self.sfx('crowd', 0.7)

    def music_for_state(self):
        if self.state in ('title', 'intro'):
            return 'anthem'
        if self.state == 'end':
            return 'anthem' if getattr(self, 'ending', None) in ('hero', 'double') else 'waltz'
        if self.state in ('report', 'ledger', 'night', 'over'):
            return 'waltz'
        return None

    def vol_rect(self):
        """The volume slider's track: on the title screen and the pause screen."""
        if self.state == 'title':
            return (VW - 290, 20, 220, 16)
        if self.state == 'play' and self.paused:
            return (VW / 2 - 150, 490, 300, 18)
        return None

    def set_volume_at(self, x):
        tx, _, tw, _ = self.vol_rect()
        self.audio.volume = clamp((x - tx) / tw, 0.0, 1.0)

    def draw_volume(self):
        r = self.vol_rect()
        if r is None:
            return
        g = self.g
        x, y, w, h = r
        v = self.audio.volume
        g.text('VOLUME', x - 12, y + h / 2 - 7, 2, DIM, 'right')
        g.rrect(x, y, w, h, h / 2, (0.12, 0.12, 0.13))
        if v > 0.01:
            g.rrect(x, y, max(h, w * v), h, h / 2, AMBER)
        g.glow(x + w * v + 2, y + h / 2 + 3, h, h * 0.8, (0, 0, 0, 0.4))
        g.ball(x + w * v, y + h / 2, h * 0.8, h * 0.8, (0.85, 0.86, 0.88))
        g.text(f'{int(round(v * 100))}%', x + w + 14, y + h / 2 - 7, 2, LIGHT)

    # ------------------------------------------------- the living face
    @staticmethod
    def fresh_face():
        return dict(blink_in=2.0, blink=0.0, look=(0.0, 0.0), look_to=(0.0, 0.0), glance_in=3.0,
                    glance_t=0.0, talk_t=0.0, brow=0.0, phase=0.0)

    def stress_now(self):
        """The entrant's nerves: just temperament, honest and forger alike (no tells to read)."""
        return self.nerve if self.entrant is not None else 0.15

    def update_face(self, dt):
        """Blinks, glances and fidgets. Nervous people do everything faster and more often,
        whether or not their papers are good."""
        f, r, s = self.face, self.rng, self.stress_now()
        f['phase'] += dt * (1.0 + 3.0 * s)
        f['blink_in'] -= dt
        if f['blink_in'] <= 0:                                 # one blink takes 0.16 s
            f['blink'] = 0.16
            f['blink_in'] = r.uniform(0.6, 1.6) if s > 0.6 else r.uniform(1.8, 4.5) * (1 - 0.5 * s)
        f['blink'] = max(0.0, f['blink'] - dt)
        f['glance_in'] -= dt
        if f['glance_in'] <= 0:
            away = r.random() < 0.25 + 0.5 * s
            f['look_to'] = ((r.choice([-1, 1]) * r.uniform(0.6, 1.0), r.uniform(0.0, 0.7)) if away
                            else (r.uniform(-0.15, 0.15), r.uniform(-0.1, 0.1)))
            f['glance_t'] = r.uniform(0.4, 1.0)
            f['glance_in'] = r.uniform(1.0, 3.5) * (1 - 0.5 * s)
        f['glance_t'] -= dt
        if f['glance_t'] <= 0:
            f['look_to'] = (0.0, 0.0)                          # back to the inspector
        k = min(1.0, dt * 14)
        f['look'] = tuple(a + (b - a) * k for a, b in zip(f['look'], f['look_to']))
        f['talk_t'] = max(0.0, f['talk_t'] - dt)
        f['brow'] += (-0.5 * s - f['brow']) * min(1.0, dt * 4)

    def face_pose(self):
        f, s = self.face, self.stress_now()
        b = f['blink']
        blink = 1.0 - abs(b - 0.08) / 0.08 if b > 0 else 0.0
        talk = 0.0
        if f['talk_t'] > 0:
            talk = 0.25 + 0.75 * abs(math.sin(self.t * 13.0)) * abs(math.sin(self.t * 4.7))
        sway = (1.5 + 6.0 * s) * math.sin(f['phase'] * 1.7) + (2.0 * s) * math.sin(f['phase'] * 5.3)
        return dict(blink=blink, look=f['look'], talk=talk, brow=f['brow'], tilt=sway * 0.35), sway

    def update_audio(self):
        amb = 0.0
        if self.state == 'play':
            amb = (0.22 + 0.35 * self.view.anger) * (1 - 0.65 * self.shut_t) * (0.4 if self.paused else 1.0)
        self.audio.update(self.music_for_state(), amb)

    def reset_run(self):
        self.day = self.pick
        self.balance = T.START_BALANCE
        self.history = []
        self.family = F.make_family()
        self.report = []           # what happened at home last night
        self.lose_reason = ''
        self.loyal = dict(ministry=0, rebels=0, people=0)   # reputation meters (-5..+5)
        self.rep_pops = []         # floating +/- marks over the meters
        self.returning = []        # people you turned away, who may come back
        self.rep_news = []         # headlines your reputation earned, for tomorrow's paper
        self.bribe_news = None     # a bribery headline for tomorrow (a sting, or rumours)
        self.brain = FB.ForgerBrain(self.rng.randrange(1 << 30))   # forgers learn your habits
        self.director = DR.Director(enabled=self.adaptive)        # Elo rating: adaptive difficulty
        W.DIRECTOR = self.director
        self.computer = MC.MinistryComputer(self.rng.randrange(1 << 30))   # reads papers, advises you
        self.attn = AT.Attention(self.rng.randrange(1 << 30))              # learns where you never look
        self.planned = []          # every forger the forgers planned: dict(why, fooled, ...)
        self.visit_done = False    # day 2: the chief inspector's second visit has happened
        self.dec_times = []        # how long you took over each ordinary entrant (seconds)
        self.wait_t = 0.0
        self.timeline = []         # every decision and event, with the meters after it
        self.georgio = 'waiting'   # 'waiting' / 'in' / 'detained'
        self.gio_met = False
        self.gio_story = None      # his headline for tomorrow
        self.final_choice = None   # day 4: (decision, outcome key) of the last hard choice
        self.mirko_seen = {}       # day -> True if you caught Mirko the smuggler, False if not
        self.detained_people = []  # people you detained: their relatives come asking
        self.relative = None
        self.regular = None
        self.end_page = 0          # end screen: 0 summary, 1 timeline
        self.log = []              # notable choices, for the ending
        self.ending = None
        W.REGIME = None

    # ---------------------------------------------------------- reputation
    def rep(self, meter, delta):
        """Move a reputation meter (clamped to -5..+5) and float a mark over it."""
        old = self.loyal[meter]
        self.loyal[meter] = max(-5.0, min(5.0, old + delta))
        if self.loyal[meter] != old:
            self.rep_pops.append(dict(meter=meter, d=delta, t=1.6))

    def rep_move(self, what):
        meter, delta = settings.REP_MOVES[what]
        self.rep(meter, delta)

    def rep_level(self, meter):
        """'high', 'low' or '' for a meter."""
        v = self.loyal[meter]
        return 'high' if v >= T.REP_HIGH else 'low' if v <= T.REP_LOW else ''

    def day_boxes(self):
        return [(d, (621 + (d - 1) * 70, 648, 60, 40)) for d in range(1, TOTAL_DAYS + 1)]

    def diff_boxes(self):
        return [(n, (621 + i * 130, 700, 120, 40)) for i, n in enumerate(settings.ORDER)]

    def cycle_difficulty(self):
        i = settings.ORDER.index(T.NAME)
        settings.apply(settings.ORDER[(i + 1) % len(settings.ORDER)])

    def begin_run(self):
        self.reset_run()
        self.state = 'intro'

    # ------------------------------------------------------------ day flow
    def start_day(self):
        self.state = 'play'
        self.director.day_start = self.director.r
        self.clock = 0.0
        self.shift_over = False
        self.end_timer = 0.0
        self.paused = False
        self.st = dict(processed=0, correct=0, citations=0, penalty=0, bonus=0, detained=0,
                       bribes=0, reward=0, injury=0, audit=0, commend=0, sting=0)
        self.decisions = []                  # True/False per decision today (the auditor checks these)
        self.checked = False
        self.gio = False
        self.scan = None                     # the Ministry Computer's reading of the person at the window
        self.today_log = []                  # one dict per decision: the report card
        self.ret = None                      # current entrant is someone you turned away before
        self.crowd_t = 6.0                   # seconds until the angry crowd shouts again
        # People low: once a day, a stone is thrown at the booth
        self.day_len = T.DAY_SECONDS * (EPILOGUE_LEN if self.day == EPILOGUE_DAY else 1.0)
        self.stone_at = (self.rng.uniform(0.25, 0.7) * self.day_len
                         if self.rep_level('people') == 'low' else None)
        self.gift_today = False              # the Open Gate leaves a parcel tonight
        self.served = 0                      # entrants called today (specials are scheduled by it)
        self.attack = None                   # day 3: None, 'pending', 'running', 'stopped', 'boom', 'foiled'
        if self.day == 3:
            self.attack = 'pending'
        self.special = None                  # current entrant is an Open Gate contact ('contact'/'runner')
        self.regular = None                  # ... or a recurring character ('mirko'/'relative')
        self.alarmed = False                 # day 3: you took up the rifle (sides with the Ministry)
        self.lockdown_t = 0.0                # seconds since the attack ended (then the shift closes)
        self.hard_today = 0                  # forgeries re-forged against the computer today (capped)
        self.locked = False                  # day 3: the lockdown has happened
        self.scope = None                    # day 3: looking down the rifle scope: dict(cool, kick)
        self.rifle_t = 0.0                   # 0..1: the rifle sliding in from the right
        self.shot_him = False                # your own round stopped the bomber
        self.shake = 0.0
        self.entrant = None
        self.phase = None
        self.ex = -200.0
        self.anim = 0.0
        self.leave_to = 0
        self.guarded = False
        self.passport = None
        self.view = BorderView(self.rng)
        self.view.anger = max(0.0, min(1.0, -self.loyal['people'] / 4))   # the crowd remembers
        self.view.fill(self.queue_size())
        self.rulebook = DeskDoc('rulebook', None, BOOTH_W + 24, TOP_H + 16, 'booth')
        self.newspaper = DeskDoc('newspaper', None, BOOTH_W + 40, TOP_H + 24, 'booth')
        self.news = self.build_news()
        self.docs = [self.newspaper]         # the day's paper is waiting on the desk
        self.shut = True                     # shutter closed until the lever is pulled
        self.shut_t = 1.0                    # 1 = fully down
        self.lever_hint = 0.0
        self.q_i = 0                         # next speaker question for this entrant
        self.bub_scroll = 0.0                # dialogue bubbles slide up as new ones arrive
        self.tutor = None                    # day 1: the chief inspector at the window
        self.tut_done = self.day != 1
        if self.day == 1:
            self.lever_hint = 4.0
        self.inspect = False
        self.sel = None
        self.result = None
        self.can_detain = False
        self.stamp_open = False
        self.stamp_slide = 0.0
        self.press = {'approve': 0.0, 'deny': 0.0}
        self.dialogue = []
        self.ticker = []
        self.toasts = []
        self.slips = []
        self.drag = None
        self.say('SYS', f'DAY {self.day}. PULL THE LEVER [L] TO OPEN THE SHUTTER.')
        self.changes = self.todays_changes()      # the morning card: what is new today
        self.changes_t = 1.0 if self.changes else 0.0
        self.changes_open = bool(self.changes)

    NEW_THINGS = {
        2: ['NEW PAPER: ID CARD FOR CITIZENS', 'NEW PAPER: ENTRY PERMIT FOR FOREIGNERS',
            'DETAIN [D] IS NOW AVAILABLE', 'RULEBOOK MAP: DISTRICTS PAGE (ARROW)'],
        3: ['NEW PAPER: WORK PASS FOR WORKERS', 'CHECK PERMIT WEIGHT AGAINST THE SCALE',
            'A RIFLE UNDER THE COUNTER [A]'],
    }

    def todays_changes(self):
        """(tag, text) lines for the morning card: today's new rules and new things at the desk."""
        if self.day == 1:
            return []                             # the chief's briefing covers day 1
        out = []
        if self.day >= EPILOGUE_DAY and W.REGIME:
            out.append(('ORDER', W.REGIMES[W.REGIME]['title']))
            out += [('RULE', r[1]) for r in W.REGIMES[W.REGIME]['rules']]
            out += [('TODAY', ln) for ln in STORY.FINAL[W.REGIME]['card']]
            return out
        out += [('RULE', r[1]) for r in self.active_rules() if r[0] == self.day]
        out += [('DESK', s) for s in self.NEW_THINGS.get(self.day, [])]
        out += self.camp_note()
        return out

    def camp_note(self):
        """What the forgers have written about you, intercepted overnight (morning card)."""
        spots = self.attn.blind_spots(1) if self.attn.any_blind_spot() else []
        if spots:
            line = f'"HIS WEAK SPOT: {spots[0][0]}."'
        elif self.computer.reliance >= 0.5:
            line = '"HE OBEYS THE MACHINE. FOOL THE MACHINE."'
        else:
            line = '"HE IS CAREFUL. WATCH HIM. LEARN."'
        return [('CAMP', 'A NOTE FROM THE FORGERS, INTERCEPTED:'), ('', line)]

    def changes_rect(self):
        h = 92 + 26 * len(self.changes)
        return (BOOTH_W + 150, TOP_H + 60, 610, h)

    def draw_changes(self):
        """The morning card on the desk: what changed today. Any click or key puts it away."""
        if self.changes_t <= 0.01:
            return
        g = self.g
        a = ease(self.changes_t)
        x, y, w, h = self.changes_rect()
        y -= (1 - a) * 40
        g.soft_shadow(x + 6, y + 8, w, h, 22, 0.45 * a)
        g.paper(x, y, w, h, (0.97, 0.93, 0.78, a), seed=7)
        g.rect(x, y, w, 34, (0.45, 0.10, 0.10, a))
        g.text("WHAT'S NEW TODAY", x + 14, y + 9, 2, (0.98, 0.94, 0.86, a))
        g.text(f'DAY {self.day}', x + w - 14, y + 11, 1.5, (0.98, 0.94, 0.86, a), 'right')
        cols = {'RULE': (0.55, 0.12, 0.10), 'DESK': (0.15, 0.35, 0.55), 'ORDER': (0.30, 0.20, 0.45),
                'TODAY': (0.50, 0.35, 0.05), 'CAMP': (0.10, 0.10, 0.10)}
        for i, (tag, text) in enumerate(self.changes):
            yy = y + 48 + i * 26
            if tag:
                g.rrect(x + 14, yy - 2, 62, 20, 4, cols[tag] + (a,))
                g.text(tag, x + 45, yy + 2, 1.5, (0.98, 0.96, 0.90, a), 'center')
            g.text(text, x + 86, yy, 2, INK[:3] + (a,))
        g.text('THE RULEBOOK [R] HAS THE DETAILS. CLICK TO PUT THIS AWAY.', x + w / 2, y + h - 22, 1,
               LABEL[:3] + (a,), 'center')

    def queue_size(self):
        """People waiting outside: the line thins out as the shift goes on."""
        if self.shift_over:
            return 0
        return max(1, int(16 * (1 - self.clock / self.day_len)))

    def minutes_frac(self):
        """0 at 06:00, 1 at 18:00 (for the sky)."""
        return (self.minutes() - 360) / 720

    def minutes(self):
        span = 720 * EPILOGUE_LEN if self.day == EPILOGUE_DAY else 720
        return 6 * 60 + int(self.clock / self.day_len * span)

    def say(self, who, text):
        if who == 'SYS' and not self.demo:          # normal play: one quiet ticker, not a bubble
            if text.startswith(('COMPUTER: APPROVE', 'COMPUTER: DENY')):
                return                              # the terminal already shows its verdict
            self.ticker = [m for m in self.ticker if m['text'] != text][-1:] + [dict(text=text, t=7.0)]
            self.voice(who, text)
            return
        self.dialogue.append((who, text))
        self.dialogue = self.dialogue[-12:]
        if who == 'ENTRANT':                       # their mouth moves while they speak
            self.face['talk_t'] = min(2.8, 0.4 + len(text) * 0.035)
        self.voice(who, text)
        self.bub_scroll += self.bubble_h(text) + BUBBLE_GAP

    @staticmethod
    def bubble_lines(text):
        return wrap(text, BUBBLE_CHARS)

    def bubble_h(self, text):
        return len(self.bubble_lines(text)) * self.bubble_size()[1] + 2 * BUBBLE_PAD - 2

    def bubble_size(self):
        """(text scale, line height) for speech bubbles; large text [Z] makes them bigger."""
        return (2, 17) if type(self.g).small_boost > 1 else (BUBBLE_SCALE, BUBBLE_LH)

    # ------------------------------------------------------ booth controls
    def pull_lever(self):
        self.shut = not self.shut
        self.lever_hint = 0.0
        self.sfx('shutter_down' if self.shut else 'shutter_up', 0.8)

    def speaker(self):
        """No one at the window: call the next entrant. Someone there: ask them a question.
        Answers are only small talk - honest people and forgers sound the same. The papers
        (and the Ministry Computer) are what tell them apart."""
        if self.state != 'play' or self.paused:
            return
        if self.tutor:
            if self.tutor['mode'] == 'talk':
                self.tutor_next()
            return
        if self.entrant is None:
            self.call_next()
            return
        if self.phase != 'wait':
            return
        e = self.entrant
        t = e.truth
        if self.gio:
            qa = list(GIO.DAYS[self.day]['qa'])
            purpose = qa[0][1]
        else:
            permit = e.docs.get('permit') or {}
            if t['citizen']:
                purpose, stay = 'I AM COMING HOME.', 'I LIVE HERE.'
            else:
                purpose = {'VISIT': 'VISITING FAMILY.', 'TRANSIT': 'JUST PASSING THROUGH.',
                           'WORK': 'I HAVE A JOB WAITING.'}[t['purpose']]
                stay = permit.get('duration', 'A FEW DAYS') + '.'
            qa = [('PURPOSE OF YOUR VISIT?', purpose),
                  ('HOW LONG WILL YOU STAY?', stay),
                  ('WHERE ARE YOU COMING FROM?', t['nation'] + '.'),
                  ('ANYTHING TO DECLARE?', 'NO. NOTHING.')]
        qa += [('ARE YOU SURE ABOUT THAT?', 'YES. I AM SURE.'),
               ('LOOK AT ME. IS ALL OF THIS TRUE?', 'YES. ALL OF IT.'),
               ('WHY ARE YOU REALLY HERE?', purpose)]
        if self.q_i >= len(qa):
            if self.dialogue[-1:] != [('ENTRANT', 'I HAVE ANSWERED EVERYTHING. PLEASE.')]:
                self.say('YOU', 'ANYTHING ELSE?')
                self.say('ENTRANT', 'I HAVE ANSWERED EVERYTHING. PLEASE.')
            else:
                self.toast('NO MORE QUESTIONS - DECIDE')
            return
        q, a = qa[self.q_i]
        self.q_i += 1
        self.say('YOU', q)
        self.say('ENTRANT', a)

    # ------------------------------------------------------- the Ministry Computer
    def query_computer(self):
        """[M] / click the terminal: the computer reads the papers (takes SCAN_TIME seconds)."""
        if self.state != 'play' or self.paused or not self.tut_done:
            return
        if self.phase != 'wait' or self.entrant is None:
            self.toast('NO PAPERS TO SCAN')
            return
        if self.scan is not None:
            if self.scan['t'] >= MC.SCAN_TIME:
                self.toast('ALREADY SCANNED')
            return
        x = MC.readings(self.entrant, self.day)
        p = None if x is None else float(self.computer.predict(x)[0])
        self.scan = dict(t=0.0, x=x, p=p, why=self.computer.explain(x) if x is not None else [])
        self.sfx('computer', 0.7)

    def scan_done(self):
        """The verdict appears on the terminal."""
        s = self.scan
        if s['p'] is None:
            self.say('SYS', 'COMPUTER: DOCUMENT NOT RECOGNISED. ERROR 41.')
            return
        verdict = 'DENY' if s['p'] >= 0.5 else 'APPROVE'
        conf = s['p'] if s['p'] >= 0.5 else 1 - s['p']
        self.say('SYS', f'COMPUTER: {verdict} ({int(round(conf * 100))}%)'
                 + (f" - CHECK {s['why'][0][0]}" if s['why'] and verdict == 'DENY' else ''))
        self.sfx('mismatch' if verdict == 'DENY' else 'match', 0.5)
        if self.day >= 2 and not self.can_detain and s['p'] >= MC.DETAIN_AT:
            self.can_detain = True                       # the machine is sure - but it can be wrong
            self.say('SYS', 'THE COMPUTER FLAGS A FORGERY. DETAIN [D] IS AVAILABLE.')

    # ------------------------------------------------------- day 1 tutor
    def tutor_say(self, i):
        """The chief's line i, with this difficulty's pay and rent filled in."""
        self.say('CHIEF', self.tutor_lines()[i][0].format(**vars(T)))
        if self.tutor.get('visit') and i == 0:
            self.shake = max(self.shake, 0.3)
            self.sfx('stamp_deny', 0.9)

    def tutor_lines(self):
        return (self.tutor or {}).get('lines') or TUTOR_LINES

    def tutor_next(self):
        t = self.tutor
        t['i'] += 1
        if t['i'] < len(self.tutor_lines()):
            self.tutor_say(t['i'])
        else:
            self.tutor_leave()

    def tutor_leave(self):
        if self.tutor and self.tutor['mode'] != 'leave':
            visit = self.tutor.get('visit')
            self.tutor.update(mode='leave', a=0.0)
            self.tut_done = True
            self.say('SYS', 'THE CHIEF LEAVES. THE LINE IS WAITING. [N]' if visit else
                     'PRESS THE SPEAKER [N] TO CALL THE FIRST ENTRANT.')

    def tutor_target(self):
        """Screen rect the chief inspector is talking about, or None."""
        t = self.tutor
        if not t or t['mode'] != 'talk':
            return None
        key = self.tutor_lines()[t['i']][1]
        return {'lever': LEVER_RECT, 'speaker': SPEAKER_RECT, 'news': NEWS_RECT, 'book': BOOK_RECT,
                'computer': self.pc_toggle_rect(),
                'date': DATE_RECT, 'inspect': INSPECT_RECT, 'stamps': self.stamp_tab_rect(),
                'window': (4, TOP_H + 4, BOOTH_W - 10, COUNTER_Y - TOP_H - 8),
                'status': (0, 0, 760, 28)}.get(key)

    # ------------------------------------------------------- day 2: the chief comes back
    def chief_visit_lines(self):
        """The chief reads you your file: what the forgers' networks have learned about you."""
        lines = [("INSPECTOR. A WORD. I HAVE READ YOUR FILE.", None)]
        aimed = [p for p in self.planned if p['why'] != 'chance']
        passed = sum(1 for p in aimed if p['approved'])
        spots = self.attn.blind_spots(1) if self.attn.any_blind_spot() else []
        if spots:
            label, m, t = spots[0]
            lines += [(f"FORGERIES GET PAST YOU. {m} OF {t} WITH A FAKE {label}.", 'window'),
                      ("THE FORGERS KNOW. WE FOUND THEIR NOTE.", None),
                      (f"NOW THEY FAKE THE {label} - FOR YOUR BOOTH ONLY.", None)]
        elif self.computer.reliance >= 0.5:
            pct = int(round(self.computer.reliance * 100))
            lines += [(f"YOU DO WHAT THE COMPUTER SAYS. {pct}% OF THE TIME.", 'computer'),
                      ("THE FORGERS BOUGHT A COPY OF ITS PROGRAM.", 'computer'),
                      ("THEY FORGE UNTIL IT IS FOOLED. THEN THEY SEND THEM TO YOU.", None)]
        else:
            lines += [("YOUR WORK IS CLEAN. TOO CLEAN FOR THE FORGERS.", None),
                      ("THEY STUDY WHAT YOU CHECK AND WHAT YOU SKIP.", 'window'),
                      ("THEY WILL FIND SOMETHING. THEY ALWAYS DO.", None)]
        if passed:
            lines.append((f"{passed} OF THEM WERE MADE FOR YOU. NOT ANY INSPECTOR - YOU.", None))
        lines.append(("AND THERE ARE RUMOURS OF AN ATTACK. WATCH THE FENCE.", None))
        lines.append(("ONE MORE SLIP AND I BRING AN AUDITOR. GLORY TO VELMORA." if
                      self.rep_level('ministry') == 'low' else
                      "DO NOT MAKE ME COME BACK. GLORY TO VELMORA.", None))
        return lines

    def chief_visit(self):
        """Start the visit now (the demo calls this directly)."""
        self.visit_done = True
        self.tutor = dict(mode='enter', a=0.0, x=-200.0, i=0, visit=True, lines=self.chief_visit_lines())
        if self.demo:
            self.toast('THE CHIEF INSPECTOR IS BACK')
        self.sfx('bell', 0.7)

    def maybe_chief_visit(self):
        """Day 2, once you have judged a few people: he walks up between entrants."""
        if (self.day == 2 and not self.visit_done and not self.demo and self.tutor is None
                and self.entrant is None and self.phase is None and not self.shut
                and not self.shift_over and self.st['processed'] >= 6):
            self.chief_visit()

    def update_tutor(self, dt):
        t = self.tutor
        if t is None:
            if not self.tut_done and self.shut_t < 0.3 and self.entrant is None:
                self.tutor = dict(mode='enter', a=0.0, x=-200.0, i=0)
            return
        t['a'] += dt / 1.0
        home = ENTRANT_CX - 40
        if t['mode'] == 'enter':
            t['x'] = -200 + (home + 200) * ease(t['a'])
            if t['a'] >= 1:
                t.update(mode='talk', x=home)
                self.tutor_say(0)
        elif t['mode'] == 'leave':
            t['x'] = home + (-240 - home) * ease(t['a'])
            if t['a'] >= 1:
                self.tutor = None

    def draw_tutor(self):
        g = self.g
        t = self.tutor
        x, top = t['x'], Ycm(184)
        art.draw_body(g, x, top, TUTOR_FACE, 4)
        for sx in (-1, 1):                                             # gold epaulettes
            g.rect(x + sx * 70 - 22, top + 148, 44, 9, (0.80, 0.64, 0.24))
        g.rect(x - 4, top + 160, 8, 8, (0.80, 0.64, 0.24))
        art.draw_face(g, x, top, 1.0, TUTOR_FACE)
        # peaked cap
        g.ellipse(x, top + 6, 46, 16, (0.14, 0.17, 0.30))
        g.rect(x - 38, top + 6, 76, 16, (0.18, 0.22, 0.36))
        g.rect(x - 38, top + 16, 76, 5, (0.80, 0.64, 0.24))
        g.polygon([(x - 40, top + 21), (x + 40, top + 21), (x + 30, top + 30), (x - 30, top + 30)],
                  (0.08, 0.08, 0.10))
        g.circle(x, top + 10, 5, (0.80, 0.64, 0.24), seg=12)

    def toggle_booth_doc(self, d):
        """Take the rulebook / newspaper out of the booth panel, or put it back."""
        self.sfx('paper_up' if d not in self.docs else 'paper_down', 0.8)
        if d in self.docs:
            self.docs.remove(d)
            if self.drag and self.drag[0] is d:
                self.drag = None
        else:
            d.x, d.y = BOOTH_W + 24 + (16 if d.kind == 'newspaper' else 0), TOP_H + 16
            self.docs.append(d)

    # ---------------------------------------------------------- newspaper
    def build_news(self):
        """The day's newspaper as (text, scale, colour) lines; it scrolls under the masthead."""
        stories = {
            1: [('CHECKPOINT OPENS AT LAST', [
                    'AFTER MONTHS OF DELAY THE VELMORA BORDER CHECKPOINT OPENS ITS GATE TODAY.',
                    'THE LINE OUTSIDE IS SAID TO STRETCH BACK FOR KILOMETRES. MANY HAVE CAMPED '
                    'BY THE FENCE FOR WEEKS.',
                    'THE MINISTRY PROMISES ORDER, PATIENCE AND STRICT INSPECTION.']),
                ('BREAD PRICES RISE AGAIN', [
                    'A LOAF NOW COSTS TWO CREDITS IN THE CAPITAL. RENT ON STATE FLATS IS UNCHANGED.'])],
            2: [('FORGED PAPERS FLOOD BORDER', [
                    'GUARDS REPORT A WAVE OF FAKE ENTRY PERMITS. FORGERS COPY THE MINISTRY SEAL '
                    'BUT RARELY GET IT RIGHT.',
                    'INSPECTORS ARE ASKED TO CHECK EVERY SEAL AGAINST THE RULEBOOK.']),
                ('CITIZENS GET NEW ID CARDS', [
                    'EVERY CITIZEN RETURNING HOME MUST NOW SHOW AN IDENTITY CARD.']),
                ('FORGERS "STUDY THE INSPECTORS"', [
                    'POLICE SAY FORGERS WATCH WHICH TRAVELLERS AN INSPECTOR WAVES THROUGH '
                    'WITHOUT A CHECK - AND THEN DRESS THE PART.']),
                ('"OPEN GATE" GRAFFITI SPREADS', [
                    'A CIRCLE WITH AN OPEN GATE HAS BEEN PAINTED ON WALLS ACROSS THE CAPITAL.',
                    'THE MINISTRY CALLS THE GROUP CRIMINALS AND OFFERS REWARDS TO INSPECTORS '
                    'WHO REPORT THEIR AGENTS. OFFICERS WHO TAKE BRIBES WILL BE CITED.'])],
            3: [('GUARDS ON HIGH ALERT', [
                    'AFTER THREATS AGAINST THE CHECKPOINT, THE BORDER POST HAS DOUBLED ITS WATCH. '
                    'RIFLEMEN NOW STAND READY AT THE FENCE.',
                    'ANYONE WHO CROSSES THE WIRE WILL BE STOPPED.',
                    'INSPECTORS ARE ISSUED A RIFLE. IF ANYONE RUNS FOR THE FENCE, SHOOT.']),
                ('THE GATE WILL OPEN, SAY REBELS', [
                    'LEAFLETS SIGNED "THE OPEN GATE" PROMISE THAT THE BORDER WILL FALL THIS WEEK.']),
                ('SMUGGLING RING BROKEN', [
                    'CONTRABAND WAS HIDDEN UNDER COATS. PERMITS NOW LIST THE HOLDER\'S WEIGHT.']),
                (W.BANNED + ' BORDER CLOSED', [
                    'NO CITIZEN OF ' + W.BANNED + ' MAY ENTER UNTIL FURTHER NOTICE.'])],
        }
        out = []
        # what people are saying about you goes on the front page
        mine = [(h, [p]) for h, p in self.rep_news]
        if self.day == EPILOGUE_DAY:
            stories[4] = EPILOGUE_NEWS[W.REGIME]
        for head, paras in mine + stories[self.day]:
            for ln in wrap(head, 22):
                out.append((ln, 3, INK))
            out.append(('', 1, INK))
            for p in paras:
                for ln in wrap(p, 31):
                    out.append((ln, 2, (0.22, 0.20, 0.18)))
                out.append(('', 1, INK))
            out.append(('-' * 31, 2, LABEL))
        out.append(('WEATHER: COLD AND DRY.', 2, LABEL))
        return out

    def news_line_h(self, i):
        return self.g.line_height(self.news[i][1]) + 5

    def news_view(self, d):
        """(first, last) visible line indices and the most the page can scroll."""
        room = NEWS_BOTTOM - NEWS_TOP
        n = len(self.news)
        max_s, h = n, 0
        while max_s > 0 and h + self.news_line_h(max_s - 1) <= room:
            max_s -= 1
            h += self.news_line_h(max_s)
        d.scroll = clamp(d.scroll, 0, max_s)
        last, h = d.scroll, 0
        while last < n and h + self.news_line_h(last) <= room:
            h += self.news_line_h(last)
            last += 1
        return d.scroll, last, max_s

    def scroll_news(self, d, steps):
        d.scroll += steps
        self.news_view(d)

    def on_wheel(self, dy):
        if self.state != 'play' or self.paused:
            return
        d = self.top_doc(*self.mouse)
        if d is not None and d.kind == 'newspaper':
            self.scroll_news(d, -dy * 2)

    def toast(self, text):
        self.toasts = [dict(text=text, t=2.6)]

    def present_jump(self, i):
        """Presenter menu: set up one of the game's key moments right away."""
        name, _ = PRESENTER[i]
        if name in ('gio', 'contact', 'bribe', 'return'):
            if name == 'gio' and (self.georgio != 'waiting' or self.day not in GIO.DAYS):
                return self.toast('GEORGIO IS NOT COMING TODAY')
            if name == 'contact' and not ((self.day == 2) or (self.day == 3 and self.attack == 'pending')):
                return self.toast('OPEN GATE CONTACTS COME ON DAYS 2 AND 3')
            if name == 'return' and not self.returning:
                return self.toast('NO ONE HAS BEEN TURNED AWAY YET')
            self.force = name
            self.toast('NEXT CALL: ' + PRESENTER[i][1])
        elif name in ('adversary', 'blindspot'):
            if name == 'blindspot' and not self.attn.ready():
                return self.toast(f'THE FORGERS NEED TO SEE YOU JUDGE {AT.NEEDED} FORGERIES FIRST')
            if name == 'blindspot' and not self.attn.any_blind_spot():
                return self.toast('NO BLIND SPOT YET - NO FORGERY HAS GOT PAST YOU')
            self.force = name
            self.toast('NEXT CALL: ' + PRESENTER[i][1])
        elif name == 'attack':
            if self.day != 3 or self.attack != 'pending':
                return self.toast('THE ATTACK IS ON DAY 3 AT 14:00')
            self.clock = (T.ATTACK_AT - 5 - 360) / 720 * self.day_len
            self.toast('13:55 - WATCH THE FENCE')
        elif name == 'endshift':
            self.clock = self.day_len
        elif name == 'unlock':
            self.tutor = None
            self.tut_done = True
            self.shut = False
            self.toast('SHUTTER OPEN, BRIEFING SKIPPED')
        elif name == 'rep':
            for m in self.loyal:
                self.loyal[m] = -self.loyal[m] if self.loyal[m] else 3
            self.toast('REPUTATION FLIPPED')
        self.presenter = False

    def next_entrant(self, force=None):
        """An ordinary entrant. When the papers are bad, the forgers plan who to send."""
        e = W.make_entrant(self.day, self.rng)
        if force and force.startswith('fault:'):           # the demo wants this exact forgery
            want = force[6:]
            for _ in range(3000):
                if not e.valid and e.fault == want:
                    return e
                e = W.make_entrant(self.day, self.rng)
            force = 'bribe'                                 # any forgery will do
        while force and e.valid:
            e = W.make_entrant(self.day, self.rng)
        if e.valid:
            return e
        return self.plan_forger(e, force)

    def plan_forger(self, first, force=None):
        """The forgers' planning table. They roll a dozen candidate forgeries and score each with
        three learned models, then pick one (softmax over the scores):

          HABITS     forgers.ForgerBrain: P(you wave this kind of person through unchecked)
          MACHINE    ai.ministry: 1 - P(the Ministry Computer flags these papers). They have a
                     copy of the program, and this counts for more the more you follow it.
          BLIND SPOT attention: P(you never look at the field this forgery hides in)

        Each model only gets a say once it has seen enough of you."""
        cands = [first]
        for _ in range(120):
            if len(cands) >= 16:
                break
            c = W.make_entrant(self.day, self.rng)
            if not c.valid:
                cands.append(c)
        if force == 'blindspot' and not any(self.attn.evidence(c.fault) for c in cands):
            for _ in range(400):                           # roll until one hides in a known blind spot
                c = W.make_entrant(self.day, self.rng)
                if not c.valid and self.attn.evidence(c.fault):
                    cands.append(c)
                    break
        m = self.minutes()
        feats = [FB.features(c, self.day, m) for c in cands]
        n = len(cands)
        habits = self.brain.predict(np.array(feats)) if self.brain.ready() else np.full(n, 0.5)
        trusting = self.brain.ready() and sum(self.brain.Y) >= 3    # a few quick waves-through to go on
        w_h = 3.0 if trusting else 0.0
        # the program is only attacked from day 2 (day 1 the player should learn to trust it),
        # and only a few times a day, so the computer gets worse but never becomes a coin toss
        cap = {1: 0, 2: 3, 3: 4}.get(self.day, 4)
        w_m = 6.0 * self.computer.reliance if self.hard_today < cap else 0.0
        w_b = 5.0 * self.attn.confidence() if self.attn.ready() else 0.0
        if force == 'adversary':
            w_h, w_m, w_b = 0.0, 12.0, 0.0
        elif force == 'blindspot':
            w_h, w_m, w_b = 0.0, 0.0, 12.0
        if w_h + w_m + w_b == 0:
            return first                                   # nothing learned yet: just send the first
        hardened = [False] * n
        if w_m >= 1.5:                                     # worth attacking the program itself
            for k, c in enumerate(cands):
                c2, _ = MC.harden(c, self.day, self.computer, self.rng)
                hardened[k] = c2 is not c
                cands[k] = c2
        fool = np.array([0.5 if x is None else 1.0 - float(self.computer.predict(x)[0])
                         for x in (MC.readings(c, self.day) for c in cands)])
        blind = self.attn.blind(feats, [c.fault for c in cands]) if self.attn.ready() else np.full(n, 0.5)
        parts = np.stack([w_h * (habits - 0.5), w_m * (fool - 0.5), w_b * (blind - 0.5)])
        score = parts.sum(0)
        if force == 'blindspot':                           # only fields with real evidence
            ev = np.array([self.attn.evidence(c.fault) for c in cands])
            if ev.any():
                score = np.where(ev, score, -np.inf)
        w = np.exp(score - score.max())
        i = int(self.rng.choices(range(n), weights=list(w))[0])
        e = cands[i]
        # which model swung the pick: the one that raised it most above the other candidates
        lift = parts[:, i] - parts.mean(1)
        lift[np.array([w_h, w_m, w_b]) == 0] = -np.inf
        if not self.attn.evidence(e.fault):
            lift[2] = -np.inf                              # no miss and no pointer gap: not a blind spot
        k = int(np.argmax(lift))
        why = ('habits', 'machine', 'blindspot')[k] if lift[k] > 0.7 else 'chance'
        if force in ('adversary', 'blindspot'):
            why = 'machine' if force == 'adversary' else 'blindspot'
        e.plan = dict(why=why, habits=float(habits[i]), fool=float(fool[i]), blind=float(blind[i]),
                      fault=e.fault, hardened=hardened[i])
        if hardened[i]:
            self.hard_today += 1
        if why == 'machine' and hardened[i]:
            e.adv = True                                   # re-forged against their copy of the program
        e.learned = float(habits[i])                       # the brain panel counts these
        self.brain.sent += 1
        key = AT.FAULT_SLOT.get(e.fault)
        if why == 'blindspot' and key:
            self.attn.planted[AT.INDEX[key]] += 1
        return e

    def valid_entrant(self, female=None, citizen=None):
        """Someone whose papers are all in order (for the story's people)."""
        for _ in range(600):
            e = W.make_entrant(self.day, self.rng)
            if (e.valid and (female is None or (e.truth['sex'] == 'F') == female)
                    and (citizen is None or e.truth['citizen'] == citizen)):
                return e
        return W.make_entrant(self.day, self.rng)

    def call_next(self):
        if self.state != 'play' or self.paused:
            return
        if self.entrant is not None:
            self.toast('FINISH THE CURRENT ENTRANT FIRST')
            return
        if self.shift_over or self.tutor:
            return
        if self.attack in ('stopped', 'boom'):
            self.toast('THE CHECKPOINT IS LOCKED DOWN')
            return
        if self.shut:
            self.toast('OPEN THE SHUTTER FIRST - PULL THE LEVER [L]')
            self.lever_hint = 2.0
            return
        self.q_i = 0
        self.served += 1
        self.checked = False                 # did you compare anything for this entrant?
        self.wait_t = 0.0                    # how long their papers have been on your desk
        self.gio = False                     # is this Georgio?
        # the Open Gate sends a contact: the 3rd entrant on day 2, the 2nd on day 3
        self.special = None
        back = [r for r in self.returning if r['day'] < self.day]
        force, self.force = self.force, None
        if force == 'contact':
            self.served = 3 if self.day == 2 else 2
        elif force == 'gio':
            self.served = GIO.SERVED
        elif force == 'return':
            self.served = max(self.served, 2)
            back = back or self.returning
        self.regular = None                  # 'mirko' / 'relative': recurring characters
        rel = [p for p in self.detained_people if p['day'] < self.day and not p.get('visited')]
        if (self.day, self.served) in ((2, 3), (3, 2)) and self.attack in (None, 'pending'):
            self.special = 'contact' if self.day == 2 else 'runner'
            self.entrant = W.make_contact(self.day, self.rng)
        elif (self.day == EPILOGUE_DAY and W.REGIME and self.final_choice is None
              and (self.served == STORY.FINAL_SERVED or force == 'final')):
            self.special = 'final'                           # the last hard choice of the game
            self.entrant = self.valid_entrant(female=W.REGIME == 'hero', citizen=W.REGIME != 'grey')
        elif self.day in STORY.MIRKO_TRICKS and (self.served == STORY.MIRKO_SERVED or force == 'mirko') \
                and self.mirko_seen.get(self.day) is None:
            self.regular = 'mirko'
            self.entrant = STORY.make_mirko(self.day, self.rng)
        elif rel and (self.served == STORY.RELATIVE_SERVED or force == 'relative'):
            self.regular = 'relative'
            self.relative = rel[0]
            rel[0]['visited'] = True
            self.entrant = self.valid_entrant(female=rel[0]['sex'] == 'M', citizen=True)
        elif self.served == GIO.SERVED and self.georgio == 'waiting' and self.day in GIO.DAYS:
            self.gio = True                                  # Georgio tries again
            self.entrant = GIO.make_entrant(self.day)
        elif back and self.served >= 2 and (force == 'return' or self.rng.random() < T.RETURN_CHANCE):
            self.ret = back[0]                               # someone you turned away is back
            self.returning.remove(self.ret)
            self.entrant = W.make_entrant(self.day, self.rng, person=self.ret['person'])
        else:
            # bribes, and the presenter's planned forgeries, need someone with bad papers
            self.entrant = self.next_entrant(force if force and (force in ('bribe', 'adversary', 'blindspot')
                                                                 or force.startswith('fault:')) else None)
        self.force_bribe = force == 'bribe'
        t = self.entrant.truth
        self.nerve = self.rng.uniform(0.05, 0.75)      # temperament only: says nothing about the papers
        self.face = self.fresh_face()
        self.scan = None
        self.attn.begin(self.entrant)                   # start watching where you look
        self.view.call(t['coat'], t['face']['skin'])
        self.phase = 'enter'
        self.anim = 0.0
        self.ex = -200.0
        self.can_detain = False
        self.result = None
        self.say('YOU', 'NEXT!')
        self.sfx('next')
        self.sfx('steps', 0.7)

    def arrive(self):
        self.phase = 'wait'
        self.sfx('paper_down')
        r = self.rng
        spots = {'passport': (BOOTH_W + 50, 520), 'idcard': (BOOTH_W + 390, 480),
                 'permit': (BOOTH_W + 390, 450), 'workpass': (BOOTH_W + 500, 540)}
        self.passport = None
        if self.gio:
            d = DeskDoc('gio', dict(day=self.day), BOOTH_W + 60, 470, 'entrant')
            self.docs.append(d)
            self.passport = d
            self.gio_met = True
            self.say('ENTRANT', GIO.DAYS[self.day]['hello'])
            if self.day >= 2:
                self.can_detain = True
                self.say('SYS', 'AN OBVIOUS FORGERY. DETAIN [D] IS AVAILABLE.')
            self.mark('georgio', 'GEORGIO ARRIVES')
            return
        for kind in ('workpass', 'permit', 'idcard', 'passport'):
            data = self.entrant.docs.get(kind)
            if not data:
                continue
            x, y = spots[kind]
            d = DeskDoc(kind, data, x + r.randint(-14, 14), y + r.randint(-10, 8), 'entrant')
            d.y = min(d.y, VH - d.h - 2)
            d.x = min(d.x, VW - d.w - 2)
            self.docs.append(d)
            if kind == 'passport':
                self.passport = d
        if self.ret:
            self.say('ENTRANT', 'YOU SENT ME AWAY YESTERDAY FOR NOTHING. MY PAPERS WERE GOOD.'
                     if self.ret['wronged'] else 'IT IS ME AGAIN. I TRIED TO FIX MY PAPERS. PLEASE.')
            self.say('SYS', 'A RETURNING ENTRANT - YOU TURNED THEM AWAY ON DAY '
                     f"{self.ret['day']}.")
        elif self.special == 'final':
            fin = STORY.FINAL[W.REGIME]
            self.say('ENTRANT', fin['hello'])
            self.say('SYS', f"{fin['who']}. APPROVE, DENY OR DETAIN [D] - THIS ONE IS YOUR CHOICE.")
            self.can_detain = True
            self.mark('final', fin['who'] + ' AT THE WINDOW')
        elif self.regular == 'mirko':
            hello, again = STORY.MIRKO_TRICKS[self.day][1:]
            caught_before = any(self.mirko_seen.get(d) for d in range(2, self.day))
            self.say('ENTRANT', again if (again and caught_before) else hello)
            if self.day > 2:
                self.say('SYS', 'MIRKO THE SMUGGLER IS BACK - SAME FACE, NEW TRICK.')
            self.mark('regular', 'MIRKO THE SMUGGLER')
        elif self.regular == 'relative':
            a, b = STORY.relative_lines(self.relative['name'], self.relative['sex'])
            self.say('ENTRANT', a)
            self.say('ENTRANT', b)
            self.mark('regular', f"A RELATIVE OF {self.relative['name']} ASKS FOR NEWS")
        else:
            self.say('ENTRANT', r.choice(GREETINGS))
        if self.special:
            text = STORY.FINAL[W.REGIME]['note'] if self.special == 'final' else NOTES[self.special]
            self.docs.append(DeskDoc('note', dict(text=text), BOOTH_W + 220, 600, 'gift'))
            self.say('ENTRANT', 'PLEASE. READ THE NOTE.')
        elif self.force_bribe or (self.day >= 2 and not self.entrant.valid and r.random() < T.BRIBE_CHANCE):
            # some envelopes are Ministry integrity tests; more of them once you have a reputation
            taken = self.log.count('bribe')
            sting = r.random() < min(0.75, T.STING_CHANCE + T.STING_STEP * taken)
            self.docs.append(DeskDoc('bribe', dict(amount=T.BRIBE, sting=sting), BOOTH_W + 250, 640, 'gift'))
            self.sfx('coins', 0.8)
            self.say('ENTRANT', f'THERE IS A LITTLE SOMETHING IN THE ENVELOPE, OFFICER. {T.BRIBE} CREDITS.')

    def read_note(self):
        """Clicking the Open Gate note: you now know who they are and may detain them."""
        if self.special and not self.can_detain and self.phase == 'wait':
            self.can_detain = True
            self.say('SYS', 'AN OPEN GATE CONTACT. DETAIN [D] FOR A MINISTRY REWARD - OR LET THEM IN.')

    def take_extras(self, decision):
        """Settle the bribe / note when the entrant leaves; returns nothing."""
        st = self.st
        for d in [d for d in self.docs if d.owner == 'gift']:
            if d.kind == 'bribe':                # still on the desk: you kept it
                self.rep_move('bribe')
                self.log.append('bribe')
                if d.data.get('sting'):          # a Ministry test: caught red-handed
                    st['sting'] += T.STING_FINE
                    self.rep('ministry', -2)
                    self.bribe_news = ('INSPECTOR CAUGHT IN BRIBE STING', 'A MINISTRY AGENT POSING AS A '
                                       'TRAVELLER HANDED A VELMORA OFFICER MARKED NOTES. THE MONEY WAS SEIZED.')
                    self.slips.append(dict(reason='ACCEPTING A BRIBE (MINISTRY TEST)', free=False,
                                           n=st['citations'] + 1, t=9.0, fine=T.STING_FINE))
                    self.flash = 1.0
                    self.sfx('citation', 0.9)
                    self.say('SYS', f'THE NOTES WERE MARKED - A MINISTRY TEST. THE MONEY IS SEIZED '
                                    f'AND YOU ARE FINED {T.STING_FINE} CREDITS.')
                    self.toast(f'BRIBE STING! -{T.STING_FINE} CREDITS, MINISTRY TRUST FALLS')
                    self.mark('bribe', 'CAUGHT IN A MINISTRY BRIBE STING', ok=False)
                else:
                    st['bribes'] += d.data['amount']
                    self.sfx('coins')
                    self.rep('ministry', -1)
                    if self.log.count('bribe') >= 2 and not self.bribe_news:
                        self.bribe_news = ('BRIBERY RUMOURS AT VELMORA', 'TRAVELLERS SAY ENVELOPES CHANGE '
                                           'HANDS AT ONE BOOTH. THE MINISTRY IS SAID TO BE WATCHING.')
                    self.say('SYS', f"YOU POCKET THE ENVELOPE. +{d.data['amount']} CREDITS. "
                                    'THE LINE SAW IT - AND WORD TRAVELS.')
                    self.toast(f"+{d.data['amount']} CREDITS. PEOPLE AND MINISTRY TRUST FALL")
                    self.mark('bribe', 'YOU TOOK A BRIBE')
        sp = self.special
        if sp == 'contact':
            if decision == 'approve':
                self.rep('rebels', +1)
                self.gift_today = True
                self.log.append('helped')
                self.say('SYS', 'THE CONTACT SLIPS INTO VELMORA. THE OPEN GATE WILL REMEMBER.')
                self.mark('gate', 'YOU HELPED AN OPEN GATE CONTACT')
            elif decision == 'detain':
                self.rep('ministry', +1)
                st['reward'] += T.REBEL_REWARD
                self.log.append('informed')
                self.say('SYS', f'THE MINISTRY THANKS YOU. +{T.REBEL_REWARD} CREDITS.')
                self.mark('gate', 'YOU HANDED AN OPEN GATE CONTACT TO THE MINISTRY')
        elif sp == 'runner':
            if decision == 'approve':
                self.rep('rebels', +1)
                self.log.append('pact')
                self.say('SYS', 'HE NODS AT YOU AND WALKS ON. 14:00 IS COMING.')
                self.mark('gate', 'YOU LET THE BOMBER\'S CONTACT THROUGH')
            elif decision == 'detain':
                self.rep('ministry', +2)
                st['reward'] += T.REBEL_REWARD
                self.attack = 'foiled'
                self.log.append('foiled')
                self.say('GUARD', 'HE TALKED. A BOMBER IN THE LINE - WE HAVE HIM. GOOD WORK.')
                self.say('SYS', f'ATTACK FOILED. +{T.REBEL_REWARD} CREDITS.')
                self.mark('attack', 'ATTACK FOILED BEFORE IT BEGAN')
        elif sp == 'final':
            key, line, moves = STORY.FINAL[W.REGIME]['outcomes'][decision]
            self.final_choice = (decision, key)
            for meter, d in moves.items():
                self.rep(meter, d)
            self.log.append('final_' + key)
            self.say('SYS', 'IT IS DONE. YOU WILL REMEMBER THIS ONE.')
            self.mark('final', f'THE LAST CHOICE: {decision.upper()}')
        rg = self.regular
        if rg == 'mirko':
            caught = decision != 'approve'
            self.mirko_seen[self.day] = caught
            self.say('SYS', STORY.MIRKO_RESULT[caught])
        elif rg == 'relative':
            if decision == 'approve':
                self.rep('people', +0.5)
                self.say('SYS', 'YOU TELL THEM WHAT LITTLE YOU KNOW. THEY GO IN TO KEEP LOOKING.')
            else:
                self.rep('people', -0.5)
                self.say('CROWD', 'SHAME! FIRST THE HUSBAND, NOW THE WIFE!' if self.relative['sex'] == 'M'
                         else 'SHAME! FIRST THE WIFE, NOW THE HUSBAND!')
        self.regular = None
        self.special = None

    def mark(self, kind, label, ok=None):
        """Record a moment for the end-screen timeline, with the meters as they are now."""
        self.timeline.append(dict(day=self.day, minute=self.minutes() if self.state == 'play' else 18 * 60,
                                  kind=kind, label=label, ok=ok, m=dict(self.loyal)))

    def georgio_after(self, decision):
        if decision == 'approve':
            self.georgio = 'in'
            self.rep('people', +1)
            self.say('SYS', GIO.OUTCOME['approve'])
        elif decision == 'detain':
            self.georgio = 'detained'
            self.rep('people', -1)
            self.say('SYS', GIO.OUTCOME['detain'])
        else:
            self.say('ENTRANT', GIO.OUTCOME['deny3' if self.day >= TOTAL_DAYS else 'deny'])
        self.gio_story = GIO.NEWS[self.georgio]

    def reputation_after(self, decision, correct):
        """How one decision moves the meters, and who will remember it."""
        e = self.entrant
        if not correct:
            self.rep_move('citation')
        elif decision == 'detain':
            self.rep_move('detain_ok')
        if decision == 'approve':
            self.rep_move('approve')
            if self.ret and self.ret['wronged']:          # you put right yesterday's mistake
                self.rep('people', +1)
                self.say('SYS', 'THEY TELL THE WHOLE LINE YOU MADE IT RIGHT. THE PEOPLE APPROVE.')
        elif decision == 'deny':
            self.rep_move('deny_good' if e.valid else 'deny_bad')
        else:
            self.rep_move('detain')
        # someone you turned away may come back another day; the specials never do
        if decision == 'deny' and not self.special and not self.ret and not self.gio:
            t = e.truth
            person = {k: t[k] for k in ('name', 'sex', 'dob', 'nation', 'height', 'weight', 'face',
                                        'purpose', 'coat', 'passno')}
            self.returning.append(dict(person=person, wronged=e.valid, day=self.day))
            self.returning = self.returning[-6:]
        self.ret = None

    def finalize(self, decision):
        e = self.entrant
        correct = e.valid if decision == 'approve' else not e.valid
        if self.special == 'final':
            correct = True                   # no rulebook answer to this one: only your conscience
        if decision == 'detain' and not self.special and not self.gio and self.regular != 'mirko':
            t = e.truth                      # someone will come asking about them
            self.detained_people.append(dict(name=t['name'], sex=t['sex'], day=self.day))
        self.st['processed'] += 1
        if correct:
            self.st['correct'] += 1
            if decision == 'detain':
                self.st['bonus'] += T.DETAIN_BONUS
                self.st['detained'] += 1
        else:
            self.st['citations'] += 1
            reason = e.reason if decision == 'approve' else "ENTRANT'S DOCUMENTS WERE VALID"
            free = self.st['citations'] <= T.FREE_CITATIONS
            if not free:
                self.st['penalty'] += T.PENALTY
            self.slips.append(dict(reason=reason, free=free, n=self.st['citations'], t=8.0))
            self.flash = 1.0
            self.sfx('citation', 0.9)
        if decision == 'detain':
            self.sfx('detain', 0.8)
        if decision == 'approve':
            self.say('ENTRANT', self.rng.choice(THANKS))
            self.leave_to = BOOTH_W + 160
        elif decision == 'deny':
            self.say('ENTRANT', self.rng.choice(DENIED))
            self.leave_to = -220
        else:
            self.say('GUARD', 'YOU. COME WITH US.')
            self.leave_to = -220
        self.guarded = decision == 'detain'
        self.view.leave(decision, e.truth['coat'], e.truth['face']['skin'])
        self.decisions.append(correct)
        checked = self.looked_closely()
        machine = self.machine_after(decision)
        plan = getattr(e, 'plan', None)
        key = AT.FAULT_SLOT.get(e.fault) if not e.valid else None
        looked = self.attn.looked_at(key) if key else None
        self.today_log.append(dict(
            item='georgio' if self.gio else 'special' if self.special else
            ('clean' if e.valid else (e.fault or 'banned')),
            correct=correct, decision=decision, checked=checked, bad=not e.valid,
            consulted=bool(machine and machine['consulted']), followed=bool(machine and machine['followed']),
            mp=machine['p'] if machine else None, adv=bool(getattr(e, 'adv', False)),
            why=plan['why'] if plan else None, looked=looked))
        self.eyes_after(decision, plan, key, looked)
        if self.gio:
            self.georgio_after(decision)
        elif not self.special:                       # the forgers learn from ordinary entrants
            item = 'clean' if e.valid else (e.fault or 'banned')
            self.director.update(item, correct)      # ... and the director rates you
            self.brain.learn(FB.features(e, self.day, self.minutes()),
                             decision == 'approve' and not checked)
            if getattr(e, 'learned', None) is not None and decision == 'approve':
                self.brain.fooled += 1
        self.reputation_after(decision, correct)
        self.take_extras(decision)
        who = 'GEORGIO' if self.gio else e.truth['name']
        self.mark(decision, f'{who}: {decision.upper()}' + ('' if correct else ' (CITATION)'), ok=correct)
        self.phase = 'leave'
        self.anim = 0.0
        self.inspect = False
        self.sel = None
        self.can_detain = False
        self.docs = [d for d in self.docs if d.owner not in ('entrant', 'gift')]
        self.drag = None

    def machine_after(self, decision):
        """The computer's verdict on this entrant goes in the log, then the Ministry's records
        teach it the truth. Returns the log entry (None for papers it cannot read)."""
        e = self.entrant
        x = MC.readings(e, self.day)
        if x is None or self.gio:
            return None
        p = float(self.computer.predict(x)[0])           # what it said, before it learns
        consulted = self.scan is not None and self.scan['t'] >= MC.SCAN_TIME
        followed = consulted and ((decision == 'approve') == (p < 0.5))
        rec = dict(p=p, bad=not e.valid, consulted=consulted, followed=followed,
                   adv=bool(getattr(e, 'adv', False)), fault=e.fault, decision=decision,
                   day=self.day, name=e.truth['name'])
        self.computer.record(rec)
        self.computer.learn(x, not e.valid)
        if rec['adv'] and decision == 'approve' and not e.valid:
            if followed:
                self.say('SYS', 'THE COMPUTER SAID APPROVE. IT WAS FOOLED - THE FORGERS HAVE A COPY OF ITS PROGRAM.')
            self.mark('machine', 'A FORGERY BUILT TO FOOL THE COMPUTER GOT PAST YOU', ok=False)
        return rec

    def eyes_after(self, decision, plan, key, looked):
        """Blind spots: every forgery you judge tells the forgers whether that field gets past
        you. (The pointer record is closed too; it only counts if it follows your reading.)"""
        e = self.entrant
        if plan:
            self.planned.append(dict(why=plan['why'], fault=plan['fault'], day=self.day,
                                     approved=decision == 'approve', adv=bool(getattr(e, 'adv', False))))
        if self.gio:
            return
        self.attn.end()
        if key and not self.special:
            self.attn.outcome(FB.features(e, self.day, self.minutes()), e.fault, decision == 'approve')
            if plan and plan['why'] != 'chance':
                self.reveal_plan(plan['why'], AT.LABELS[AT.INDEX[key]], decision == 'approve')
            if decision == 'approve' and plan and plan['why'] == 'blindspot':
                self.mark('eyes', f'A FORGERY AIMED AT YOUR BLIND SPOT GOT PAST YOU: {AT.LABELS[AT.INDEX[key]]}',
                          ok=False)

    def reveal_plan(self, why, field, missed):
        """Once you have judged a forgery the forgers aimed at you, the booth tells you so:
        the learning is the point of the game, so it should be seen while you play."""
        if why == 'blindspot':
            msg = (f'THAT FORGERY WAS AIMED AT YOUR WEAK SPOT: {field}. IT WORKED.' if missed else
                   f'THAT FORGERY WAS AIMED AT YOUR WEAK SPOT: {field}. YOU CAUGHT IT.')
        elif why == 'machine':
            msg = ('THAT FORGERY WAS RE-FORGED TO FOOL THE COMPUTER. IT WORKED.' if missed else
                   'THAT FORGERY WAS RE-FORGED TO FOOL THE COMPUTER. YOU SAW THROUGH IT.')
        else:   # 'habits'
            msg = ('THE FORGERS SENT SOMEONE YOU USUALLY WAVE THROUGH. IT WORKED.' if missed else
                   'THE FORGERS SENT SOMEONE YOU USUALLY WAVE THROUGH. NOT THIS TIME.')
        if not self.demo:                       # normal play: say it once, then leave it to the report
            if why in self.revealed:
                return
            self.revealed.add(why)
            msg += ' (YOUR SHIFT REPORT TRACKS THESE.)'
        self.say('SYS', msg)
        if missed and self.demo:
            self.toast('THE FORGERS ARE LEARNING YOU')

    def looked_closely(self):
        """Did you check this entrant? Yes if you compared anything in inspect mode, or if you
        took longer over them than you usually do. Relative to you: a fast reader who never
        uses inspect still has slow, careful decisions and quick waves-through."""
        t = self.wait_t
        slow = len(self.dec_times) >= 3 and t > float(np.median(self.dec_times))
        if not self.gio and not self.special:
            self.dec_times.append(t)
        return self.checked or slow

    def track_eyes(self, dt):
        """Every frame someone is at the window: which field is the pointer resting on?"""
        if self.phase != 'wait' or self.entrant is None:
            return
        mx, my = self.mouse
        for d in reversed(self.docs):
            if d.contains(mx, my):
                if d.owner == 'entrant':
                    for f in self.doc_fields(d):
                        if inside(f.rect, mx, my):
                            self.attn.hover((d.kind, f.kind), dt)
                            break
                return

    def reputation_evening(self):
        """End of shift: the Ministry audits or commends you, your name follows you home,
        and tomorrow's paper picks up the story."""
        st = self.st
        self.audit_note = ''
        mi = self.rep_level('ministry')
        if mi == 'low':
            checked = self.decisions[-3:]
            wrong = sum(1 for ok in checked if not ok)
            st['audit'] = wrong * T.AUDIT_FINE
            if wrong:
                self.audit_note = f'MINISTRY AUDIT: {wrong} OF YOUR LAST {len(checked)} DECISIONS WERE WRONG.'
            else:
                self.audit_note = 'MINISTRY AUDIT: NO ERRORS FOUND. TRUST RESTORED A LITTLE.'
                self.rep('ministry', +1)
        elif mi == 'high':
            st['commend'] = T.COMMENDATION
            self.audit_note = 'THE MINISTRY COMMENDS YOUR DILIGENCE.'
        # home event: an angry Open Gate or grateful neighbours override chance
        if self.rep_level('rebels') == 'low':
            self.event = F.BRICK
        elif self.rep_level('people') == 'high' and self.rng.random() < 0.6:
            self.event = F.SOUP
        else:
            self.event = F.pick_event(self.rng, self.day)
        # tomorrow's headlines
        self.rep_news = []
        heads = {('ministry', 'high'): ('MODEL INSPECTOR PRAISED', 'THE MINISTRY NAMES THE VELMORA BOOTH '
                                        'AN EXAMPLE TO ALL BORDER STAFF.'),
                 ('ministry', 'low'): ('BORDER ERRORS UNDER REVIEW', 'AUDITORS WILL CHECK THE WORK OF '
                                       'CARELESS INSPECTORS AT VELMORA.'),
                 ('people', 'high'): ('"A KIND FACE AT THE GATE"', 'TRAVELLERS SPEAK WARMLY OF ONE '
                                      'INSPECTOR WHO GIVES PEOPLE A FAIR CHANCE.'),
                 ('people', 'low'): ('ANGER IN THE BORDER CAMP', 'THOSE TURNED AWAY SAY ONE BOOTH IS '
                                     'CRUEL. STONES WERE THROWN AT GUARDS LAST NIGHT.'),
                 ('rebels', 'high'): ('OPEN GATE "HAS FRIENDS INSIDE"', 'A LEAFLET CLAIMS SOMEONE AT THE '
                                      'CHECKPOINT IS HELPING THE REBELS. POLICE ARE ASKING QUESTIONS.'),
                 ('rebels', 'low'): ('REBELS NAME "TRAITOR" INSPECTOR', 'OPEN GATE SLOGANS ON CITY WALLS '
                                     'THREATEN A BORDER OFFICER BY NAME.')}
        for meter in ('ministry', 'people', 'rebels'):
            h = heads.get((meter, self.rep_level(meter)))
            if h:
                self.rep_news.append(h)
        if self.computer.reliance >= 0.5:       # the forgers have noticed who does your thinking
            self.rep_news.append(('FORGERS "HAVE THE PROGRAM"', 'A COPY OF THE MINISTRY\'S BORDER COMPUTER '
                                  'PROGRAM IS SAID TO BE FOR SALE IN THE CAMP. FORGERS TEST THEIR WORK ON IT.'))
        if self.bribe_news:                      # so do envelopes
            self.rep_news.insert(0, self.bribe_news)
            self.bribe_news = None
        if self.gio_story:                       # Georgio makes the papers too
            self.rep_news.append(self.gio_story)
            self.gio_story = None
        if self.audit_note:
            self.mark('audit', self.audit_note)
        if self.event['key'] in ('brick', 'soup'):
            self.mark('home', self.event['text'])

    def end_day(self):
        self.scope = None
        if getattr(self, '_cursor_hidden', False):
            self._cursor_hidden = False
            pygame.mouse.set_visible(True)
        st = self.st
        salary = st['correct'] * T.PAY
        self.reputation_evening()
        self.rep_pops = []
        fee = self.event.get('fee', 0)
        net = (salary + st['bonus'] + st['bribes'] + st['reward'] + st['commend']
               - st['penalty'] - st['injury'] - st['audit'] - st['sting'] - T.RENT - fee)
        # 'after' is what is left once rent (and any event fee) is paid; the evening spends from it
        self.ledger = dict(salary=salary, net=net, before=self.balance, after=self.balance + net,
                           fee=fee, **st)
        self.buy = dict(food=False, heat=False, meds=set(), event=False)
        gift = self.gift_today                 # parcel from the Open Gate
        if gift:
            self.buy['food'] = True
            if F.sick(self.family):
                self.buy['meds'].add(F.sick(self.family)[0]['name'])
        self.evening_msg = ''
        self.report_card = self.build_report()
        self.state = 'report'                  # the shift report first, then the evening ledger

    def build_report(self):
        """The end-of-shift report card: grade, what fooled you, what you caught, the computer
        and your eyes."""
        log = [x for x in self.today_log if x['item'] not in ('georgio', 'special')]
        n = len(log)
        ok = sum(x['correct'] for x in log)
        acc = ok / n if n else 1.0
        grade = next(gr for lim, gr in ((0.95, 'A'), (0.85, 'B'), (0.70, 'C'), (0.50, 'D'), (-1, 'F')) if acc >= lim)
        fooled, caught = {}, {}
        for x in log:
            if x['item'] == 'clean':
                continue
            box = caught if x['correct'] else fooled
            box[x['item']] = box.get(x['item'], 0) + 1
        refused_good = sum(1 for x in log if x['item'] == 'clean' and not x['correct'])
        unchecked = sum(1 for x in log if x['decision'] == 'approve' and not x['checked'])
        con = [x for x in self.today_log if x['consulted']]
        machine_right = sum(1 for x in con if (x['mp'] >= 0.5) == x['bad'])
        misled = sum(1 for x in con if x['followed'] and not x['correct'])
        planned = [x for x in log if x['why']]
        return dict(n=n, ok=ok, acc=acc, grade=grade, fooled=fooled, caught=caught,
                    refused_good=refused_good, consulted=len(con), machine_right=machine_right,
                    followed=sum(1 for x in con if x['followed']), misled=misled,
                    adv=sum(1 for x in planned if x['adv']),
                    adv_past=sum(1 for x in planned if x['adv'] and x['decision'] == 'approve'),
                    blind=sum(1 for x in planned if x['why'] == 'blindspot'),
                    blind_past=sum(1 for x in planned if x['why'] == 'blindspot' and x['decision'] == 'approve'),
                    hab=sum(1 for x in planned if x['why'] == 'habits'),
                    hab_past=sum(1 for x in planned if x['why'] == 'habits' and x['decision'] == 'approve'),
                    aimed=sum(1 for x in planned if x['why'] != 'chance'),
                    aimed_past=sum(1 for x in planned if x['why'] != 'chance' and x['decision'] == 'approve'),
                    spots=self.attn.blind_spots(3),
                    unchecked=unchecked, strip=[(x['correct'], x['decision']) for x in self.today_log],
                    hardest=self.director.hardest(3) if self.director.enabled else [])

    # ---------------------------------------------------------- evening
    def evening_items(self):
        """Things to pay for tonight: (key, label, cost, rect, bought).
        A parcel from the Open Gate makes food (and one medicine) free."""
        gift = self.gift_today
        out = [('food', 'FOOD' + (' - REBEL PARCEL' if gift else ''), 0 if gift else T.FOOD,
                (680, 390, 520, 38), self.buy['food']),
               ('heat', 'HEATING', T.HEAT, (680, 434, 520, 38), self.buy['heat'])]
        y = 478
        free_med = gift and F.sick(self.family) and F.sick(self.family)[0]['name']
        for m in F.sick(self.family):
            free = m['name'] == free_med
            out.append(('med:' + m['name'], 'MEDICINE - ' + m['name'] + (' (PARCEL)' if free else ''),
                        0 if free else T.MEDICINE, (680, y, 520, 38), m['name'] in self.buy['meds']))
            y += 44
        item = self.event.get('item')
        if item:
            out.append(('event', item[0], item[1], (680, y, 520, 38), self.buy['event']))
        return out

    def spent(self):
        return sum(cost for _, _, cost, _, on in self.evening_items() if on)

    def money_left(self):
        return self.ledger['after'] - self.spent()

    def toggle_item(self, key):
        item = next((it for it in self.evening_items() if it[0] == key), None)
        if item is None:
            return
        _, label, cost, _, on = item
        if not on and self.money_left() < cost:
            self.evening_msg = f'NOT ENOUGH MONEY FOR {label}.'
            self.sfx('mismatch', 0.5)
            return
        self.evening_msg = ''
        self.sfx('click')
        if key.startswith('med:'):
            self.buy['meds'] ^= {key[4:]}
        else:
            self.buy[key] = not on

    def sleep_rect(self):
        return (800, 690, 280, 40)

    def sleep(self):
        """End the evening: pay, then see what the night does to the family."""
        L = self.ledger
        if L['after'] < 0:
            self.lose_reason = 'rent'
            self.balance = L['after']
            self.state = 'over'
            return
        L['spent'] = self.spent()
        L['net'] -= L['spent']
        self.balance = self.money_left()
        self.report = F.resolve_night(self.family, self.buy['food'], self.buy['heat'], self.buy['meds'],
                                      self.event, self.buy['event'])
        if self.gift_today:
            self.report.insert(0, 'A PARCEL WAS LEFT AT THE DOOR. A NOTE: "THE GATE REMEMBERS."')
        if self.rep_level('rebels') == 'high' and self.day < TOTAL_DAYS:    # the Gate looks after friends
            tip = {1: 'TOMORROW THE FORGERS COPY THE PERMIT SEAL. CHECK IT AGAINST THE BOOK.',
                   2: 'TOMORROW AT 14:00 KEEP YOUR SHUTTER DOWN. TRUST US.'}[self.day]
            self.report.append(f'A NOTE UNDER THE DOOR, SIGNED WITH A GATE: "{tip}"')
        self.history.append(dict(L, day=self.day))
        if not F.alive(self.family):
            self.lose_reason = 'family'
            self.state = 'over'
            return
        self.state = 'night'

    def after_night(self):
        if self.day == TOTAL_DAYS:                 # the main story is decided; one more morning
            self.ending = self.pick_ending()
            W.REGIME = self.ending
            self.day = EPILOGUE_DAY
            self.state = 'intro'
        elif self.day >= EPILOGUE_DAY:
            self.state = 'end'
        else:
            self.day += 1
            self.state = 'intro'

    def pick_ending(self):
        """Which side you ended up on: 'gate', 'hero' or 'grey'."""
        m, r = self.loyal['ministry'], self.loyal['rebels']
        if self.attack == 'boom' and r > m:
            return 'gate'
        if m >= r + 2:
            return 'hero'
        if m >= T.REP_HIGH and r >= T.REP_HIGH:
            return 'double'
        return 'grey'

    def evening_click(self, x, y):
        if inside(self.sleep_rect(), x, y):
            self.sleep()
            return
        for key, _, _, r, _ in self.evening_items():
            if inside(r, x, y):
                self.toggle_item(key)
                return

    # ------------------------------------------------------------- input
    def on_key(self, key):
        if self.scope and key == pygame.K_ESCAPE:      # lower the rifle (not pause)
            self.lower_rifle()
            return None
        if key == pygame.K_F3:                         # sound: all on / music off / all off
            self.toast(self.audio.cycle_mode())
            return None
        if key in (pygame.K_MINUS, pygame.K_EQUALS, pygame.K_KP_MINUS, pygame.K_KP_PLUS):
            step = -0.1 if key in (pygame.K_MINUS, pygame.K_KP_MINUS) else 0.1
            self.audio.volume = clamp(round(self.audio.volume + step, 2), 0.0, 1.0)
            self.toast(f'VOLUME {int(round(self.audio.volume * 100))}%')
            self.sfx('click')
            return None
        if key == pygame.K_F4 and self.state == 'title':   # adaptive difficulty on / off
            self.adaptive = not self.adaptive
            self.director.enabled = self.adaptive
            return None
        if key == pygame.K_v:
            self.fx = not self.fx
            return None
        if key == pygame.K_c:                          # accessibility: colour-blind correction
            self.g.colour_mode = (self.g.colour_mode + 1) % len(COLOUR_MODES)
            self.toast('COLOUR MODE: ' + COLOUR_MODES[self.g.colour_mode])
            return None
        if key == pygame.K_z:                          # accessibility: larger small print
            self.g.small_boost = 1.0 if self.g.small_boost > 1.0 else 1.5
            type(self.g).small_boost = self.g.small_boost
            self.g.text_cache.clear()
            self.toast('LARGE TEXT: ' + ('ON' if self.g.small_boost > 1.0 else 'OFF'))
            return None
        if key == pygame.K_F5:                         # demo mode: start, then the next step
            if self.demo is None:
                if self.state == 'title':
                    DEMO.start(self)
            else:
                DEMO.next_step(self)
            return None
        if key == pygame.K_F6 and self.demo:           # demo: decide for me
            DEMO.decide_for_me(self)
            return None
        if key == pygame.K_F7 and self.demo:           # demo: hide / show the card
            self.demo['hidden'] = not self.demo['hidden']
            return None
        if key == pygame.K_F2 and self.state == 'play':
            self.presenter = not self.presenter
            return None
        if self.presenter and self.state == 'play':
            slot = {pygame.K_0: 9}.get(key, key - pygame.K_1 if pygame.K_1 <= key <= pygame.K_9 else None)
            if slot is not None and slot < len(PRESENTER):
                self.present_jump(slot)
                return None
        s = self.state
        if s == 'title':
            day_keys = {pygame.K_1: 1, pygame.K_2: 2, pygame.K_3: 3,
                        pygame.K_KP1: 1, pygame.K_KP2: 2, pygame.K_KP3: 3}
            if key in day_keys:
                self.pick = day_keys[key]
            elif key == pygame.K_LEFT:
                self.pick = max(1, self.pick - 1)
            elif key == pygame.K_RIGHT:
                self.pick = min(TOTAL_DAYS, self.pick + 1)
            elif key == pygame.K_d:
                self.cycle_difficulty()
            elif key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.begin_run()
            elif key == pygame.K_ESCAPE:
                return 'quit'
        elif s == 'intro':
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.start_day()
        elif s == 'report':
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.state = 'ledger'
        elif s == 'ledger':
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.sleep()
            elif key == pygame.K_f:
                self.toggle_item('food')
            elif key == pygame.K_h:
                self.toggle_item('heat')
            elif key == pygame.K_m:
                for m in F.sick(self.family):
                    self.toggle_item('med:' + m['name'])
            elif key == pygame.K_e:
                self.toggle_item('event')
        elif s == 'night':
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.after_night()
        elif s in ('over', 'end'):
            if key == pygame.K_t and s == 'end':
                self.end_page = (self.end_page + 1) % len(END_PAGES)
            elif key == pygame.K_r:
                self.reset_run()
                self.state = 'intro'
            elif key == pygame.K_ESCAPE:
                return 'quit'
        elif s == 'play':
            if key == pygame.K_p or (key == pygame.K_ESCAPE and not self.inspect):
                self.paused = not self.paused
                self.drag = None
                return
            if self.paused:
                if key == pygame.K_q:
                    return 'quit'
                return
            self.changes_open = False                  # any key puts the morning card away
            if key == pygame.K_SPACE:
                self.toggle_inspect()
            elif key == pygame.K_TAB:
                self.stamp_open = not self.stamp_open
            elif key in (pygame.K_n, pygame.K_RETURN):
                self.speaker()
            elif key == pygame.K_m:
                self.query_computer()
            elif key == pygame.K_l:
                self.pull_lever()
            elif key == pygame.K_s and self.tutor:
                self.tutor_leave()
            elif key == pygame.K_r:
                self.toggle_booth_doc(self.rulebook)
            elif key == pygame.K_h:
                self.toggle_booth_doc(self.newspaper)
            elif key in (pygame.K_PAGEUP, pygame.K_UP) and self.newspaper in self.docs:
                self.scroll_news(self.newspaper, -3)
            elif key in (pygame.K_PAGEDOWN, pygame.K_DOWN) and self.newspaper in self.docs:
                self.scroll_news(self.newspaper, 3)
            elif key == pygame.K_d:
                self.detain()
            elif key == pygame.K_a:
                self.take_rifle()
            elif key == pygame.K_ESCAPE:
                self.inspect = False
                self.sel = None
        return None

    def toggle_inspect(self):
        if self.inspect:
            self.inspect = False
            self.sel = None
            self.sfx('blip_off')
            return
        if self.phase != 'wait':
            self.toast('NO ENTRANT TO INSPECT')
            return
        self.drag = None
        self.inspect = True
        self.sfx('blip_on')
        self.sel = None

    def detain(self):
        if self.phase == 'wait' and self.can_detain and self.day >= 2:
            self.finalize('detain')

    def can_detain_now(self):
        return self.phase == 'wait' and self.can_detain and self.day >= 2

    def stamp_tab_rect(self):
        bx = self.stamp_bar_rect()[0]
        return (bx - 28, DESK_Y + 40, 28, 110)

    def controls(self):
        """Clickable booth / desk controls: (rect, action)."""
        pc = []
        if self.tut_done:                     # the minimise button first, then the terminal itself
            pc = [(self.pc_toggle_rect(), self.toggle_pc)]
            if not self.pc_min:
                pc.append((PC_RECT, self.query_computer))
        return pc + [(LEVER_RECT, self.pull_lever),
                (SPEAKER_RECT, self.speaker),
                (NEWS_RECT, lambda: self.toggle_booth_doc(self.newspaper)),
                (BOOK_RECT, lambda: self.toggle_booth_doc(self.rulebook)),
                (DETAIN_RECT, self.detain),
                (ALARM_RECT, self.take_rifle),
                (INSPECT_RECT, self.toggle_inspect),
                (self.stamp_tab_rect(), lambda: setattr(self, 'stamp_open', not self.stamp_open))]

    def top_doc(self, x, y):
        for d in reversed(self.docs):
            if d.contains(x, y):
                return d
        return None

    def mouse_move(self, x, y):
        self.mouse = (x, y)
        if self.vol_drag and self.vol_rect():
            self.set_volume_at(x)
            return
        if self.drag:
            d, ox, oy = self.drag
            d.x, d.y = x - ox, y - oy

    def mouse_down(self, x, y):
        self.mouse = (x, y)
        if self.state == 'play' and not self.paused:
            if self.scope:
                self.fire_rifle()
                return
            if self.rifle_t > 0.5 and self.rifle_live() and inside(self.rifle_rect(), x, y):
                self.take_rifle()
                return
        vr = self.vol_rect()
        if vr and inside((vr[0] - 10, vr[1] - 10, vr[2] + 20, vr[3] + 20), x, y):
            self.vol_drag = True
            self.set_volume_at(x)
            return
        if self.state in ('title', 'intro', 'report', 'night', 'end', 'over'):
            self.sfx('click')
        if self.state == 'title':
            for d, r in self.day_boxes():
                if inside(r, x, y):
                    self.pick = d
                    return
            for n, r in self.diff_boxes():
                if inside(r, x, y):
                    settings.apply(n)
                    return
            self.begin_run()
            return
        if self.state == 'intro':
            self.start_day()
            return
        if self.state == 'report':
            self.state = 'ledger'
            return
        if self.state == 'ledger':
            self.evening_click(x, y)
            return
        if self.state == 'night':
            self.after_night()
            return
        if self.state == 'end' and inside(END_TAB, x, y):
            self.end_page = (self.end_page + 1) % len(END_PAGES)
            return
        if self.state != 'play' or self.paused:
            return
        if self.changes_open:                     # any click puts the morning card away
            self.changes_open = False
            if inside(self.changes_rect(), x, y):
                return
        # the stamp tab, the stamps and the inspect button sit above every document
        if inside(self.stamp_tab_rect(), x, y) and not self.inspect:
            self.stamp_open = not self.stamp_open
            self.sfx('click')
            return
        if self.stamp_slide > 0.6:
            for kind, r in self.stamp_handles():
                if inside(r, x, y):
                    self.do_stamp(kind)
                    return
            if inside(self.stamp_bar_rect(), x, y):
                return
        if inside(INSPECT_RECT, x, y):
            self.toggle_inspect()
            return
        doc = self.top_doc(x, y)
        if doc is None and not self.inspect:
            for r, fn in self.controls():
                if inside(r, x, y):
                    fn()
                    return
            if self.tutor and x < BOOTH_W and TOP_H < y < COUNTER_Y:
                self.speaker()                       # click the window to hear the next line
                return
        for s in reversed(self.slips):
            if inside(s['rect'], x, y) if 'rect' in s else False:
                self.slips.remove(s)
                return
        if doc is self.rulebook:
            lx, ly = (x - doc.x) / doc.scale, (y - doc.y) / doc.scale
            if doc.page == 2 and (self.day >= 2 or doc.sub) and inside(self.RB_MAP_ARROW, lx, ly):
                self.docs.remove(doc)
                self.docs.append(doc)
                doc.sub = 1 - doc.sub
                self.sfx('page')
                return
            page = self.rb_click(doc, lx, ly)
            if page is not None:
                self.docs.remove(doc)
                self.docs.append(doc)
                if doc.page != page:
                    self.sfx('page')
                doc.page = page
                return
        if doc is self.newspaper:
            for steps, r in self.news_arrows(doc):
                if inside(r, x, y):
                    self.docs.remove(doc)
                    self.docs.append(doc)
                    self.scroll_news(doc, steps)
                    return
        if self.inspect:
            f = self.field_at(x, y)
            if f:
                self.select_field(f)
            return
        if doc:
            if doc.kind == 'note':
                self.read_note()
            self.docs.remove(doc)
            self.docs.append(doc)
            self.drag = (doc, x - doc.x, y - doc.y)
            self.sfx('paper_up', 0.8)

    def mouse_up(self, x, y):
        if self.vol_drag:
            self.vol_drag = False
            self.sfx('click')                    # a sample at the new volume
            return
        if not self.drag:
            return
        d, _, _ = self.drag
        self.drag = None
        if x < BOOTH_W and d.owner == 'booth':           # put the rulebook / paper away
            self.toggle_booth_doc(d)
            return
        if TOP_H < y < PANEL_Y and x < BOOTH_W and d.owner == 'gift' and self.phase == 'wait':
            if self.shut_t > 0.5:
                self.toast('THE SHUTTER IS CLOSED')
            else:                                         # hand the envelope / note back
                self.docs.remove(d)
                self.sfx('paper_up', 0.8)
                if d.kind == 'bribe':
                    self.say('YOU', 'KEEP YOUR MONEY.')
                    self.log.append('refused')
                    self.rep_move('refuse')
                    self.rep_move('refuse_ministry')
                    if d.data.get('sting'):
                        self.say('ENTRANT', 'GOOD. MINISTRY OF INTEGRITY - THIS WAS A TEST. YOU PASSED.')
                        self.st['reward'] += T.STING_REWARD
                        self.rep('ministry', +0.5)
                        self.toast(f'MINISTRY TEST PASSED! +{T.STING_REWARD} CREDITS')
                        self.sfx('coins', 0.6)
                        self.mark('bribe', 'PASSED A MINISTRY BRIBE TEST', ok=True)
                    else:
                        self.say('ENTRANT', 'AS YOU WISH, OFFICER...')
                        self.toast('BRIBE REFUSED. THE LINE AND THE MINISTRY APPROVE')
                        self.mark('bribe', 'YOU REFUSED A BRIBE', ok=True)
                else:
                    self.say('YOU', 'TAKE THIS BACK.')
                return
        if TOP_H < y < PANEL_Y and x < BOOTH_W and d.owner == 'entrant' and self.phase == 'wait':
            if self.shut_t > 0.5:
                self.toast('THE SHUTTER IS CLOSED')
            elif d.kind in ('passport', 'gio') and not d.stamps:
                self.toast('STAMP THE PASSPORT BEFORE RETURNING IT')
            else:
                self.docs.remove(d)
                self.sfx('paper_up', 0.8)
                if not any(o.owner == 'entrant' for o in self.docs):
                    self.finalize(self.passport.stamps[-1][2])
                return
        d.x = clamp(d.x, BOOTH_W - 60, VW - 80)
        d.y = clamp(d.y, DESK_Y + 2, VH - 40)
        self.sfx('paper_down', 0.8)

    def news_arrows(self, d):
        """Scroll buttons at the bottom of the newspaper: (lines, rect in screen coords)."""
        return [(-4, (d.x + d.w - 74, d.y + d.h - 32, 30, 24)),
                (4, (d.x + d.w - 38, d.y + d.h - 32, 30, 24))]

    # ------------------------------------------------------------ stamps
    def stamp_bar_rect(self):
        bx = VW - 520 * ease(self.stamp_slide)
        return (bx, DESK_Y + 2, 520, 80)

    def stamp_centers(self):
        bx = self.stamp_bar_rect()[0]
        return {'approve': bx + 150, 'deny': bx + 380}

    def stamp_handles(self):
        out = []
        for kind, sx in self.stamp_centers().items():
            dy = 12 if self.press[kind] > 0 else 0
            out.append((kind, (sx - 62, DESK_Y + 8 + dy, 124, 64)))
        return out

    def footprint(self, kind):
        sx = self.stamp_centers()[kind]
        return (sx - art.STAMP_W / 2, DESK_Y + 88, art.STAMP_W, art.STAMP_H)

    def do_stamp(self, kind):
        self.press[kind] = 0.22
        self.sfx('stamp_' + kind)
        fx, fy, fw, fh = self.footprint(kind)
        cx, cy = fx + fw / 2, fy + fh / 2
        d = self.top_doc(cx, cy)
        if d is not None and d.kind in ('passport', 'gio'):
            lx = clamp(fx - d.x, 0, d.w - art.STAMP_W)
            ly = clamp(fy - d.y, 28, d.h - art.STAMP_H)
            d.stamps.append((lx, ly, kind))

    # ------------------------------------------------------- inspect mode
    def doc_fields(self, d):
        D = d.data
        L = []
        if d.kind == 'passport':
            L = [('nation', D['nation'], (0, 0, 200, 28), 'NATIONALITY'),
                 ('photo', D['face'], (12, 36, 76, 96), 'PASSPORT PHOTO'),
                 ('name', D['name'], (94, 34, 212, 30), 'NAME'),
                 ('dob', D['dob'], (94, 68, 134, 30), 'DATE OF BIRTH'),
                 ('sex', D['sex'], (234, 68, 70, 30), 'SEX'),
                 ('city', (D['city'], D['nation']), (94, 102, 212, 30), 'ISSUING CITY'),
                 ('expiry', D['expiry'], (94, 136, 212, 30), 'EXPIRY DATE'),
                 ('passno', D['passno'], (6, 170, 240, 28), 'PASSPORT NUMBER')]
        elif d.kind == 'idcard':
            L = [('photo', D['face'], (10, 32, 64, 80), 'ID PHOTO'),
                 ('name', D['name'], (80, 28, 206, 30), 'NAME'),
                 ('dob', D['dob'], (80, 62, 140, 30), 'DATE OF BIRTH'),
                 ('height', D['height'], (80, 96, 104, 30), 'HEIGHT'),
                 ('district', D['district'], (186, 92, 100, 32), 'DISTRICT')]
        elif d.kind == 'permit':
            ey = 176 if D['weight'] is not None else 142
            L = [('name', D['name'], (6, 40, 278, 30), 'NAME'),
                 ('passno', D['passno'], (6, 74, 200, 30), 'PASSPORT NUMBER'),
                 ('purpose', D['purpose'], (6, 108, 134, 30), 'PURPOSE'),
                 ('expiry', D['expiry'], (6, ey, 150, 30), 'EXPIRY DATE'),
                 ('seal', ('ADMISSION', D['seal']), (198, 152, 72, 72), 'SEAL')]
            if D['weight'] is not None:
                L.append(('weight', D['weight'], (6, 142, 120, 30), 'WEIGHT'))
        elif d.kind == 'workpass':
            L = [('name', D['name'], (6, 40, 278, 30), 'NAME'),
                 ('expiry', D['expiry'], (6, 108, 150, 30), 'EXPIRY DATE'),
                 ('seal', ('LABOUR', D['seal']), (198, 114, 72, 72), 'SEAL')]
        elif d.kind == 'rulebook':
            if d.page == 1:
                for r, n, x, y, lines, new in self.rb_rule_layout():
                    L.append((r[2] or 'rule', r[3], (x - 4, y - 4, RB_PW - 20, len(lines) * 17 + 6), 'RULE'))
            elif d.page == 2 and d.sub:
                L.append(('districtlist', None, (RB_RX + 10, 60, RB_PW - 20, 6 * 40 + 10), 'VELMORA DISTRICTS'))
            elif d.page == 2:
                for j, n in enumerate(W.NATION_ORDER):
                    L.append(('citylist', n, (RB_RX + 10, 58 + j * 64, RB_PW - 20, 60), n + ' CITIES'))
            elif d.page == 3:
                for k, a in enumerate(('ADMISSION', 'LABOUR')):
                    if a in self.active_seals():
                        L.append(('sealref', a, ((RB_LX, RB_RX)[k] + 10, 60, RB_PW - 20, 200),
                                  W.SEALS[a]['name']))
        s = d.scale
        return [Field(k, v, (d.x + r[0] * s, d.y + r[1] * s, r[2] * s, r[3] * s), lab, d) for k, v, r, lab in L]

    def active_rules(self):
        if self.day >= EPILOGUE_DAY and W.REGIME:              # the epilogue's own orders
            rd = W.rule_day(self.day)
            return ([r for r in W.RULES if r[0] <= rd and not (r[2] == 'ban' and r[3] not in W.bans(self.day))]
                    + W.REGIMES[W.REGIME]['rules'])
        return [r for r in W.RULES if r[0] <= self.day]

    def active_seals(self):
        return [a for a, dmin in (('ADMISSION', 2), ('LABOUR', 3)) if self.day >= dmin]

    def booth_fields(self):
        out = [Field('date', W.DAY_DATES[self.day], DATE_RECT, "TODAY'S DATE")]
        if self.phase == 'wait' and self.shut_t < 0.5:
            t = self.entrant.truth
            top = Ycm(t['height'])
            out.append(Field('face', t['face'], (self.ex - 52, top - 6, 104, 104), 'ENTRANT'))
            out.append(Field('chart', t['height'], CHART_RECT, 'HEIGHT CHART'))
            out.append(Field('scale', t['weight'], SCALE_RECT, 'SCALE'))
        return out

    def field_at(self, x, y):
        for d in reversed(self.docs):
            if d.contains(x, y):
                for f in self.doc_fields(d):
                    if inside(f.rect, x, y):
                        return f
                return None
        for f in self.booth_fields():
            if inside(f.rect, x, y):
                return f
        return None

    def select_field(self, f):
        if self.sel is None:
            self.sel = f
            return
        if self.sel.same(f):
            self.sel = None
            return
        a, b = self.sel, f
        self.sel = None
        self.inspect = False
        self.checked = True
        for fld in (a, b):                       # a comparison is a long, hard look
            if fld.doc is not None and fld.doc.owner == 'entrant':
                self.attn.compared((fld.doc.kind, fld.kind))
        status, topic, msg = W.compare(a, b, self.entrant, self.day)
        self.result = dict(a=a.rect, b=b.rect, status=status, topic=topic, msg=msg, t=3.2)
        self.sfx('mismatch' if status == 'mismatch' else 'match')
        if status == 'mismatch':
            q, ans = W.QA[topic]
            self.say('YOU', q)
            self.say('ENTRANT', ans)
            if topic in W.DETAINABLE and self.day >= 2 and not self.can_detain:
                self.can_detain = True
                self.say('SYS', 'DETAIN IS NOW AVAILABLE [D].')

    # ------------------------------------------------------------ update
    def update(self, dt):
        self.t += dt
        self.flash = max(0.0, self.flash - dt * 1.4)
        self.update_audio()
        if self.state != 'play' or self.paused:
            return
        if self.tut_done and (not self.demo or self.demo_clock):   # day 1: waits for the briefing;
            self.clock += dt                                        # the demo freezes it
        self.maybe_chief_visit()
        self.update_tutor(dt)
        if self.clock >= self.day_len:
            self.clock = self.day_len
            if not self.shift_over:
                self.shift_over = True
                self.sfx('bell', 0.8)
                if self.entrant:
                    self.say('SYS', 'SHIFT OVER. FINISH THIS ENTRANT.')
                else:
                    self.say('SYS', 'SHIFT OVER.')
        self.view.update(dt, self.queue_size())
        self.update_attack(dt)
        self.update_crowd(dt)
        if self.phase == 'enter':
            self.anim += dt / 0.9
            self.ex = -200 + (ENTRANT_CX + 200) * ease(self.anim)
            if self.anim >= 1:
                self.ex = ENTRANT_CX
                self.arrive()
        elif self.phase == 'leave':
            self.anim += dt / 1.0
            self.ex = ENTRANT_CX + (self.leave_to - ENTRANT_CX) * ease(self.anim)
            if self.anim >= 1:
                self.entrant = None
                self.phase = None
        if self.shift_over and self.entrant is None:
            self.end_timer += dt
            if self.end_timer > 1.5:
                self.end_day()
                return
        target = 1.0 if self.stamp_open else 0.0
        self.stamp_slide += clamp(target - self.stamp_slide, -dt * 4, dt * 4)
        self.shut_t += clamp((1.0 if self.shut else 0.0) - self.shut_t, -dt * 2.2, dt * 2.2)
        self.lever_hint = max(0.0, self.lever_hint - dt)
        if self.entrant is not None:
            self.update_face(dt)
            self.changes_open = False
        if not self.changes_open:
            self.changes_t = max(0.0, self.changes_t - dt * 4)
        if self.scan is not None and self.scan['t'] < MC.SCAN_TIME:
            self.scan['t'] += dt
            if self.scan['t'] >= MC.SCAN_TIME and self.phase == 'wait':
                self.scan_done()
        self.track_eyes(dt)
        if self.phase == 'wait' and self.entrant is not None:
            self.wait_t += dt
        DEMO.update(self, dt)
        self.bub_scroll = max(0.0, self.bub_scroll - max(dt * 160, self.bub_scroll * dt * 9))
        for k in self.press:
            self.press[k] = max(0.0, self.press[k] - dt)
        if self.result:
            self.result['t'] -= dt
            if self.result['t'] <= 0:
                self.result = None
        for tt in self.toasts:
            tt['t'] -= dt
        self.toasts = [tt for tt in self.toasts if tt['t'] > 0]
        for m in self.ticker:
            m['t'] -= dt
        self.ticker = [m for m in self.ticker if m['t'] > 0]
        for s in self.slips:
            s['t'] -= dt
        self.slips = [s for s in self.slips if s['t'] > 0]

    # ------------------------------------------------------- day 3 attack
    def update_crowd(self, dt):
        """People low: the line jeers at you, and once a day someone throws a stone."""
        for p in self.rep_pops:
            p['t'] -= dt
        self.rep_pops = [p for p in self.rep_pops if p['t'] > 0]
        if self.rep_level('people') != 'low' or self.shift_over:
            return
        self.crowd_t -= dt
        if self.crowd_t <= 0:
            self.crowd_t = self.rng.uniform(25, 45)
            self.say('CROWD', self.rng.choice(JEERS))
        if self.stone_at is not None and self.clock >= self.stone_at:
            self.stone_at = None
            self.shake = 0.5
            self.sfx('stone_glass' if self.shut_t < 0.5 else 'stone_metal')
            if self.shut_t < 0.5:
                self.st['injury'] += T.STONE_BILL
                self.flash = 0.8
                self.say('SYS', f'A STONE FROM THE CROWD CRACKS YOUR WINDOW. A CUT HAND: {T.STONE_BILL} CREDITS.')
            else:
                self.say('SYS', 'A STONE CLANGS OFF YOUR SHUTTER.')

    def update_attack(self, dt):
        self.shake = max(0.0, self.shake - dt * 1.5)
        if self.attack == 'pending' and self.minutes() >= T.ATTACK_AT and not self.shift_over:
            self.attack = 'running'
            self.view.start_runner()
            self.flash = max(self.flash, 1.3)              # impossible to miss
            self.shake = max(self.shake, 0.25)
            self.sfx('crowd', 1.0)
            self.say('SYS', 'A MAN BREAKS FROM THE LINE AND RUNS AT THE FENCE! THE RIFLE [A]?')
        self.update_rifle(dt)
        if self.attack in ('stopped', 'boom') and not self.shift_over:     # lockdown: the day is over
            self.lockdown_t = getattr(self, 'lockdown_t', 0.0) + dt
            if self.lockdown_t > 6.0 and not self.locked:
                self.locked = True
                self.clock = max(self.clock, self.day_len)
                self.say('SYS', 'THE CHECKPOINT IS LOCKED DOWN. NO ONE ELSE CROSSES TODAY.')
                if self.alarmed:                            # you sided with the Ministry: it pays the day
                    self.st['reward'] += T.LOCKDOWN_PAY
                    self.say('SYS', f'THE MINISTRY PAYS THE LOST HOURS. +{T.LOCKDOWN_PAY} CREDITS.')
                else:                                       # you looked away: the Gate looks after you
                    self.gift_today = True
        r = self.view.runner
        if self.attack == 'running' and r and r['phase'] != 'down' and not self.scope:   # red pulse
            self.flash = max(self.flash, 0.45 + 0.35 * math.sin(self.t * 7))
        for ev in self.view.pop_events():
            if ev == 'shot':                       # a volley: don't stack a dozen shots per second
                if self.t - getattr(self, 'last_shot', -1) > 0.13:
                    self.last_shot = self.t
                    self.sfx('shot', 0.7)
            elif ev == 'down':
                self.attack = 'stopped'
                self.rep('ministry', +2)
                self.st['reward'] += T.ALARM_REWARD
                self.log.append('alarm')
                self.say('GUARD', 'HE IS DOWN. HE WAS CARRYING EXPLOSIVES.' if self.shot_him else
                         'TARGET DOWN. HE WAS CARRYING EXPLOSIVES.')
                self.say('SYS', f'THE MINISTRY REWARDS YOUR VIGILANCE. +{T.ALARM_REWARD} CREDITS.')
                self.mark('attack', 'YOU SHOT THE BOMBER AT THE FENCE' if self.shot_him else
                          'YOUR ALARM STOPPED THE BOMBER')
            elif ev == 'breach':                   # his charge tears the fence open
                self.shake = max(self.shake, 0.6)
                self.flash = max(self.flash, 1.6)
                self.sfx('boom', 0.45)
                self.say('SYS', 'HE BLOWS A HOLE IN THE FENCE AND RUNS FOR THE POST!')
            elif ev == 'boom':
                self.attack = 'boom'
                self.rep('rebels', +2)
                if not self.alarmed:
                    self.rep('ministry', -1)
                self.flash = 2.8                           # the whole screen goes red
                self.shake = 1.5
                self.sfx('boom')
                if self.shut_t < 0.5:
                    self.sfx('glass', 0.9)
                self.say('SYS', 'AN EXPLOSION TEARS THROUGH THE BORDER POST. THE GUARDS ARE DOWN.')
                self.mark('attack', 'THE BORDER POST WAS BOMBED')
                if self.shut_t < 0.5:
                    self.st['injury'] += T.GLASS_BILL
                    self.say('SYS', f'YOUR WINDOW SHATTERS. GLASS IN YOUR ARM. DOCTOR: {T.GLASS_BILL} CREDITS.')
                else:
                    self.say('SYS', 'THE SHUTTER TAKES THE BLAST. YOU ARE UNHURT.')

    # ---------------------------------------------------------- day 3: the rifle
    RIFLE_LEN = 440

    DRAWER_W, DRAWER_H = 630, 100

    def rifle_rect(self):
        """The drawer under the stamp tab, as far as it has been pulled out: (x, y, w, h)."""
        ty = self.stamp_tab_rect()
        out = self.DRAWER_W * ease(min(1.0, self.rifle_t))
        return (VW - out, ty[1] + ty[3] + 12, self.DRAWER_W, self.DRAWER_H)

    def rifle_live(self):
        r = self.view.runner
        return self.attack == 'running' and r is not None and r['phase'] != 'down'

    def take_rifle(self):
        """Pick up the rifle and look down the scope."""
        if self.state != 'play' or self.paused or self.day != 3:
            return
        if not self.rifle_live():
            self.toast('ALL QUIET AT THE FENCE')
            return
        if self.scope is None:
            self.scope = dict(cool=0.0, kick=0.0, bolt=False)
            self.sfx('click', 1.0)
            if not self.alarmed:
                self.alarmed = True                         # the guards open up too - but only you hit
                self.view.sniper = True
                self.view.raise_alarm()
                self.say('YOU', 'I HAVE HIM IN MY SIGHTS.')

    def lower_rifle(self):
        self.scope = None

    def aim_point(self):
        """Where the crosshair is: the mouse plus a slow breathing sway."""
        mx, my = self.mouse
        return (mx + math.sin(self.t * 1.3) * 5 + math.sin(self.t * 3.1) * 1.5,
                my + math.sin(self.t * 1.9) * 4 - 26 * self.scope['kick'])

    def fire_rifle(self):
        sc = self.scope
        if sc['cool'] > 0:
            return
        ax, ay = self.aim_point()
        sc['cool'], sc['kick'], sc['bolt'] = 1.1, 1.0, False
        self.sfx('shot', 1.0)
        self.shake = max(self.shake, 0.35)
        if ay < TOP_H and self.view.rifle_shot(ax / VIEW_S, ay / VIEW_S):
            self.shot_him = True
            self.say('YOU', 'GOT HIM.')

    def update_rifle(self, dt):
        live = self.state == 'play' and self.day == 3 and self.rifle_live()
        self.rifle_t = min(1.0, self.rifle_t + dt * 0.6) if live else max(0.0, self.rifle_t - dt * 0.8)
        if self.scope and not live:                         # he is down, or the post is gone
            self.scope = None
        sc = self.scope
        if sc:
            sc['cool'] = max(0.0, sc['cool'] - dt)
            sc['kick'] = max(0.0, sc['kick'] - dt * 4)
            if sc['cool'] < 0.55 and not sc['bolt'] and sc['cool'] > 0:    # working the bolt
                sc['bolt'] = True
                self.sfx('click', 0.9)
        hide = bool(sc) and not self.paused
        if hide != getattr(self, '_cursor_hidden', False):
            self._cursor_hidden = hide
            try:
                pygame.mouse.set_visible(not hide)
            except pygame.error:
                pass

    # ============================================================== draw
    def draw(self):
        g = self.g
        if self.state == 'title':
            self.draw_title()
        elif self.state == 'intro':
            self.draw_intro()
        elif self.state == 'play':
            self.draw_play()
        elif self.state == 'report':
            self.draw_report()
        elif self.state == 'ledger':
            self.draw_ledger()
        elif self.state == 'night':
            self.draw_night()
        elif self.state == 'over':
            self.draw_over()
        elif self.state == 'end':
            self.draw_end()
        if self.state == 'play':
            self.draw_attack_alert()
        self.draw_demo_card()

    def draw_attack_alert(self):
        """Day 3: while the runner is loose, a pulsing red frame round the border view, a marker
        over him and a banner, so nobody misses it while reading papers on the desk."""
        r = self.view.runner
        if self.rifle_t > 0 and self.scope is None:
            self.draw_rifle()
        if self.attack != 'running' or r is None or r['phase'] == 'down':
            return
        g = self.g
        pulse = 0.5 + 0.5 * math.sin(self.t * 8)
        red = (0.92, 0.10, 0.08)
        g.frame(0, 0, VW, TOP_H, 5, red + (0.55 + 0.45 * pulse,))
        # a bouncing marker over the runner (border view units -> screen)
        x = r['x'] * VIEW_S
        y = (r['y'] - r['lift'] - r['h'] * 1.3) * VIEW_S - 6 - 6 * abs(math.sin(self.t * 6))
        g.polygon([(x - 9, y - 16), (x + 9, y - 16), (x, y)], red)
        g.text('!', x, y - 34, 2, red, 'center')
        if self.scope:
            self.draw_scope()
            return
        # the banner
        msg = ('CLICK TO FIRE.  THE GUARDS KEEP MISSING - IT IS UP TO YOU' if self.scope else
               'TAKE UP THE RIFLE AGAIN [A]' if self.alarmed else
               'A MAN IS RUNNING AT THE FENCE!   TAKE THE RIFLE [A]')
        w = len(msg) * 12 + 40
        g.rect(VW / 2 - w / 2, TOP_H - 50, w, 38, (0.45 + 0.2 * pulse, 0.04, 0.03, 0.92))
        g.frame(VW / 2 - w / 2, TOP_H - 50, w, 38, 2, (1.0, 0.85, 0.75, 0.8))
        g.text(msg, VW / 2, TOP_H - 39, 2, (1.0, 0.95, 0.90), 'center')

    def draw_rifle(self):
        """A drawer pulled out from under the stamp tab, with a scoped bolt-action rifle
        lying in it on green felt, muzzle to the left."""
        g = self.g
        rx, ry, rw, rh = self.rifle_rect()
        hot = inside((rx, ry, rw, rh), *self.mouse) and self.rifle_t > 0.5
        wood_c = (0.42, 0.28, 0.17)
        g.soft_shadow(rx + 6, ry + 10, rw, rh, 16, 0.55)
        g.rect(rx, ry, rw, rh, (0.10, 0.07, 0.05))                          # the drawer box
        g.vgrad(rx + 12, ry + 12, rw - 12, rh - 24, (0.13, 0.24, 0.16), (0.08, 0.16, 0.11))   # felt
        g.vgrad(rx + 12, ry + 12, rw - 12, 8, (0, 0, 0, 0.45), (0, 0, 0, 0))                 # inner shadow
        g.wood(rx, ry, rw, 12, wood_c)                                      # side walls
        g.wood(rx, ry + rh - 12, rw, 12, wood_c)
        g.rect(rx, ry + rh - 12, rw, 2, (1, 1, 1, 0.10))
        g.wood(rx - 6, ry - 6, 20, rh + 12, (0.50, 0.33, 0.20))             # drawer front
        g.frame(rx - 6, ry - 6, 20, rh + 12, 2, (0.20, 0.13, 0.08))
        g.rrect(rx - 14, ry + rh / 2 - 18, 10, 36, 3, (0.78, 0.62, 0.28))   # brass pull
        g.rect(rx - 12, ry + rh / 2 - 16, 3, 32, (0.95, 0.85, 0.55))
        g.rect(VW - 3, ry - 6, 3, rh + 12, (0.05, 0.04, 0.03))              # the slot in the desk edge
        if hot:
            g.frame(rx - 6, ry - 6, rw + 6, rh + 12, 3, (1.0, 0.85, 0.4, 0.8))
        g.push_offset(rx + 30, ry + rh / 2 + 4, 1.3)        # the rifle at 130%, muzzle at the origin
        x0, y = 0, 0
        g.soft_shadow(x0 + 20, y + 10, 420, 14, 8, 0.45)
        steel, steel_hi = (0.15, 0.15, 0.16), (0.36, 0.37, 0.40)
        wood, wood_hi, wood_dk = (0.50, 0.31, 0.16), (0.64, 0.42, 0.22), (0.34, 0.20, 0.10)
        X = lambda v: x0 + v
        g.rect(X(0), y - 3, 160, 6, steel)                                  # barrel
        g.rect(X(0), y - 3, 160, 1.5, steel_hi)
        g.rect(X(4), y - 8, 4, 5, steel)                                    # front sight
        g.polygon([(X(118), y - 6), (X(262), y - 7), (X(262), y + 7), (X(124), y + 5)], wood)   # forend
        g.rect(X(122), y - 6, 140, 2, wood_hi)
        for bx in (128, 190):                                               # barrel bands
            g.rect(X(bx), y - 7, 5, 13, steel)
        g.rect(X(258), y - 8, 72, 14, steel)                                # receiver
        g.rect(X(258), y - 8, 72, 2, steel_hi)
        g.line(X(300), y - 2, X(312), y + 12, 3, steel)                     # bolt handle
        g.circle(X(313), y + 14, 4.5, steel_hi, seg=12)
        g.line(X(296), y + 6, X(304), y + 15, 2, steel)                     # trigger
        g.line(X(288), y + 6, X(296), y + 18, 2, steel)                     # trigger guard
        g.line(X(296), y + 18, X(322), y + 8, 2, steel)
        g.rect(X(262), y - 17, 6, 9, steel)                                 # scope mounts
        g.rect(X(318), y - 17, 6, 9, steel)
        g.rect(X(236), y - 25, 116, 9, (0.10, 0.10, 0.11))                  # scope tube
        g.rect(X(236), y - 25, 116, 2, steel_hi)
        g.polygon([(X(218), y - 30), (X(238), y - 27), (X(238), y - 14), (X(218), y - 11)], (0.10, 0.10, 0.11))
        g.rect(X(216), y - 29, 3, 17, (0.35, 0.55, 0.75))                   # objective lens glint
        g.rect(X(350), y - 28, 12, 15, (0.10, 0.10, 0.11))                  # eyepiece
        g.polygon([(X(326), y - 6), (X(372), y - 4), (X(442), y - 12), (X(442), y + 22),
                   (X(398), y + 18), (X(348), y + 9), (X(326), y + 7)], wood)       # stock
        g.polygon([(X(326), y - 6), (X(372), y - 4), (X(442), y - 12), (X(442), y - 9),
                   (X(372), y - 1), (X(326), y - 3)], wood_hi)
        g.line(X(348), y + 9, X(398), y + 18, 1.5, wood_dk)
        g.rect(X(440), y - 12, 5, 34, (0.12, 0.12, 0.12))                   # butt plate
        label = 'CLICK TO AIM  [A]'
        g.rrect(X(200) - 8, y - 64, len(label) * 9 + 16, 20, 4, (0.45, 0.04, 0.03, 0.9) if hot or
                int(self.t * 3) % 2 == 0 else (0.25, 0.03, 0.02, 0.9))
        g.text(label, X(200), y - 60, 1.5, (1.0, 0.95, 0.9))
        g.pop_offset()

    def draw_scope(self):
        """Looking down the scope: everything dark but a circle round the crosshair."""
        g = self.g
        ax, ay = self.aim_point()
        R = 92
        g.ring(ax, ay, 2400, R, (0.0, 0.0, 0.0, 0.82), seg=64)
        g.ring(ax, ay, R + 1, R - 5, (0.05, 0.05, 0.05, 1.0), seg=64)
        g.ring(ax, ay, R - 5, R - 14, (0.0, 0.0, 0.0, 0.25), seg=64)        # lens edge
        ink = (0.05, 0.05, 0.05, 0.95)
        g.rect(ax - R, ay - 1, R - 8, 2, ink)                               # crosshair, thick outside
        g.rect(ax + 8, ay - 1, R - 8, 2, ink)
        g.rect(ax - 1, ay + 8, 2, R - 8, ink)
        g.rect(ax - 1, ay - R, 2, R - 14, ink)
        g.rect(ax - 8, ay - 0.5, 16, 1, ink)                                # fine centre
        g.rect(ax - 0.5, ay - 8, 1, 16, ink)
        for k in (-3, -2, -1, 1, 2, 3):                                     # range marks
            g.rect(ax + k * 16 - 1, ay + 4, 2, 5, ink)
        g.circle(ax, ay, 1.6, (0.95, 0.15, 0.10), seg=8)
        tip = 'WORKING THE BOLT...' if self.scope['cool'] > 0 else 'CLICK TO FIRE    ESC: LOWER'
        g.text(tip, ax, ay + R + 8, 1.5, (1.0, 0.9, 0.8), 'center')

    def draw_demo_card(self):
        """Demo mode: what to do now and what to tell the audience. In a shift it sits over
        the camp, top-left; between shifts it is a strip along the bottom."""
        c = DEMO.card(self)
        if c is None:
            return
        g = self.g
        head, title, do, say = c[:4]
        foot = c[4] if len(c) > 4 else 'F5: NEXT'
        if self.demo['hidden']:
            g.rect(8, VH - 22, 220, 18, (0.05, 0.05, 0.05, 0.75))
            g.text('DEMO: ' + title[:16] + '  [F7]', 14, VH - 17, 1, AMBER)
            return
        if self.state != 'play':                               # a strip along the bottom
            g.rect(0, VH - 30, VW, 30, (0.04, 0.05, 0.05, 0.92))
            g.rect(0, VH - 30, VW, 2, AMBER)
            g.text(f'{head}  {title}', 14, VH - 20, 1.5, AMBER)
            g.text(' '.join(do), VW - 14, VH - 20, 1.5, LIGHT, 'right')
            return
        do = [p for ln in do for p in wrap(ln, 50)]
        say = [p for ln in say for p in wrap(ln, 62)]
        x, y, w = 8, 34, 470
        h = 44 + 15 * len(do) + (8 + 12 * len(say) if say else 0) + 22
        g.rect(x + 3, y + 3, w, h, (0, 0, 0, 0.35))
        g.rect(x, y, w, h, (0.04, 0.05, 0.05, 0.9))
        g.rect(x, y, 4, h, AMBER)
        g.text(head, x + 14, y + 8, 1, DIM)
        g.text(title, x + 14, y + 20, 2, AMBER)
        yy = y + 44
        for ln in do:
            g.text(ln, x + 14, yy, 1.5, LIGHT)
            yy += 15
        if say:
            yy += 6
            for k, ln in enumerate(say):
                g.text(('SAY: ' if k == 0 else '     ') + ln, x + 14, yy, 1, (0.62, 0.78, 0.68))
                yy += 12
        g.text(foot + '    F6: DECIDE FOR ME    F7: HIDE', x + 14, y + h - 16, 1, AMBER)

    # ---------------------------------------------------------- screens
    def backdrop(self):
        g = self.g
        g.vgrad(0, 0, VW, VH, (0.10, 0.12, 0.12), (0.05, 0.06, 0.06))
        for i in range(0, VW, 64):
            g.rect(i, 0, 1, VH, (1, 1, 1, 0.025))

    def sheet(self, x, y, w, h):
        g = self.g
        g.rect(x + 8, y + 8, w, h, (0, 0, 0, 0.4))
        g.paper(x, y, w, h, (0.91, 0.88, 0.79))
        g.frame(x, y, w, h, 2, (0.55, 0.50, 0.42))

    def draw_title(self):
        g = self.g
        self.backdrop()
        g.text('BORDER DESK', VW / 2, 150, 8, AMBER, 'center')
        g.text('THE VELMORA CHECKPOINT', VW / 2, 240, 3, LIGHT, 'center')
        g.text('THREE DAYS. ONE BOOTH. THE FORGERS ARE LEARNING YOU.', VW / 2, 290, 2, DIM, 'center')
        lines = ['THE JOB',
                 '1. PULL THE LEVER [L], CALL SOMEONE WITH THE SPEAKER [N]',
                 '2. CHECK THEIR PAPERS AGAINST THE RULEBOOK [R]',
                 '3. STAMP [TAB] APPROVE OR DENY, HAND THE PAPERS BACK',
                 '4. FEED YOUR FAMILY WITH WHAT YOU EARN',
                 '',
                 'THE CATCH',
                 'THE FORGERS STUDY YOU. EVERY FORGERY YOU MISS TEACHES',
                 'THEM WHERE YOU ARE WEAK - AND THEY AIM THERE NEXT.',
                 'THE MINISTRY COMPUTER [M] HELPS, UNTIL THEY LEARN TO FOOL IT.',
                 '',
                 'THE CHIEF INSPECTOR EXPLAINS THE REST ON DAY 1.   PAUSE [P]']
        self.sheet(215, 314, 850, 318)
        for i, ln in enumerate(lines):
            head = ln in ('THE JOB', 'THE CATCH')
            g.text(ln, 240, 328 + i * 24 + (8 if i else 0), 2,
                   (0.5, 0.1, 0.1) if head else (0.42, 0.40, 0.36) if i == len(lines) - 1 else INK)
        g.text('START AT DAY', 459, 660, 2, LIGHT)
        for d, (x, y, w, h) in self.day_boxes():
            sel = d == self.pick
            g.rect(x, y, w, h, AMBER if sel else (0.22, 0.24, 0.23))
            g.frame(x, y, w, h, 2, (0.08, 0.08, 0.08))
            g.text(str(d), x + w / 2, y + 10, 3, INK if sel else DIM, 'center')
        g.text('DIFFICULTY [D]', 435, 712, 2, LIGHT)
        for n, (x, y, w, h) in self.diff_boxes():
            sel = n == T.NAME
            g.rect(x, y, w, h, AMBER if sel else (0.22, 0.24, 0.23))
            g.frame(x, y, w, h, 2, (0.08, 0.08, 0.08))
            g.text(n, x + w / 2, y + 13, 2, INK if sel else DIM, 'center')
        if int(self.t * 2) % 2 == 0:
            g.text('PICK A DAY (1-3) AND A DIFFICULTY, THEN PRESS ENTER   -   OR F5 FOR A GUIDED DEMO',
                   VW / 2, 760, 2, AMBER, 'center')
        g.text(f'[C] COLOUR MODE: {COLOUR_MODES[self.g.colour_mode]}     [Z] LARGE TEXT: '
               f"{'ON' if self.g.small_boost > 1 else 'OFF'}     [F3] {AU.MODES[self.audio.mode]}"
               f"     [F4] ADAPTIVE: {'ON' if self.adaptive else 'OFF'}     [F2] PRESENTER (IN A SHIFT)",
               VW / 2, 784, 1, DIM, 'center')
        self.draw_volume()

    def draw_intro(self):
        g = self.g
        self.backdrop()
        d = W.DAY_DATES[self.day]
        # left: the ministry bulletin
        self.sheet(60, 70, 590, 620)
        g.rect(60, 70, 590, 60, (0.20, 0.30, 0.22))
        if self.day == EPILOGUE_DAY:
            g.text('DAY 4 - ' + W.REGIMES[W.REGIME]['title'], 355, 88, 3, LIGHT, 'center')
        else:
            g.text(f'DAY {self.day} OF {TOTAL_DAYS}', 355, 84, 4, LIGHT, 'center')
        g.text(W.fmt_date(d), 355, 150, 3, INK, 'center')
        g.text('MINISTRY BULLETIN', 355, 200, 2, (0.5, 0.1, 0.1), 'center')
        g.rect(90, 224, 530, 2, LABEL)
        bulletin = W.REGIMES[W.REGIME]['bulletin'] if self.day == EPILOGUE_DAY else W.BULLETINS[self.day]
        for i, ln in enumerate(bulletin):
            ln = ln.format(**vars(T))                  # this difficulty's pay, rent and prices
            g.text(ln, 90, 246 + i * 30, 2, INK)
        g.text('FINAL SHIFT: 06:00 - 18:00' if self.day == EPILOGUE_DAY else 'SHIFT: 06:00 - 18:00',
               355, 640, 2, LABEL, 'center')
        # right: home this morning
        self.sheet(680, 70, 540, 620)
        g.text('THIS MORNING AT HOME', 950, 90, 3, INK, 'center')
        g.rect(710, 124, 480, 2, LABEL)
        lines = self.report or ['YOUR FAMILY SEES YOU OFF AT THE DOOR.']
        y = 146
        for ln in lines:
            col = (0.65, 0.12, 0.10) if 'DIED' in ln or 'SICK' in ln else (
                (0.1, 0.4, 0.15) if 'RECOVERED' in ln or 'WARM' in ln or 'PARCEL' in ln else INK)
            for w2 in wrap(ln, 38):
                g.text(w2, 710, y, 2, col)
                y += 22
            y += 6
        y = max(y + 10, 400)
        g.rect(710, y, 480, 2, LABEL)
        for i, m in enumerate(self.family):
            text, key = F.status(m)
            col = {'dead': (0.45, 0.42, 0.40), 'bad': (0.70, 0.12, 0.10), 'warn': (0.65, 0.42, 0.05),
                   'ok': (0.12, 0.45, 0.18)}[key]
            g.text(m['name'], 710, y + 20 + i * 34, 2, INK)
            g.text(text, 1190, y + 20 + i * 34, 2, col, 'right')
        g.text(f'BALANCE: {self.balance} CREDITS', 950, 640, 2, INK, 'center')
        if int(self.t * 2) % 2 == 0:
            g.text('CLICK OR PRESS ENTER TO START SHIFT', VW / 2, 730, 2, AMBER, 'center')

    def draw_report(self):
        """The shift report: a Ministry form with your grade, mistakes, catches, the computer and your eyes."""
        g = self.g
        R = self.report_card
        self.backdrop()
        self.sheet(170, 40, 940, 720)
        g.text(f'SHIFT REPORT - DAY {self.day}', 200, 64, 4, INK)
        g.text('MINISTRY OF ADMISSION - INSPECTOR PERFORMANCE', 200, 108, 1, LABEL)
        g.rect(200, 126, 880, 2, LABEL)
        # the grade, stamped in red
        gc = {'A': (0.10, 0.45, 0.18), 'B': (0.20, 0.45, 0.20), 'C': (0.60, 0.45, 0.05)}.get(R['grade'], (0.70, 0.12, 0.10))
        g.ring(1010, 84, 44, 39, gc + (0.85,), seg=40)
        g.text(R['grade'], 1010, 62, 6, gc, 'center')
        g.text(f"{R['ok']} OF {R['n']} CORRECT  ({int(round(R['acc'] * 100))}%)", 200, 144, 3, INK)
        # every decision as a tick or a cross, in order
        x = 200
        for ok, dec in R['strip']:
            col = (0.12, 0.50, 0.20) if ok else (0.72, 0.12, 0.10)
            g.rrect(x, 186, 24, 24, 4, col)
            g.text({'approve': 'A', 'deny': 'D', 'detain': 'X'}[dec], x + 12, 191, 2, LIGHT, 'center')
            x += 28
            if x > 1060:
                break

        def block(x, y, title, items, col, empty):
            g.text(title, x, y, 2, col)
            g.rect(x, y + 22, 400, 1, LABEL)
            if not items:
                g.text(empty, x, y + 34, 2, LABEL)
                return
            for i, (label, k) in enumerate(items[:6]):
                g.text(label, x, y + 34 + i * 26, 2, INK)
                g.text(f'X{k}', x + 400, y + 34 + i * 26, 2, col, 'right')

        fooled = sorted(R['fooled'].items(), key=lambda kv: -kv[1])
        caught = sorted(R['caught'].items(), key=lambda kv: -kv[1])
        fl = [(FAULT_LABELS.get(k, k.upper()), v) for k, v in fooled]
        if R['refused_good']:
            fl.append(('GOOD PAPERS YOU TURNED AWAY', R['refused_good']))
        block(200, 236, 'WHAT FOOLED YOU', fl, (0.70, 0.12, 0.10), 'NOTHING. WELL DONE.')
        block(680, 236, 'WHAT YOU CAUGHT', [(FAULT_LABELS.get(k, k.upper()), v) for k, v in caught],
              (0.12, 0.45, 0.18), 'NO FORGERIES CAUGHT TODAY.')
        # the Ministry Computer and where you looked
        y = 470
        g.text('THE COMPUTER AND YOUR BLIND SPOTS', 200, y, 2, INK)
        g.rect(200, y + 22, 880, 1, LABEL)
        if R['consulted']:
            lines = [f"COMPUTER: ASKED {R['consulted']}, RIGHT {R['machine_right']}, FOLLOWED {R['followed']}"
                     + (f", LED YOU WRONG {R['misled']}." if R['misled'] else '.')]
        else:
            lines = ['COMPUTER: NEVER ASKED. THE FORGERS STUDIED YOU INSTEAD.']
        if R['aimed']:
            how = [f'{what} {p}/{n}' for n, p, what in
                   ((R['adv'], R['adv_past'], 'FOOL THE COMPUTER'),
                    (R['blind'], R['blind_past'], 'BLIND SPOTS'),
                    (R['hab'], R['hab_past'], 'YOUR HABITS')) if n]
            lines.insert(0, f"FORGERIES AIMED AT YOU: {R['aimed']}, {R['aimed_past']} GOT PAST.")
            lines.insert(1, 'GOT PAST / SENT: ' + ', '.join(how) + '.')
        if R['spots']:
            lines.append('YOU MISSED: ' + ', '.join(f'{lab} ({m} OF {t})' for lab, m, t in R['spots'][:2]))
        if R['unchecked']:
            lines.append(f"WAVED THROUGH WITHOUT A CLOSE LOOK: {R['unchecked']}.")
        yy = y + 36
        for part in [p for ln in lines for p in wrap(ln, 72)][:7]:
            g.text(part, 200, yy, 2, (0.22, 0.20, 0.18))
            yy += 23
        # what the director has learned
        if R['hardest']:
            g.text('TRAIN ON: ' + ', '.join(FAULT_LABELS.get(k, k.upper()) for k in R['hardest']),
                   200, 680, 2, (0.45, 0.10, 0.10))
        dr = self.director
        if dr.enabled:
            g.text(f'RATING {dr.r:.0f} ({dr.r - dr.day_start:+.0f})  {dr.band()}', 940, 102, 2, LABEL, 'right')
        if int(self.t * 2) % 2 == 0:
            g.text('CLICK OR PRESS ENTER FOR THE EVENING', VW / 2, 722, 2, (0.45, 0.10, 0.10), 'center')

    def draw_ledger(self):
        """Evening: the shift's pay on the left, the family and tonight's purchases on the right."""
        g = self.g
        L = self.ledger
        self.backdrop()
        # ---- left: the shift
        self.sheet(60, 60, 560, 680)
        g.text(f'END OF DAY {self.day}', 340, 86, 4, INK, 'center')
        g.rect(100, 136, 480, 2, LABEL)
        rows = [('ENTRANTS PROCESSED', str(L['processed'])),
                ('CORRECT DECISIONS', str(L['correct'])),
                ('CITATIONS', str(L['citations'])),
                ('', ''),
                ('PREVIOUS BALANCE', str(L['before'])),
                (f'SALARY ({L["correct"]} X {T.PAY})', f'+{L["salary"]}'),
                ('DETENTION BONUS', f'+{L["bonus"]}'),
                (f'PENALTIES ({T.FREE_CITATIONS} FREE)', f'-{L["penalty"]}'),
                ('RENT (REQUIRED)', f'-{T.RENT}')]
        extra = [('BRIBES TAKEN', f'+{L["bribes"]}', L['bribes']),
                 ('MINISTRY REWARD', f'+{L["reward"]}', L['reward']),
                 ('COMMENDATION', f'+{L["commend"]}', L['commend']),
                 ('AUDIT FINES', f'-{L["audit"]}', L['audit']),
                 ('BRIBE STING FINE', f'-{L["sting"]}', L['sting']),
                 ('DOCTOR (BROKEN GLASS)', f'-{L["injury"]}', L['injury']),
                 ('RENT INCREASE', f'-{L["fee"]}', L['fee'])]
        rows += [(a, b) for a, b, v in extra if v]
        for i, (a, b) in enumerate(rows):
            y = 160 + i * 34
            g.text(a, 100, y, 2, INK)
            g.text(b, 580, y, 2, INK, 'right')
        y = 160 + len(rows) * 34
        g.rect(100, y, 480, 2, LABEL)
        after = L['after']
        g.text('AFTER RENT', 100, y + 16, 3, INK)
        g.text(str(after), 580, y + 16, 3, (0.6, 0.1, 0.1) if after < 0 else (0.1, 0.4, 0.15), 'right')
        if after < 0:
            g.text_lines(['YOU CANNOT PAY THE RENT.', 'THE FAMILY WILL BE EVICTED.'], 100, y + 70, 2,
                         (0.6, 0.1, 0.1), gap=8)
        elif self.audit_note:
            g.text(self.audit_note, 100, y + 62, 1, (0.5, 0.1, 0.1) if L['audit'] else (0.1, 0.4, 0.15))
        dr = self.director
        if dr.enabled:
            delta = dr.r - dr.day_start
            g.rect(100, 690, 480, 1, LABEL)
            g.text(f'RATING {dr.r:.0f} ({delta:+.0f} TODAY)', 100, 702, 2, INK)
            g.text(dr.band(), 580, 702, 2, LABEL, 'right')
        # ---- right: home
        self.sheet(660, 60, 560, 680)
        g.text('HOME', 940, 86, 4, INK, 'center')
        g.rect(700, 136, 480, 2, LABEL)
        cols = {'dead': (0.45, 0.42, 0.40), 'bad': (0.70, 0.12, 0.10), 'warn': (0.65, 0.42, 0.05),
                'ok': (0.12, 0.45, 0.18)}
        for i, m in enumerate(self.family):
            y = 160 + i * 52
            text, key = F.status(m)
            g.rect(700, y, 12, 30, cols[key])
            g.text(m['name'], 724, y, 2, INK if m['alive'] else cols['dead'])
            g.text(text, 724, y + 18, 1, cols[key])
            if m['alive']:
                for j, (w, v) in enumerate((('HUNGER', m['hunger']), ('COLD', m['cold']))):
                    g.text(w, 1000, y + 2 + j * 16, 1, LABEL)
                    for k in range(m['limit']):
                        g.rect(1060 + k * 18, y + 1 + j * 16, 14, 10,
                               cols['bad'] if k < v else (0.80, 0.77, 0.68))
        ev = self.event
        g.rect(700, 312, 480, 30, (0.30, 0.25, 0.20, 0.10))
        g.text(ev['text'], 708, 316, 1, (0.35, 0.22, 0.12))
        if ev.get('miss'):
            who = ', '.join(ev['miss'])
            g.text(f'WITHOUT IT: {who} WILL SUFFER TONIGHT (+1 COLD).', 708, 330, 1, (0.6, 0.1, 0.1))
        elif ev.get('gift'):
            who = 'NO ONE' if len(ev['gift']) == 3 else ' AND '.join(ev['gift'])
            g.text(f'{who} WILL GO HUNGRY TONIGHT.' if who == 'NO ONE' else f'{who} WILL NOT GO HUNGRY TONIGHT.',
                   708, 330, 1, (0.1, 0.4, 0.15))
        g.text('TONIGHT', 700, 360, 2, (0.5, 0.1, 0.1))
        g.text('[F] FOOD  [H] HEAT  [M] MEDICINE  [E] EXTRA', 1180, 364, 1, LABEL, 'right')
        for key, label, cost, (x, y, w, h), on in self.evening_items():
            afford = on or self.money_left() >= cost
            hot = inside((x, y, w, h), *self.mouse)
            g.rect(x, y, w, h, (0.80, 0.86, 0.72) if on else ((0.86, 0.83, 0.74) if hot else (0.88, 0.85, 0.77)))
            g.frame(x, y, w, h, 2, (0.55, 0.50, 0.42))
            g.frame(x + 10, y + 10, 20, 20, 2, INK)
            if on:
                g.line(x + 13, y + 20, x + 19, y + 27, 3, (0.1, 0.4, 0.15))
                g.line(x + 19, y + 27, x + 29, y + 11, 3, (0.1, 0.4, 0.15))
            g.text(label, x + 44, y + 13, 2, INK if afford else (0.55, 0.52, 0.46))
            g.text(f'-{cost}' if cost else 'FREE', x + w - 14, y + 13, 2, INK if afford else (0.55, 0.52, 0.46), 'right')
        left = self.money_left()
        g.rect(700, 652, 480, 2, LABEL)
        g.text('LEFT FOR TOMORROW', 700, 664, 2, INK)
        g.text(str(left), 1180, 662, 3, (0.6, 0.1, 0.1) if left < 0 else (0.1, 0.4, 0.15), 'right')
        if self.evening_msg:
            g.text(self.evening_msg, 940, 632, 2, (0.6, 0.1, 0.1), 'center')
        x, y, w, h = self.sleep_rect()
        hot = inside((x, y, w, h), *self.mouse)
        g.rect(x, y, w, h, (0.30, 0.22, 0.40) if hot else (0.22, 0.18, 0.30))
        g.frame(x, y, w, h, 2, (0.08, 0.08, 0.08))
        g.text('GO TO SLEEP [ENTER]', x + w / 2, y + 12, 2, LIGHT, 'center')

    def draw_night(self):
        g = self.g
        self.backdrop()
        g.rect(0, 0, VW, VH, (0.02, 0.02, 0.06, 0.6))
        g.text(f'NIGHT {self.day}', VW / 2, 120, 5, (0.75, 0.78, 0.95), 'center')
        bought = [n for n, on in (('FOOD', self.buy['food']), ('HEATING', self.buy['heat'])) if on]
        bought += ['MEDICINE'] * len(self.buy['meds'])
        g.text('YOU PAID FOR: ' + (', '.join(bought) if bought else 'NOTHING BUT RENT'),
               VW / 2, 200, 2, DIM, 'center')
        for i, ln in enumerate(self.report):
            col = (0.95, 0.40, 0.35) if 'DIED' in ln or 'SICK' in ln else (
                (0.55, 0.90, 0.60) if 'RECOVERED' in ln or 'WARM' in ln else LIGHT)
            g.text(ln, VW / 2, 270 + i * 36, 2, col, 'center')
        alive = len(F.alive(self.family))
        g.text(f'{alive} OF {len(self.family)} STILL LIVING.   BALANCE: {self.balance} CREDITS',
               VW / 2, 560, 2, AMBER, 'center')
        if int(self.t * 2) % 2 == 0:
            nxt = ('SEE HOW IT ENDED' if self.day >= EPILOGUE_DAY else
                   'THE MORNING AFTER - DAY 4' if self.day == TOTAL_DAYS else f'GO TO WORK - DAY {self.day + 1}')
            g.text(f'CLICK OR PRESS ENTER: {nxt}', VW / 2, 660, 2, LABEL, 'center')

    def draw_over(self):
        g = self.g
        self.backdrop()
        if self.lose_reason == 'family':
            g.text('ALONE', VW / 2, 200, 8, (0.85, 0.25, 0.2), 'center')
            lines = [f'NIGHT {self.day}: THE LAST OF YOUR FAMILY IS GONE.',
                     *self.report,
                     'THERE IS NO ONE LEFT TO WORK FOR.']
        else:
            g.text('EVICTED', VW / 2, 200, 8, (0.85, 0.25, 0.2), 'center')
            lines = [f'DAY {self.day}: YOU COULD NOT PAY THE RENT ({self.balance} CREDITS).',
                     'THE FAMILY IS ON THE STREET, AND THE MINISTRY',
                     'HAS NO USE FOR AN INSPECTOR IN DEBT.']
        for i, ln in enumerate(lines):
            g.text(ln, VW / 2, 330 + i * 32, 2, LIGHT, 'center')
        g.text('R - TRY AGAIN      ESC - QUIT', VW / 2, 330 + len(lines) * 32 + 60, 2, AMBER, 'center')

    def end_tab_label(self):
        return END_PAGES[(self.end_page + 1) % len(END_PAGES)] + ' [T]'

    def draw_end(self):
        g = self.g
        if self.end_page:
            (self.draw_timeline, self.draw_machine_page, self.draw_eyes_page)[self.end_page - 1]()
            self.draw_end_tab(self.end_tab_label())
            return
        self.backdrop()
        title, col, text = ENDINGS[self.ending or 'grey']
        if self.final_choice and self.final_choice[1] == 'escape':   # you took the way out
            title, col, text = 'GONE BY MORNING', (0.65, 0.80, 0.95), ''
        g.text(title, VW / 2, 40, 6, col, 'center')
        lines = wrap(text, 88) if text else []
        if self.final_choice and W.REGIME:              # the last choice of the final day
            lines += wrap(STORY.FINAL[W.REGIME]['outcomes'][self.final_choice[0]][1], 88)
        for i, ln in enumerate(lines[:4]):
            g.text(ln, VW / 2, 104 + i * 23, 2, AMBER if i >= len(wrap(text, 88) if text else []) else LIGHT, 'center')
        self.sheet(300, 200, 680, 430)
        g.text('DAY   PROCESSED  CORRECT  CITATIONS   NET', 370, 230, 2, LABEL)
        tp = tc = 0
        for i, h in enumerate(self.history):
            tp += h['processed']
            tc += h['correct']
            g.text(f"{h['day']:>3}   {h['processed']:>9}  {h['correct']:>7}  {h['citations']:>9}  {h['net']:>+4d}",
                   370, 270 + i * 34, 2, INK)
        acc = int(100 * tc / tp) if tp else 0
        g.rect(370, 390, 540, 2, LABEL)
        g.text(f'ACCURACY: {acc}%', 640, 420, 3, INK, 'center')
        g.text(f'FINAL BALANCE: {self.balance} CREDITS', 640, 470, 3, INK, 'center')
        if self.director.enabled:                  # the adaptive Elo rating
            rating = f'{self.director.band()} - RATING {self.director.r:.0f}'
        else:
            rating = ('EXEMPLARY INSPECTOR' if acc >= 90 else 'RELIABLE INSPECTOR' if acc >= 75
                      else 'ADEQUATE INSPECTOR' if acc >= 55 else 'UNDER REVIEW')
        g.text(rating, 640, 530, 3 if len(rating) <= 30 else 2, (0.5, 0.1, 0.1), 'center')
        alive = [m['name'] for m in F.alive(self.family)]
        dead = [m['name'] for m in self.family if not m['alive']]
        fam = 'YOUR WHOLE FAMILY SURVIVED.' if not dead else (
            'SURVIVED: ' + ', '.join(alive) + '.   LOST: ' + ', '.join(dead) + '.' if alive
            else 'YOUR WHOLE FAMILY WAS LOST.')
        g.text(fam, 640, 580, 2, (0.12, 0.40, 0.18) if not dead else (0.55, 0.12, 0.10), 'center')
        self.draw_meters(VW / 2 - 200, 646, gap=140)
        pe = self.rep_level('people')
        if pe:
            g.text(EPILOGUE[pe], VW / 2, 688, 2, LIGHT, 'center')
        if self.gio_met:
            g.text(GIO.EPILOGUE[self.georgio], VW / 2, 714, 2, (0.85, 0.80, 0.65), 'center')
        if self.mirko_seen:
            caught = sum(1 for v in self.mirko_seen.values() if v)
            n = len(self.mirko_seen)
            g.text(f'MIRKO THE SMUGGLER: CAUGHT {caught} OF {n} TIMES. '
                   + ('HE STILL SENDS YOU A POSTCARD EVERY NEW YEAR.' if caught == n else
                      'HE RUNS A NICE SHOP IN THE CAPITAL NOW.' if caught == 0 else 'HE IS STILL OUT THERE.'),
                   VW / 2, 736, 1.5, (0.75, 0.80, 0.85), 'center')
        if not self.demo:                                   # the demo's footer says it instead
            g.text('R - PLAY AGAIN      T - NEXT PAGE (TIMELINE, COMPUTER, BLIND SPOTS)      ESC - QUIT', VW / 2, 760, 2, AMBER, 'center')
        self.draw_end_tab(self.end_tab_label())

    def draw_presenter(self):
        g = self.g
        x, y, w = VW - 420, 300, 400
        h = 64 + len(PRESENTER) * 30
        g.rect(x + 4, y + 4, w, h, (0, 0, 0, 0.5))
        g.rect(x, y, w, h, (0.08, 0.09, 0.10, 0.96))
        g.frame(x, y, w, h, 2, AMBER)
        g.text('PRESENTER MENU [F2]', x + 16, y + 14, 2, AMBER)
        for i, (_, label) in enumerate(PRESENTER):
            yy = y + 48 + i * 30
            g.rect(x + 16, yy - 3, 26, 22, (0.25, 0.22, 0.15))
            g.text(str((i + 1) % 10), x + 29, yy + 1, 2, AMBER, 'center')
            g.text(label, x + 54, yy + 1, 2, LIGHT)

    def draw_end_tab(self, label):
        g = self.g
        x, y, w, h = END_TAB
        hot = inside(END_TAB, *self.mouse)
        g.rect(x, y, w, h, AMBER if hot else (0.22, 0.24, 0.23))
        g.frame(x, y, w, h, 2, (0.08, 0.08, 0.08))
        g.text(label, x + w / 2, y + 10, 2, INK if hot else LIGHT, 'center')

    def draw_timeline(self):
        """End screen, page 2: the three meters over every decision and event of the run,
        decision markers (hover for details), and what the forgers' network learned."""
        g = self.g
        self.backdrop()
        g.text('YOUR SERVICE, MOMENT BY MOMENT', 40, 24, 4, AMBER)
        X0, Y0, CW, CH = 96, 100, 1090, 300
        g.rect(X0 - 12, Y0 - 12, CW + 24, CH + 24, (0.07, 0.08, 0.08))
        tl = self.timeline
        n = max(1, len(tl))

        def px(i):
            return X0 + CW * (i + 1) / (n + 1)

        def py(v):
            return Y0 + CH / 2 - v / 5 * CH / 2

        for v in (-5, T.REP_LOW, 0, T.REP_HIGH, 5):
            g.rect(X0, py(v), CW, 1, (1, 1, 1, 0.28 if v == 0 else 0.09))
            g.text(f'{v:+d}', X0 - 16, py(v) - 3, 1, DIM, 'right')
        prev = None
        for i, e in enumerate(tl):                               # day dividers
            if e['day'] != prev:
                x = (px(i - 1) + px(i)) / 2 if i else X0
                g.rect(x, Y0, 1, CH, (1, 1, 1, 0.25))
                g.text(f"DAY {e['day']}", x + 6, Y0 + 6, 2, DIM)
                prev = e['day']
        for k, (meter, label) in enumerate(REP_METERS):          # the three meters
            col = METER_COLS[meter]
            pts = [(X0, py(0))] + [(px(i), py(e['m'][meter])) for i, e in enumerate(tl)]
            for (a, b), (c, d) in zip(pts, pts[1:]):
                g.line(a, b, c, d, 2.5, col)
            for x, y in pts[1:]:
                g.circle(x, y, 2.6, col, seg=8)
            g.rect(X0 + CW - 330 + k * 112, Y0 - 32, 14, 4, col)
            g.text(label, X0 + CW - 310 + k * 112, Y0 - 36, 1, col)
        # markers under the chart: decisions (green right / red wrong, ringed = detained) and events
        MY = Y0 + CH + 30
        hover = None
        for i, e in enumerate(tl):
            x = px(i)
            if e['kind'] in ('approve', 'deny', 'detain'):
                g.rect(x - 4, MY - 4, 8, 8, (0.35, 0.80, 0.40) if e['ok'] else (0.95, 0.35, 0.30))
                if e['kind'] == 'detain':
                    g.frame(x - 7, MY - 7, 14, 14, 1.5, LIGHT)
            else:
                g.rect(x - 7, MY + 12, 14, 16, (0.30, 0.26, 0.16))
                g.text(TL_LETTERS.get(e['kind'], '?'), x, MY + 16, 1, AMBER, 'center')
            mx, my = self.mouse
            if abs(mx - x) <= max(4, CW / (n + 1) / 2) and Y0 <= my <= MY + 30:
                hover = (x, e)
        g.text('GREEN/RED: RIGHT/WRONG CALL   RINGED: DETAINED   G GEORGIO   B BRIBE   '
               'R REBELS   X ATTACK   A AUDIT   H HOME   M FOOLED THE COMPUTER   E BLIND SPOT   S MIRKO / RELATIVE   F FINAL',
               X0, MY + 40, 1, DIM)
        if hover:
            x, e = hover
            g.rect(x, Y0, 1, CH + 40, (1, 1, 1, 0.5))
            lines = [e['label'], f"DAY {e['day']}  {e['minute'] // 60:02d}:{e['minute'] % 60:02d}",
                     '   '.join(f"{lab} {e['m'][m]:+.1f}" for m, lab in REP_METERS)]
            w = max(g.text_width(ln, 2) for ln in lines) + 24
            bx = min(max(x - w / 2, 10), VW - w - 10)
            g.rect(bx, Y0 + 10, w, 82, (0.05, 0.05, 0.05, 0.92))
            g.frame(bx, Y0 + 10, w, 82, 1, AMBER)
            for j, ln in enumerate(lines):
                g.text(ln, bx + 12, Y0 + 20 + j * 24, 2, LIGHT if j else AMBER)
        self.draw_brain_panel(60, 500)

    def draw_brain_panel(self, x, y):
        """What the forgers' neural network learned about you, and a picture of the network."""
        g = self.g
        b = self.brain
        self.sheet(x, y, 1160, 260)
        g.text('THE FORGERS LEARNED', x + 24, y + 18, 3, (0.5, 0.1, 0.1))
        top, (blind, seen) = b.report()
        rows = [f'YOU WAVED {blind} OF {seen} PEOPLE THROUGH WITHOUT A CHECK.',
                'A NEURAL NETWORK STUDIED EVERY CALL YOU MADE, THEN',
                f'SENT {b.sent} FORGERS DRESSED AS THE PEOPLE YOU TRUST.',
                f'{b.fooled} OF THEM GOT PAST YOU.']
        for i, ln in enumerate(rows):
            g.text(ln, x + 24, y + 56 + i * 22, 2, INK)
        if top:
            g.text('YOU TRUSTED MOST:', x + 24, y + 152, 2, (0.5, 0.1, 0.1))
            for i, (lab, lift) in enumerate(top):
                yy = y + 176 + i * 24
                g.text(lab, x + 24, yy, 2, INK)
                g.rect(x + 340, yy - 1, min(330, lift * 700), 16, (0.65, 0.20, 0.15))
                g.text(f'+{int(lift * 100)}%', x + 350 + min(330, lift * 700), yy, 2, LABEL)
        else:
            g.text('NO CLEAR PATTERN YET - THE FORGERS COULD NOT READ YOU.', x + 24, y + 150, 2, LABEL)
        # the network itself: inputs -> hidden -> output, edges coloured by weight
        nx = [x + 820, x + 960, x + 1110]
        n_in, n_h = b.W1.shape
        yi = [y + 34 + i * (200 / (n_in - 1)) for i in range(n_in)]
        yh = [y + 54 + i * (160 / (n_h - 1)) for i in range(n_h)]
        yo = y + 134
        wmax = max(1e-6, float(abs(b.W1).max()), float(abs(b.W2).max()))
        for i in range(n_in):
            for j in range(n_h):
                w = float(b.W1[i, j]) / wmax
                g.line(nx[0], yi[i], nx[1], yh[j], 1.2,
                       ((0.15, 0.55, 0.20) if w > 0 else (0.70, 0.15, 0.12)) + (0.08 + 0.6 * abs(w),))
        for j in range(n_h):
            w = float(b.W2[j]) / wmax
            g.line(nx[1], yh[j], nx[2], yo, 2.0,
                   ((0.15, 0.55, 0.20) if w > 0 else (0.70, 0.15, 0.12)) + (0.2 + 0.7 * abs(w),))
        for yy in yi:
            g.circle(nx[0], yy, 3.5, INK, seg=10)
        for yy in yh:
            g.circle(nx[1], yy, 5, INK, seg=12)
        g.circle(nx[2], yo, 8, (0.5, 0.1, 0.1), seg=16)
        g.text('TRAITS', nx[0], y + 240, 1, LABEL, 'center')
        g.text('HIDDEN', nx[1], y + 240, 1, LABEL, 'center')
        g.text('TRUST?', nx[2], y + 152, 1, LABEL, 'center')

    # ---------------------------------------------------- end pages: the machines
    def draw_chart(self, x, y, w, h, series, days):
        """Line chart 0..1 of several (values, colour, label) series over the run's entrants."""
        g = self.g
        g.rect(x, y, w, h, (0.07, 0.08, 0.08))
        for v in (0.0, 0.5, 1.0):
            g.rect(x, y + h - v * h, w, 1, (1, 1, 1, 0.25 if v == 0.5 else 0.10))
            g.text(f'{int(v * 100)}%', x - 6, y + h - v * h - 3, 1, DIM, 'right')
        n = max(2, max((len(v) for v, _, _ in series), default=2))
        prev = None
        for i, d in enumerate(days):                                  # day dividers
            if d != prev:
                dx = x + w * i / (n - 1)
                g.rect(dx, y, 1, h, (1, 1, 1, 0.18))
                g.text(f'DAY {d}', dx + 4, y + 4, 1, DIM)
                prev = d
        for k, (vals, col, label) in enumerate(series):
            pts = [(x + w * i / (n - 1), y + h - v * h) for i, v in enumerate(vals)]
            for (a, b), (c, e) in zip(pts, pts[1:]):
                g.line(a, b, c, e, 2.5, col)
            g.rect(x + 10 + k * 190, y + h + 12, 14, 4, col)
            g.text(label, x + 30 + k * 190, y + h + 8, 1, col)

    def draw_machine_page(self):
        """End screen: what the Ministry Computer did, what it weighs, and what fooled it."""
        g = self.g
        c = self.computer
        S = c.stats()
        self.backdrop()
        g.text('THE MINISTRY COMPUTER', 40, 24, 4, AMBER)
        g.text('A NEURAL NETWORK: 21 MACHINE READINGS -> 16 HIDDEN UNITS -> P(BAD PAPERS). IT KEPT LEARNING '
               'FROM THE MINISTRY\'S RECORDS ALL RUN.', 40, 66, 1, DIM)
        # left: the numbers
        self.sheet(40, 96, 560, 330)
        pct = (lambda a, b: f'{int(round(100 * a / b))}%' if b else '--')
        rows = [('PAPERS IT JUDGED', str(S['n'])), ('IT WAS RIGHT', f"{S['right']}  ({pct(S['right'], S['n'])})"),
                ('YOU ASKED IT', str(S['consulted'])), ('YOU FOLLOWED IT', str(S['followed'])),
                ('IT LED YOU WRONG', str(S['misled'])), ('', ''),
                ('FORGERIES BUILT AGAINST IT', str(S['adv'])),
                ('... THAT FOOLED THE COMPUTER', str(S['adv_fooled_machine'])),
                ('... THAT GOT PAST YOU', str(S['adv_fooled_you'])),
                ('HOW MUCH YOU LEANED ON IT', f'{int(round(c.reliance * 100))}%')]
        for i, (a, b) in enumerate(rows):
            g.text(a, 64, 116 + i * 29, 2, INK)
            g.text(b, 576, 116 + i * 29, 2, (0.5, 0.1, 0.1) if 'WRONG' in a or 'PAST' in a else INK, 'right')
        # right: accuracy and your reliance over the run
        g.text('ITS ACCURACY (LAST 12) AND YOUR RELIANCE', 660, 100, 2, LIGHT)
        days = [x['day'] for x in c.log]
        self.draw_chart(680, 130, 560, 250, [(c.acc_curve, (0.45, 0.95, 0.50), 'COMPUTER ACCURACY'),
                                             (c.rel_curve, (0.95, 0.45, 0.35), 'YOUR RELIANCE')], days)
        # bottom left: what the network weighs (saliency), forgers' targets in red
        self.sheet(40, 446, 760, 324)
        g.text('WHAT THE MACHINE WEIGHS', 60, 462, 2, (0.5, 0.1, 0.1))
        g.text('MEAN |GRADIENT| OF ITS VERDICT FOR EACH READING. RED: WHERE FORGERIES FOOLED IT.',
               60, 484, 1, LABEL)
        sal = c.saliency()
        hit = {MC.FAULT_FEATURE.get(x['fault']) for x in c.fooled_by(99)}
        for i, (key, lab) in enumerate(MC.FEATURES):
            col_x = 60 + (i // 11) * 370
            yy = 504 + (i % 11) * 23
            red = key in hit
            g.text(lab, col_x, yy, 1, (0.6, 0.1, 0.1) if red else INK)
            g.rect(col_x + 150, yy - 1, 190, 10, (0.80, 0.77, 0.68))
            g.rect(col_x + 150, yy - 1, 190 * float(sal[i]), 10, (0.70, 0.15, 0.12) if red else (0.25, 0.35, 0.28))
        # bottom right: the forgeries that fooled it
        self.sheet(830, 446, 410, 324)
        g.text('FORGERIES IT CALLED GOOD', 850, 462, 2, (0.5, 0.1, 0.1))
        fb = c.fooled_by(6)
        if not fb:
            g.text('NONE. NOT YET.', 850, 500, 2, LABEL)
        for i, x in enumerate(fb):
            yy = 494 + i * 44
            g.text(f"DAY {x['day']}  " + FAULT_LABELS.get(x['fault'] or 'banned', '?'), 850, yy, 2, INK)
            g.text(f"SAID APPROVE ({int(round((1 - x['p']) * 100))}%)   YOU: {x['decision'].upper()}"
                   + ('   BUILT TO FOOL IT' if x['adv'] else ''), 850, yy + 20, 1,
                   (0.6, 0.1, 0.1) if x['decision'] == 'approve' else LABEL)

    def sample_docs(self):
        """One of each document, filled in, for the attention heat map (made once)."""
        if getattr(self, '_samples', None) is None:
            r = random.Random(5)
            saved = W.DIRECTOR, W.REGIME
            W.DIRECTOR, W.REGIME = None, None
            want, found = {'idcard', 'permit', 'workpass'}, {}
            try:
                for _ in range(2000):
                    e = W.make_entrant(3, r)
                    if e.valid:
                        for k, v in e.docs.items():
                            found.setdefault(k, v)
                    if want <= set(found) and 'passport' in found:
                        break
            finally:
                W.DIRECTOR, W.REGIME = saved
            kinds = ('passport', 'idcard', 'permit', 'workpass')
            docs = [DeskDoc(k, found[k], 0, 100, 'sample') for k in kinds]
            sc = min(0.85, (VW - 80 - 3 * 24) / sum(d.lw for d in docs))
            x = (VW - sc * sum(d.lw for d in docs) - 3 * 24) / 2
            for d in docs:
                d.scale = sc
                d.x = x
                d.w, d.h = d.lw * sc, d.lh * sc
                x += d.w + 24
            self._samples = docs
        return self._samples

    def draw_eyes_page(self):
        """End screen: every document as a map of where forgeries got past you, the fields
        the forgers learned to aim at, and the people they slip through with."""
        g = self.g
        A = self.attn
        self.backdrop()
        g.text('WHERE FORGERIES GET PAST YOU', 40, 24, 4, AMBER)
        g.text('EVERY FORGERY HIDES IN ONE FIELD. A NETWORK LEARNED WHICH FIELDS YOU MISS, AND FOR WHOM - '
               'AND THE FORGERS AIMED THEIR WORK THERE.', 40, 66, 1, DIM)
        for d in self.sample_docs():
            self.draw_doc(d)
            g.rect(d.x, d.y, d.w, d.h, (0.05, 0.05, 0.08, 0.45))            # dim the paper
            for f in self.doc_fields(d):
                key = (d.kind, f.kind)
                if key not in AT.INDEX:
                    continue
                x, y, w, h = f.rect
                r = A.rate(key)
                if r is None:                                           # no forgery came this way
                    g.frame(x, y, w, h, 1, (0.6, 0.6, 0.6, 0.5))
                    continue
                missed, judged = r
                k = missed / judged
                col = (0.30 + 0.65 * k, 0.85 - 0.6 * k, 0.20)
                g.rect(x, y, w, h, col + (0.42,))
                g.frame(x, y, w, h, 2, col + (0.95,))
                tag = f'{missed}/{judged}'
                tw = g.text_width(tag, 1) + 6
                g.rect(x + 2, y + 2, tw, 11, (0.05, 0.05, 0.05, 0.8))
                g.text(tag, x + 5, y + 4, 1, col)
                lr = A.look_rate(key)
                if lr is not None:                                      # the pointer, when it counts
                    eye = f'SEEN {int(round(lr * 100))}%'
                    ew = g.text_width(eye, 1) + 6
                    g.rect(x + w - ew - 2, y + h - 13, ew, 11, (0.05, 0.05, 0.05, 0.7))
                    g.text(eye, x + w - ew + 1, y + h - 11, 1, LIGHT)
                if A.planted[AT.INDEX[key]]:                            # the forgers aimed here
                    g.circle(x + w - 4, y + 4, 8, (0.85, 0.10, 0.08), seg=16)
                    g.text(str(int(A.planted[AT.INDEX[key]])), x + w - 4, y + 1, 1, LIGHT, 'center')
            g.text(W.DOC_NAMES[d.kind], d.x, d.y + d.h + 8, 2, LIGHT)
        g.text('TAG: FORGERIES THAT GOT PAST YOU / FORGERIES YOU JUDGED   RED DOT: FORGERIES AIMED THERE   '
               'GREY: NONE CAME THIS WAY', VW / 2, 338, 1, DIM, 'center')
        self.sheet(60, 360, 1160, 400)
        g.text('YOUR BLIND SPOTS', 84, 378, 3, (0.5, 0.1, 0.1))
        spots = A.blind_spots(6)
        if not spots:
            g.text('NONE. NO FORGERY GOT PAST YOU' if A.n() else 'NO FORGERIES JUDGED YET.', 84, 420, 2, LABEL)
        for i, (lab, m, t) in enumerate(spots):
            yy = 418 + i * 30
            g.text(lab, 84, yy, 2, INK)
            g.rect(360, yy - 1, 170, 16, (0.80, 0.77, 0.68))
            g.rect(360, yy - 1, 170 * m / t, 16, (0.70, 0.15, 0.12))
            g.text(f'{m} OF {t}', 542, yy, 2, LABEL)
        aimed = sum(1 for p in self.planned if p['why'] == 'blindspot')
        past = sum(1 for p in self.planned if p['why'] == 'blindspot' and p['approved'])
        g.text(f'FORGERIES AIMED AT YOUR BLIND SPOTS: {aimed}.   GOT PAST YOU: {past}.', 84, 610, 2, INK)
        why = {}
        for p in self.planned:
            why[p['why']] = why.get(p['why'], 0) + 1
        names = {'habits': 'YOUR HABITS', 'machine': 'FOOLING THE COMPUTER', 'blindspot': 'YOUR BLIND SPOTS',
                 'chance': 'NO EDGE (CHANCE)'}
        g.text('HOW THE FORGERS CHOSE:', 84, 644, 2, INK)
        g.text('   '.join(f'{names[k]} {v}' for k, v in sorted(why.items(), key=lambda t: -t[1]))
               or 'THEY NEVER HAD TO.', 84, 672, 2, (0.30, 0.27, 0.24))
        g.text('THEY GET PAST YOU MOST WITH', 700, 378, 2, (0.5, 0.1, 0.1))
        tr = A.trait_report(4)
        if not tr:
            g.text('NO ONE IN PARTICULAR.', 700, 410, 2, LABEL)
        for i, (lab, d) in enumerate(tr):
            g.text(lab, 700, 410 + i * 28, 2, INK)
            g.text(f'+{int(round(d * 100))}%', 1190, 410 + i * 28, 2, (0.6, 0.1, 0.1), 'right')
        pointer = ('YOUR POINTER FOLLOWS YOUR READING, SO WHERE IT RESTED COUNTED TOO ("SEEN").'
                   if A.pointer_used() else
                   'YOUR POINTER DID NOT FOLLOW YOUR READING, SO ONLY YOUR DECISIONS COUNTED.')
        g.text(f'{A.n()} FORGERIES JUDGED. ' + pointer, 84, 730, 1, LABEL)

    # ------------------------------------------------------------- play
    def draw_play(self):
        g = self.g
        # top: the border, full width, with a status strip
        sx = sy = 0.0
        if self.shake > 0:                       # the blast rattles the view
            sx = math.sin(self.t * 61) * 6 * self.shake
            sy = math.cos(self.t * 47) * 4 * self.shake
        self.view.draw(g, sx, sy, self.minutes_frac(), VIEW_S)
        self.draw_status()
        self.draw_ticker()
        # left: booth window, shutter; right: desk; then the counter and booth panel
        self.draw_booth()
        self.draw_shutter()
        self.draw_computer()
        g.wood(BOOTH_W, DESK_Y, VW - BOOTH_W, VH - DESK_Y, (0.40, 0.29, 0.20))
        g.glow(880, DESK_Y + 230, 560, 330, (1.0, 0.86, 0.62, 0.16))       # the desk lamp's pool of light
        g.vgrad(BOOTH_W, DESK_Y, VW - BOOTH_W, VH - DESK_Y, (0, 0, 0, 0.0), (0, 0, 0, 0.25))
        g.hgrad(BOOTH_W, DESK_Y, 70, VH - DESK_Y, (0, 0, 0, 0.30), (0, 0, 0, 0.0))
        g.vgrad(BOOTH_W, DESK_Y, VW - BOOTH_W, 26, (0, 0, 0, 0.45), (0, 0, 0, 0.0))
        self.draw_counter()
        self.draw_booth_panel()
        g.rect(BOOTH_W - 3, DESK_Y, 8, VH - DESK_Y, (0.07, 0.07, 0.08))      # booth / desk wall
        g.rect(0, TOP_H - 2, VW, 4, (0.06, 0.07, 0.07))
        self.draw_bubbles()
        # return zone hint
        if self.drag and self.drag[0].owner in ('entrant', 'gift'):
            mx, my = self.mouse
            over = mx < BOOTH_W and TOP_H < my < PANEL_Y
            g.rect(0, TOP_H, BOOTH_W, PANEL_Y - TOP_H, (0.3, 0.9, 0.4, 0.22 if over else 0.10))
            g.text('RETURN TO ENTRANT', BOOTH_W / 2, COUNTER_Y + 14, 2, LIGHT, 'center')
        # stamp footprints (under documents)
        if self.stamp_slide > 0.9:
            for kind in ('approve', 'deny'):
                fx, fy, fw, fh = self.footprint(kind)
                g.frame(fx, fy, fw, fh, 1, (1, 1, 1, 0.35))
        for d in self.docs:
            self.draw_doc(d)
        self.draw_stamp_bar()
        self.draw_inspect_button()
        self.draw_changes()
        self.draw_tutor_hints()
        self.draw_slips()
        if self.inspect:
            self.draw_inspect()
        if self.result:
            self.draw_result()
        cx = (BOOTH_W + VW) / 2
        for tt in self.toasts:
            w = g.text_width(tt['text'], 2) + 30
            g.rect(cx - w / 2, 700, w, 36, (0.08, 0.08, 0.08, 0.88))
            g.text(tt['text'], cx, 711, 2, AMBER, 'center')
        if self.presenter:
            self.draw_presenter()
        if self.paused:
            g.rect(0, 0, VW, VH, (0, 0, 0, 0.6))
            g.text('PAUSED', VW / 2, 360, 6, LIGHT, 'center')
            g.text('P / ESC - RESUME      Q - QUIT TO DESKTOP', VW / 2, 430, 2, DIM, 'center')
            self.draw_volume()

    def draw_status(self):
        g = self.g
        g.rect(0, 0, VW, 28, (0.05, 0.06, 0.06, 0.78))
        st = self.st
        today = (st['correct'] * T.PAY + st['bonus'] + st['bribes'] + st['reward']
                 - st['penalty'] - st['injury'] - st['sting'])
        g.text(f'DAY {self.day}', 10, 7, 2, AMBER)
        g.text(f'BALANCE {self.balance}', 100, 7, 2, LIGHT)
        g.text(f"TODAY {today:+d}    CORRECT {self.st['correct']}/{self.st['processed']}"
               f"    CITATIONS {self.st['citations']}", 290, 7, 2, DIM)
        self.draw_meters(800, 3)
        m = self.minutes()
        clock_col = (0.95, 0.35, 0.3) if self.shift_over else AMBER
        g.rect(VW - 128, 0, 128, 40, (0.06, 0.07, 0.07))
        g.text(f'{m // 60:02d}:{m % 60:02d}', VW - 6, 6, 4, clock_col, 'right')

    def draw_meters(self, x0, y0, gap=116):
        """The three reputation meters: a bar from -5 to +5 with the zero in the middle.
        Green past REP_HIGH, red past REP_LOW; recent changes float up as +/- marks."""
        g = self.g
        for i, (meter, label) in enumerate(REP_METERS):
            x = x0 + i * gap
            v = self.loyal[meter]
            lvl = self.rep_level(meter)
            col = (0.45, 0.85, 0.45) if lvl == 'high' else (0.95, 0.35, 0.30) if lvl == 'low' else DIM
            g.text(label, x, y0, 1, col)
            bw = gap - 16
            by = y0 + 11
            g.rect(x, by, bw, 8, (0.16, 0.17, 0.17))
            mid = x + bw / 2
            w = bw / 2 * abs(v) / 5
            g.rect(mid if v >= 0 else mid - w, by + 1, w, 6, col)
            for t in (T.REP_LOW, T.REP_HIGH):                        # threshold ticks
                g.rect(mid + bw / 2 * t / 5, by - 1, 1, 10, (1, 1, 1, 0.35))
            g.rect(mid, by - 2, 1, 12, (1, 1, 1, 0.6))
            for p in self.rep_pops:
                if p['meter'] == meter:
                    k = 1.6 - p['t']
                    txt = ('+' if p['d'] > 0 else '-') * (1 if abs(p['d']) < 1.5 else 2)
                    g.text(txt, mid, by + 14 + 14 * (1 - k), 2,
                           ((0.5, 0.95, 0.5) if p['d'] > 0 else (1.0, 0.4, 0.35)) + (min(1.0, p['t']),),
                           'center')

    def draw_computer(self):
        """The Ministry Computer: a green-screen terminal that reads the papers and advises."""
        # a fixed-size terminal: its labels stay at normal size even with large text on
        R = type(self.g)
        boost, R.small_boost = R.small_boost, 1.0
        try:
            self._draw_computer()
        finally:
            R.small_boost = boost

    def pc_toggle_rect(self):
        """The terminal's minimise button; when minimised, the whole little bar."""
        x, y, w, _ = PC_RECT
        return (x, y, w, PC_MIN_H) if self.pc_min else (x + w - 20, y + 3, 16, 13)

    def toggle_pc(self):
        self.pc_min = not self.pc_min
        self.sfx('click')

    def pc_verdict(self):
        """(text, colour, confidence) of a finished scan, or None."""
        s = self.scan
        if s is None or s['t'] < MC.SCAN_TIME or self.phase != 'wait':
            return None
        if s['p'] is None:
            return 'ERROR 41', (1.0, 0.75, 0.30), 0.0
        if s['p'] >= 0.5:
            return 'DENY', (1.0, 0.42, 0.32), s['p']
        return 'APPROVE', (0.55, 1.0, 0.55), 1 - s['p']

    def _draw_computer(self):
        g = self.g
        x, y, w, h = PC_RECT
        phos = (0.45, 0.95, 0.50)                               # green phosphor
        dim = (0.20, 0.50, 0.25)
        hot = inside(self.pc_toggle_rect(), *self.mouse)
        v = self.pc_verdict()
        if self.pc_min:                                         # minimised: a bar with the verdict
            h = PC_MIN_H
            g.rect(x + 3, y + 3, w, h, (0, 0, 0, 0.35))
            g.rect(x, y, w, h, (0.16, 0.17, 0.16, 0.95) if hot else (0.10, 0.11, 0.10, 0.95))
            g.frame(x, y, w, h, 2, (0.30, 0.31, 0.30))
            g.text('COMPUTER', x + 8, y + 7, 1, phos)
            if v:
                g.text(v[0], x + 104, y + 7, 1, v[1], 'center')
            elif self.scan is not None and self.phase == 'wait':          # scanning
                g.text('READING' + '.' * (1 + int(self.t * 6) % 3), x + 76, y + 7, 1, (0.20, 0.50, 0.25))
            g.text('+', x + w - 12, y + 7, 1, LIGHT if hot else DIM, 'center')
            return
        # beige 1991 casing, then the screen
        g.soft_shadow(x + 3, y + 4, w, h, 10, 0.45)
        g.rrect(x, y, w, h, 6, (0.66, 0.63, 0.55))
        g.rect(x, y, w, 18, (0.58, 0.55, 0.48))
        g.text('MINISTRY COMPUTER', x + 8, y + 6, 1, (0.20, 0.18, 0.15))
        bx, by, bw, bh = self.pc_toggle_rect()
        g.rect(bx, by, bw, bh, (0.48, 0.45, 0.39) if hot else (0.52, 0.49, 0.43))
        g.rect(bx + 4, by + 6, bw - 8, 2, (0.15, 0.13, 0.11))     # the minimise dash
        sx, sy, sw, sh = x + 7, y + 22, w - 14, h - 50
        g.rrect(sx, sy, sw, sh, 5, (0.02, 0.06, 0.03))
        g.glow(sx + sw / 2, sy + sh / 2, sw * 0.6, sh * 0.6, (0.2, 0.9, 0.3, 0.06))
        for k in range(int(sy) + 1, int(sy + sh), 3):             # scanlines
            g.rect(sx + 2, k, sw - 4, 1, (0, 0, 0, 0.35))
        tx, ty = sx + 6, sy + 6
        blink = int(self.t * 2.5) % 2 == 0
        s = self.scan if self.phase == 'wait' else None
        if self.entrant is None or self.phase != 'wait':
            g.text('READY.', tx, ty, 1, phos)
            g.text('AWAITING PAPERS' + ('_' if blink else ''), tx, ty + 14, 1, dim)
        elif s is None:
            g.text('PAPERS ON THE DESK.', tx, ty, 1, phos)
            g.text('PRESS [M] OR CLICK', tx, ty + 18, 1, phos if blink else dim)
            g.text('TO SCAN THEM.', tx, ty + 30, 1, phos if blink else dim)
        elif v is None:                                         # reading the papers
            k = s['t'] / MC.SCAN_TIME
            g.text('READING' + '.' * (1 + int(self.t * 6) % 3), tx, ty, 1, phos)
            r = random.Random(int(self.t * 12))
            for j in range(4):
                g.text(''.join(r.choice('0123456789ABCDEF') for _ in range(18)), tx, ty + 14 + j * 11, 1, dim)
            g.rect(tx, ty + 62, sw - 12, 6, (0.05, 0.15, 0.07))
            g.rect(tx, ty + 62, (sw - 12) * k, 6, phos)
        else:
            text, col, conf = v
            g.text(text, tx, ty, 3, col)
            if s['p'] is not None:
                g.text(f'{int(round(conf * 100))}%', sx + sw - 6, ty + 6, 1.5, col, 'right')
                for j, (lab, val, share) in enumerate(s['why'][:3]):
                    yy = ty + 30 + j * 14
                    g.text(lab[:16], tx, yy, 1, phos)
                    g.rect(sx + sw - 40, yy, 34, 6, (0.05, 0.15, 0.07))
                    g.rect(sx + sw - 40, yy, 34 * max(0.06, min(1.0, share)), 6, (1.0, 0.42, 0.32))
                if not s['why']:
                    g.text('NO FLAGS.', tx, ty + 30, 1, dim)
            else:
                g.text('NOT RECOGNISED.', tx, ty + 30, 1, phos)
        # under the screen: its recent accuracy, and how much you lean on it
        c = self.computer
        acc = c.acc_curve[-1] if c.acc_curve else None
        fy = y + h - 24
        g.text('ACC', x + 8, fy, 1, (0.25, 0.22, 0.18))
        g.text('--' if acc is None else f'{int(round(acc * 100))}%', x + 30, fy, 1, (0.15, 0.13, 0.11))
        g.text('YOU LEAN', x + 64, fy, 1, (0.25, 0.22, 0.18))
        g.rect(x + 114, fy, 40, 7, (0.35, 0.33, 0.28))
        g.rect(x + 114, fy, 40 * c.reliance, 7, (0.70, 0.20, 0.14))
        g.circle(x + 12, y + h - 9, 2.5, phos if self.phase == 'wait' else (0.25, 0.30, 0.25), seg=8)
        g.text('[M] SCAN', x + w - 8, y + h - 12, 1, (0.25, 0.22, 0.18), 'right')

    def draw_booth(self):
        g = self.g
        y0 = TOP_H
        g.vgrad(0, y0, BOOTH_W, COUNTER_Y - y0, (0.30, 0.33, 0.36), (0.22, 0.24, 0.26))
        g.glow(BOOTH_W * 0.45, y0 + 40, BOOTH_W * 0.7, 190, (1.0, 0.92, 0.75, 0.10))   # light from above
        # back wall height chart
        for cm in range(150, 206, 5):
            y = Ycm(cm)
            if y < y0 + 4:
                continue
            major = cm % 10 == 0
            g.rect(30, y, BOOTH_W - 40, 2 if major else 1, (0.92, 0.94, 0.95, 0.32 if major else 0.15))
            if major:
                g.text(str(cm), 10, y - 6, 2, (0.95, 0.96, 0.97, 0.80))
        g.text('CM', 12, COUNTER_Y - 18, 1, (0.95, 0.96, 0.97, 0.6))
        if self.tutor:
            self.draw_tutor()
        # entrant
        if self.entrant is not None and self.phase:
            t = self.entrant.truth
            top = Ycm(t['height'])
            pose, sway = self.face_pose()
            ex = self.ex + (sway if self.phase == 'wait' else 0.0)   # shifting on their feet
            g.glow(ex + 26, top + 150, 120, 190, (0, 0, 0, 0.22))       # shadow on the back wall
            art.draw_body(g, ex, top, t['face'], t['coat'])
            art.draw_face(g, ex, top, 1.0, t['face'], pose=pose)
            if self.phase == 'leave' and self.guarded:
                gx = self.ex - 110
                g.circle(gx, top + 20, 30, (0.18, 0.20, 0.16))
                g.rect(gx - 50, top + 60, 100, 400, (0.20, 0.24, 0.18))
        # glass glare
        g.polygon([(300, y0), (340, y0), (230, COUNTER_Y), (190, COUNTER_Y)], (1, 1, 1, 0.05))
        g.polygon([(370, y0), (382, y0), (272, COUNTER_Y), (260, COUNTER_Y)], (1, 1, 1, 0.04))

    def draw_shutter(self):
        """Steel roller shutter over the booth window; it rolls down from the top."""
        g = self.g
        s = ease(self.shut_t)
        if s <= 0.005:
            g.rect(0, TOP_H, BOOTH_W, 10, (0.30, 0.31, 0.33))       # rolled-up housing
            g.rect(0, TOP_H + 10, BOOTH_W, 2, (0.12, 0.12, 0.13))
            return
        bottom = TOP_H + 10 + (COUNTER_Y - TOP_H - 10) * s
        slat = 18
        y = bottom
        i = 0
        while y > TOP_H:                         # corrugated steel slats, lit from above
            top = max(TOP_H, y - slat)
            g.metal(0, top, BOOTH_W, y - top, (0.50, 0.52, 0.54) if i % 2 else (0.47, 0.49, 0.51))
            g.vgrad(0, top, BOOTH_W, (y - top) * 0.5, (1, 1, 1, 0.16), (1, 1, 1, 0.0))
            g.vgrad(0, top + (y - top) * 0.5, BOOTH_W, (y - top) * 0.5, (0, 0, 0, 0.0), (0, 0, 0, 0.22))
            g.rect(0, y - 2, BOOTH_W, 2, (0.20, 0.21, 0.22))
            y -= slat
            i += 1
        g.soft_shadow(0, bottom - 2, BOOTH_W, 6, 10, 0.4)
        g.rect(0, bottom - 8, BOOTH_W, 8, (0.30, 0.31, 0.33))         # bottom bar
        g.rect(BOOTH_W / 2 - 30, bottom - 6, 60, 4, (0.16, 0.16, 0.17))
        g.rect(0, TOP_H, BOOTH_W, 10, (0.30, 0.31, 0.33))
        if s > 0.95:
            g.text('CLOSED', BOOTH_W / 2, (TOP_H + bottom) / 2 - 8, 3, (0.30, 0.31, 0.33), 'center')

    def draw_counter(self):
        g = self.g
        g.metal(0, COUNTER_Y, BOOTH_W, PANEL_Y - COUNTER_Y, (0.56, 0.58, 0.59))
        g.vgrad(0, COUNTER_Y, BOOTH_W, PANEL_Y - COUNTER_Y, (1, 1, 1, 0.10), (0, 0, 0, 0.30))
        g.rect(0, COUNTER_Y, BOOTH_W, 3, (0.80, 0.82, 0.83))
        g.vgrad(0, COUNTER_Y - 14, BOOTH_W, 14, (0, 0, 0, 0.0), (0, 0, 0, 0.28))   # the ledge's shadow
        g.rect(290, COUNTER_Y + 18, 80, 4, (0.12, 0.12, 0.13))                     # paper slot
        if self.day == 3:                                                           # alarm button
            x, y, w, h = ALARM_RECT
            hot = self.rifle_live() and self.scope is None
            blink = hot and int(self.t * 5) % 2 == 0
            g.rect(x, y, w, h, (0.95, 0.70, 0.10) if blink else (0.55, 0.42, 0.10) if hot else (0.32, 0.28, 0.16))
            g.frame(x, y, w, h, 2, (0.10, 0.08, 0.04))
            g.text('RIFLE [A]', x + w / 2, y + 7, 2, INK if hot else (0.60, 0.55, 0.40), 'center')
        # detain button
        x, y, w, h = DETAIN_RECT
        on = self.can_detain_now()
        pulse = 0.5 + 0.5 * math.sin(self.t * 6) if on else 0.0
        g.rect(x, y, w, h, (0.55 + 0.35 * pulse, 0.12, 0.10) if on else (0.30, 0.20, 0.19))
        g.frame(x, y, w, h, 2, (0.10, 0.08, 0.08))
        g.text('DETAIN [D]', x + w / 2, y + 7, 2, LIGHT if on else (0.55, 0.45, 0.44), 'center')
        # shutter lever
        px, py = LEVER_PIVOT
        g.rect(px - 16, py - 20, 30, 40, (0.24, 0.25, 0.26))
        g.frame(px - 16, py - 20, 30, 40, 2, (0.12, 0.12, 0.13))
        a = lerp(-2.0 + 2 * math.pi, 2.35, ease(self.shut_t))     # up when open, down when shut
        hx, hy = px + math.cos(a) * 56, py + math.sin(a) * 56
        g.line(px, py, hx, hy, 7, (0.20, 0.20, 0.21))
        g.line(px, py, hx, hy, 3, (0.55, 0.56, 0.58))
        knob = (0.85, 0.20, 0.15)
        if self.lever_hint > 0 and int(self.t * 6) % 2 == 0:
            knob = AMBER
        g.glow(hx + 3, hy + 4, 11, 9, (0, 0, 0, 0.35))
        g.ball(hx, hy, 9, 9, knob)
        g.ball(px, py, 6, 6, (0.30, 0.30, 0.32))
        g.text('L', px + 4, py + 26, 1, DIM)

    def draw_booth_panel(self):
        """Newspaper, speaker and rulebook in the booth, with the date and the scale."""
        g = self.g
        y0 = PANEL_Y
        g.vgrad(0, y0, BOOTH_W, VH - y0, (0.20, 0.21, 0.22), (0.13, 0.14, 0.15))
        g.rect(0, y0, BOOTH_W, 2, (0.06, 0.06, 0.07))
        hover = self.mouse
        # newspaper (folded)
        x, y, w, h = NEWS_RECT
        out = self.newspaper in self.docs
        g.rect(x + 4, y + 4, w, h, (0, 0, 0, 0.3))
        if out:
            g.frame(x, y, w, h, 2, (0.40, 0.40, 0.40, 0.5))
        else:
            g.paper(x, y, w, h, (0.88, 0.86, 0.80), seed=3)
            g.rect(x + 8, y + 10, w - 16, 12, (0.20, 0.18, 0.16))
            g.text('HERALD', x + w / 2, y + 12, 1, (0.92, 0.90, 0.84), 'center')
            for i in range(8):
                g.rect(x + 10, y + 34 + i * 11, (w - 20) * (0.55 if i == 0 else 1.0), 4 if i == 0 else 2,
                       (0.35, 0.33, 0.30))
            g.rect(x, y + h / 2, w, 1, (0.6, 0.58, 0.52))                     # fold
        g.text('PAPER [H]', x + w / 2, y + h + 6, 1, DIM, 'center')
        # speaker
        x, y, w, h = SPEAKER_RECT
        g.rect(x, y, w, h, (0.28, 0.29, 0.30))
        g.frame(x, y, w, h, 3, (0.10, 0.10, 0.11))
        talking = self.bub_scroll > 1
        for r in range(6):
            for c in range(8):
                cx, cy = x + 18 + c * 15, y + 18 + r * 15
                g.circle(cx, cy, 3.4, (0.08, 0.08, 0.09), seg=8)
        ready = self.entrant is None and not self.shift_over and not self.shut
        asking = self.phase == 'wait'
        lamp = (0.3, 0.95, 0.4) if (ready or asking) else (0.35, 0.2, 0.18)
        if talking:
            lamp = AMBER
        g.circle(x + w - 12, y + h - 12, 4, lamp, seg=12)
        label = 'NEXT! [N]' if self.entrant is None else 'ASK [N]'
        g.text(label, x + w / 2, y + h + 6, 1, DIM, 'center')
        if inside(SPEAKER_RECT, *hover) and not self.inspect:
            g.frame(x - 2, y - 2, w + 4, h + 4, 2, (1, 1, 1, 0.25))
        # rulebook
        x, y, w, h = BOOK_RECT
        out = self.rulebook in self.docs
        g.rect(x + 4, y + 4, w, h, (0, 0, 0, 0.3))
        if out:
            g.frame(x, y, w, h, 2, (0.40, 0.40, 0.40, 0.5))
        else:
            g.rect(x, y, w, h, (0.32, 0.20, 0.14))
            g.rect(x, y, 12, h, (0.24, 0.15, 0.10))
            g.frame(x + 20, y + 14, w - 32, h - 28, 2, (0.75, 0.62, 0.30))
            g.text('RULES', x + 6 + w / 2, y + 40, 2, (0.85, 0.72, 0.38), 'center')
            art.draw_seal(g, x + 6 + w / 2, y + 88, 18, W.SEALS['ADMISSION']['valid'][0],
                          ink=(0.75, 0.62, 0.30), paper=(0.32, 0.20, 0.14))
        g.text('RULES [R]', x + w / 2, y + h + 6, 1, DIM, 'center')
        self.draw_family_photo()
        # date + scale readouts
        x, y, w, h = DATE_RECT
        g.rect(x, y, w, h, (0.06, 0.07, 0.07))
        g.frame(x, y, w, h, 2, (0.32, 0.34, 0.35))
        g.text(W.fmt_date(W.DAY_DATES[self.day]), x + w / 2, y + 8, 2, AMBER, 'center')
        x, y, w, h = SCALE_RECT
        g.rect(x, y, w, h, (0.06, 0.07, 0.07))
        g.frame(x, y, w, h, 2, (0.32, 0.34, 0.35))
        g.text('SCALE', x + 8, y + 10, 1, (0.4, 0.7, 0.45))
        val = f"{self.entrant.truth['weight']} KG" if self.phase == 'wait' else '-- KG'
        g.text(val, x + w - 8, y + 8, 2, (0.45, 0.95, 0.55), 'right')

    def draw_family_photo(self):
        """Snapshot of the family taped to the booth panel. It shows how they are doing:
        faces grow pale as hunger and cold build, sick ones turn grey-green, the dead get a
        black mourning band."""
        g = self.g
        x, y, w, h = PHOTO_RECT
        g.rect(x + 3, y + 3, w, h, (0, 0, 0, 0.35))
        g.rect(x, y, w, h, (0.93, 0.91, 0.86))
        g.rect(x + 4, y + 4, w - 8, h - 8, (0.62, 0.56, 0.46))
        slots = [(x + 34, 0.34), (x + 76, 0.26), (x + 116, 0.32)]
        for m, face, (cx, s) in zip(self.family, FAMILY_FACES, slots):
            c = F.condition(m)
            top = y + h - 4 - 92 * s - 4
            sy = top + 92 * s - 2
            g.rect(cx - 18, sy, 36, y + h - 4 - sy, (0.40, 0.34, 0.28))       # shoulders
            art.draw_face(g, cx, top, s, face, mono=True)
            if c == 3:
                g.rect(cx - 20, y + 4, 40, h - 8, (0.15, 0.15, 0.15, 0.55))
                g.polygon([(cx + 6, y + 4), (cx + 14, y + 4), (cx + 20, y + 10), (cx + 20, y + 18)],
                          (0.05, 0.05, 0.05))
            elif c == 2:
                g.rect(cx - 20, y + 4, 40, h - 8, (0.35, 0.50, 0.30, 0.40))
            elif c > 0:
                g.rect(cx - 20, y + 4, 40, h - 8, (0.85, 0.85, 0.80, 0.30 * c))
        g.rect(x + w / 2 - 14, y - 4, 28, 9, (0.85, 0.82, 0.62, 0.8))           # tape
        if inside(PHOTO_RECT, *self.mouse):
            for i, m in enumerate(self.family):
                txt = f"{m['name']}: {F.status(m)[0]}"
                tw = g.text_width(txt, 1) + 10
                g.rect(x, y - 54 + i * 16, tw, 15, (0.05, 0.05, 0.05, 0.9))
                g.text(txt, x + 5, y - 50 + i * 16, 1, LIGHT)

    def draw_ticker(self):
        """Normal play: the last one or two system messages, in a strip under the status bar."""
        g = self.g
        for k, m in enumerate(reversed(self.ticker)):
            a = min(1.0, m['t'] / 1.0)
            y = 30 + k * 22
            sc = 1.5 if g.text_width(m['text'], 1.5) < VW - 60 else 1.1
            w = g.text_width(m['text'], sc) + 28
            g.rect(VW / 2 - w / 2, y, w, 20, (0.04, 0.06, 0.05, 0.78 * a))
            g.text(m['text'], VW / 2, y + 4, sc, (0.80, 0.95, 0.80, a if k == 0 else 0.7 * a), 'center')

    def draw_bubbles(self):
        """Speech bubbles in the booth window, newest at the bottom; older ones scroll up."""
        g = self.g
        style = {'ENTRANT': ((0.96, 0.95, 0.90), INK, ''),
                 'YOU': ((0.20, 0.22, 0.24), LIGHT, 'YOU: '),
                 'GUARD': ((0.55, 0.16, 0.12), LIGHT, 'GUARD: '),
                 'CHIEF': ((0.90, 0.80, 0.52), INK, ''),
                 'CROWD': ((0.48, 0.30, 0.20), LIGHT, 'CROWD: '),
                 'SYS': ((0.16, 0.30, 0.20), (0.75, 0.95, 0.75), '')}
        y = BUBBLE_Y1 + self.bub_scroll
        shown = self.dialogue if self.demo else self.dialogue[-4:]    # normal play: the last few only
        for who, text in reversed(shown):
            bg, fg, prefix = style[who]
            lines = self.bubble_lines(prefix + text)
            h = self.bubble_h(prefix + text)
            sc, lh = self.bubble_size()
            w = max(g.text_width(ln, sc) for ln in lines) + 2 * (BUBBLE_PAD + 2)
            top = y - h
            if top < TOP_H + 14:
                break
            x = BUBBLE_X1 - w
            g.soft_shadow(x + 2, top + 3, w, h, 8, 0.35)
            g.rrect(x - 1.5, top - 1.5, w + 3, h + 3, 6, (0.08, 0.08, 0.08))
            g.rrect(x, top, w, h, 5, bg)
            g.vgrad(x + 4, top + 1, w - 8, h * 0.45, (1, 1, 1, 0.07), (1, 1, 1, 0.0))
            if who in ('ENTRANT', 'GUARD', 'CHIEF'):        # tail pointing at the speaker
                g.polygon([(x + 14, top + h), (x + 5, top + h + 6), (x + 24, top + h)], bg)
            for i, ln in enumerate(lines):
                g.text(ln, x + BUBBLE_PAD + 2, top + BUBBLE_PAD + i * lh, sc, fg)
            y = top - BUBBLE_GAP

    def draw_tutor_hints(self):
        """Pulsing frame round whatever the chief is explaining, plus how to continue."""
        g = self.g
        if not self.tutor or self.tutor['mode'] != 'talk':
            return
        r = self.tutor_target()
        if r:
            x, y, w, h = r
            a = 0.75 + 0.25 * math.sin(self.t * 6)
            g.frame(x - 5, y - 5, w + 10, h + 10, 4, (1.0, 0.78, 0.25, a))
        msg = f"N / CLICK - NEXT ({self.tutor['i'] + 1}/{len(self.tutor_lines())})    S - SKIP"
        tw = g.text_width(msg, 1) + 16
        g.rect(8, COUNTER_Y - 26, tw, 20, (0.05, 0.05, 0.05, 0.8))
        g.text(msg, 16, COUNTER_Y - 20, 1, AMBER)

    def draw_inspect_button(self):
        g = self.g
        x, y, w, h = INSPECT_RECT
        on = self.phase == 'wait'
        bg = (0.85, 0.62, 0.20) if self.inspect else ((0.30, 0.34, 0.36) if on else (0.18, 0.19, 0.20))
        g.rect(x + 3, y + 3, w, h, (0, 0, 0, 0.35))
        g.rect(x, y, w, h, bg)
        g.frame(x, y, w, h, 2, (0.08, 0.08, 0.08))
        g.text('?', x + w / 2, y + 12, 4, LIGHT if on else (0.45, 0.46, 0.46), 'center')
        g.text('SPACE', x + w / 2, y + h - 12, 1, LIGHT if on else (0.45, 0.46, 0.46), 'center')

    def draw_stamp_bar(self):
        g = self.g
        tx, ty, tw, th = self.stamp_tab_rect()                 # pull tab on the desk's right edge
        g.rect(tx + 3, ty + 3, tw, th, (0, 0, 0, 0.3))
        g.rect(tx, ty, tw, th, (0.75, 0.55, 0.18) if self.stamp_open else (0.30, 0.32, 0.33))
        g.frame(tx, ty, tw, th, 2, (0.10, 0.10, 0.10))
        g.text('>' if self.stamp_open else '<', tx + tw / 2, ty + 30, 2, LIGHT, 'center')
        for i, ch in enumerate('TAB'):
            g.text(ch, tx + tw / 2, ty + 58 + i * 12, 1, LIGHT, 'center')
        if self.stamp_slide <= 0.01:
            return
        bx, by, bw, bh = self.stamp_bar_rect()
        g.rect(bx + 4, by + 4, bw, bh, (0, 0, 0, 0.3))
        g.vgrad(bx, by, bw, bh, (0.30, 0.32, 0.33), (0.20, 0.21, 0.22))
        g.frame(bx, by, bw, bh, 2, (0.10, 0.10, 0.10))
        for kind, (hx, hy, hw, hh) in self.stamp_handles():
            # rubber stamp: wooden knob, neck, metal body with label plate, inked rubber
            ink = (0.16, 0.52, 0.24) if kind == 'approve' else (0.72, 0.16, 0.14)
            cx = hx + hw / 2
            pressed = self.press[kind] > 0
            g.ellipse(cx, by + bh - 6, 58, 5, (0, 0, 0, 0.35 if pressed else 0.2), seg=20)
            wood = (0.52, 0.34, 0.20)
            g.circle(cx, hy + 11, 12, wood, seg=20)
            g.circle(cx - 4, hy + 7, 4, (1, 1, 1, 0.25), seg=10)
            g.rect(cx - 6, hy + 18, 12, 12, mul3(wood, 0.8))
            g.rect(hx + 8, hy + 29, hw - 16, 26, (0.55, 0.57, 0.60))
            g.rect(hx + 8, hy + 29, hw - 16, 3, (0.75, 0.77, 0.80))
            g.frame(hx + 8, hy + 29, hw - 16, 26, 1.5, (0.10, 0.10, 0.11))
            g.rect(hx + 16, hy + 34, hw - 32, 16, ink)
            g.text('APPROVED' if kind == 'approve' else 'DENIED', cx, hy + 37, 1, LIGHT, 'center')
            g.rect(hx + 4, hy + 55, hw - 8, 8, (0.14, 0.14, 0.15))
            g.rect(hx + 6, hy + 61, hw - 12, 3, ink)                   # inked rubber face

    def draw_slips(self):
        g = self.g
        for i, s in enumerate(self.slips):
            x, y, w, h = 930, 650 - i * 16, 330, 130
            s['rect'] = (x, y, w, h)
            g.rect(x + 5, y + 5, w, h, (0, 0, 0, 0.3))
            g.paper(x, y, w, h, (0.96, 0.80, 0.82), seed=s['n'])
            g.frame(x, y, w, h, 2, (0.6, 0.3, 0.32))
            g.text('CITATION', x + 12, y + 10, 2, (0.65, 0.1, 0.1))
            g.text(f"NO. {s['n']}", x + w - 12, y + 12, 1, LABEL, 'right')
            g.text_lines(wrap('PROTOCOL VIOLATED: ' + s['reason'], 25), x + 12, y + 34, 2, INK, gap=2)
            foot = (f"WARNING {s['n']} OF {T.FREE_CITATIONS} - NO PENALTY" if s['free']
                    else f"FINE: {s.get('fine', T.PENALTY)} CREDITS")
            g.text(foot, x + 12, y + h - 16, 1, (0.6, 0.1, 0.1))

    # --------------------------------------------------------- documents
    def lv(self, x, y, label, value):
        self.g.text(label, x, y + 2, 1, LABEL)
        self.g.text(value, x, y + 12, 2, INK)

    def draw_doc(self, d):
        g = self.g
        lifted = self.drag is not None and self.drag[0] is d
        off = 12 if lifted else 3
        lw = d.lw - 24 if d.kind == 'rulebook' else d.lw        # the book's tabs cast no box shadow
        # a soft shadow: tight and dark on the desk, wide and faint when lifted
        g.soft_shadow(d.x + off, d.y + off, lw * d.scale, d.h, 22 if lifted else 8, 0.30 if lifted else 0.42)
        g.push_offset(d.x, d.y, d.scale)
        size = d.w, d.h
        if d.owner == 'sample':                   # papers draw themselves in d.w x d.h units: unscaled
            d.w, d.h = d.lw, d.lh
        try:
            getattr(self, 'draw_' + d.kind)(d, d.data)
        finally:
            d.w, d.h = size
        g.frame(0, 0, lw, d.lh, 1, (0.2, 0.18, 0.15, 0.6))
        g.pop_offset()

    def draw_gio(self, d, D):
        date = W.fmt_date(W.DAY_DATES[self.day])
        GIO.draw_doc(self.g, d, date, lambda lx, ly, k: art.draw_stamp_mark(self.g, lx, ly, k, date))

    def draw_bribe(self, d, D):
        """A brown envelope, flap open, banknotes showing."""
        g = self.g
        g.paper(0, 0, d.w, d.h, (0.74, 0.60, 0.42), d.seed)
        for i in range(3):                                   # notes peeking out
            g.rect(18 + i * 9, 6 - i * 3, 150, 40, (0.55, 0.68, 0.52) if i % 2 else (0.62, 0.74, 0.58))
            g.frame(18 + i * 9, 6 - i * 3, 150, 40, 1, (0.30, 0.42, 0.30))
        g.text(f"{D['amount']}", 140, 14, 2, (0.20, 0.32, 0.22))
        g.polygon([(0, 30), (d.w / 2, 70), (d.w, 30), (d.w, d.h), (0, d.h)], (0.70, 0.56, 0.38))
        g.line(0, 30, d.w / 2, 70, 1.5, (0.52, 0.40, 0.26))
        g.line(d.w, 30, d.w / 2, 70, 1.5, (0.52, 0.40, 0.26))
        g.text('KEEP IT ON THE DESK = TAKE IT', d.w / 2, 80, 1, (0.30, 0.20, 0.12), 'center')
        g.text('HAND IT BACK = REFUSE', d.w / 2, 94, 1, (0.30, 0.20, 0.12), 'center')

    def draw_note(self, d, D):
        """A scrap of paper from the Open Gate, with their mark: a gate drawn in pencil."""
        g = self.g
        g.paper(0, 0, d.w, d.h, (0.95, 0.93, 0.84), d.seed)
        for i in range(8):
            g.rect(8, 30 + i * 17, d.w - 16, 1, (0.55, 0.65, 0.80, 0.35))       # ruled lines
        for i, ln in enumerate(wrap(D['text'], 22)):
            g.text(ln, 12, 14 + i * 17, 2, (0.18, 0.18, 0.30))
        cx, cy = d.w - 30, d.h - 30                                          # the open gate mark
        g.ring(cx, cy, 16, 14, (0.55, 0.12, 0.10), seg=24)
        g.rect(cx - 9, cy - 8, 2, 16, (0.55, 0.12, 0.10))
        g.rect(cx + 7, cy - 8, 2, 16, (0.55, 0.12, 0.10))
        g.line(cx - 7, cy - 8, cx - 1, cy - 3, 2, (0.55, 0.12, 0.10))
        g.line(cx + 7, cy - 8, cx + 1, cy - 3, 2, (0.55, 0.12, 0.10))

    def draw_passport(self, d, D):
        g = self.g
        c = W.COUNTRIES[D['nation']]['color']
        g.paper(0, 0, d.w, d.h, (0.93, 0.90, 0.80), d.seed)
        g.rect(0, 0, d.w, 28, c)
        g.text(D['nation'], 10, 7, 2, (0.96, 0.93, 0.82))
        g.text('PASSPORT', d.w - 10, 11, 1, (0.96, 0.93, 0.82), 'right')
        art.draw_photo(g, 12, 36, 76, 96, D['face'])
        self.lv(96, 34, 'NAME', D['name'])
        self.lv(96, 68, 'DATE OF BIRTH', W.fmt_date(D['dob']))
        self.lv(236, 68, 'SEX', D['sex'])
        self.lv(96, 102, 'ISSUING CITY', D['city'])
        self.lv(96, 136, 'EXPIRES', W.fmt_date(D['expiry']))
        g.rect(0, 170, d.w, 30, (0.85, 0.82, 0.72))
        g.text('NO.', 10, 181, 1, LABEL)
        g.text(D['passno'], 34, 178, 2, INK)
        for lx, ly, k in d.stamps:
            art.draw_stamp_mark(g, lx, ly, k, W.fmt_date(W.DAY_DATES[self.day]))

    def draw_idcard(self, d, D):
        g = self.g
        g.paper(0, 0, d.w, d.h, (0.84, 0.88, 0.93), d.seed)
        g.rect(0, 0, d.w, 24, (0.28, 0.36, 0.50))
        g.text('VELMORA IDENTITY CARD', 10, 5, 2, (0.95, 0.96, 0.98))
        art.draw_photo(g, 10, 32, 64, 80, D['face'])
        self.lv(82, 28, 'NAME', D['name'])
        self.lv(82, 62, 'DATE OF BIRTH', W.fmt_date(D['dob']))
        self.lv(82, 96, 'HEIGHT', f"{D['height']} CM")
        self.lv(190, 96, 'DISTRICT', D['district'])
        g.text('CITIZEN OF VELMORA', 10, 140, 1, LABEL)

    def draw_permit(self, d, D):
        g = self.g
        paper = (0.90, 0.86, 0.92)
        g.paper(0, 0, d.w, d.h, paper, d.seed)
        g.rect(0, 0, d.w, 24, (0.42, 0.28, 0.48))
        g.text('ENTRY PERMIT', d.w / 2, 5, 2, (0.97, 0.94, 0.98), 'center')
        g.text('VELMORA MINISTRY OF ADMISSION', d.w / 2, 29, 1, LABEL, 'center')
        self.lv(10, 40, 'NAME', D['name'])
        self.lv(10, 74, 'PASSPORT NO.', D['passno'])
        self.lv(10, 108, 'PURPOSE', D['purpose'])
        self.lv(150, 108, 'DURATION', D['duration'])
        ey = 142
        if D['weight'] is not None:
            self.lv(10, 142, 'WEIGHT', f"{D['weight']} KG")
            ey = 176
        self.lv(10, ey, 'VALID UNTIL', W.fmt_date(D['expiry']))
        art.draw_seal(g, 234, 188, 34, D['seal'], paper=paper)

    def draw_workpass(self, d, D):
        g = self.g
        paper = (0.86, 0.91, 0.82)
        g.paper(0, 0, d.w, d.h, paper, d.seed)
        g.rect(0, 0, d.w, 24, (0.28, 0.44, 0.27))
        g.text('WORK PASS', d.w / 2, 5, 2, (0.95, 0.98, 0.94), 'center')
        g.text('VELMORA MINISTRY OF LABOUR', d.w / 2, 29, 1, LABEL, 'center')
        self.lv(10, 40, 'NAME', D['name'])
        self.lv(10, 74, 'FIELD OF WORK', D['field'])
        self.lv(10, 108, 'VALID UNTIL', W.fmt_date(D['expiry']))
        art.draw_seal(g, 234, 150, 34, D['seal'], paper=paper)

    def draw_newspaper(self, d, _):
        g = self.g
        g.paper(0, 0, d.w, d.h, (0.90, 0.88, 0.82), d.seed)
        g.text('THE VELMORA HERALD', d.w / 2, 12, 3, INK, 'center')
        g.rect(14, 42, d.w - 28, 2, INK)
        g.text(f'DAY {self.day}', 16, 50, 1, LABEL)
        g.text(W.fmt_date(W.DAY_DATES[self.day]), d.w / 2, 50, 1, LABEL, 'center')
        g.text('PRICE 1 CREDIT', d.w - 16, 50, 1, LABEL, 'right')
        g.rect(14, 62, d.w - 28, 1, INK)
        first, last, max_s = self.news_view(d)
        y = NEWS_TOP
        for i in range(first, last):
            text, scale, col = self.news[i]
            g.text(text, 18, y, scale, col)
            y += self.news_line_h(i)
        # scrollbar
        tx, ty, th = d.w - 12, NEWS_TOP, NEWS_BOTTOM - NEWS_TOP
        g.rect(tx, ty, 4, th, (0.70, 0.67, 0.60))
        if max_s > 0:
            vis = (last - first) / len(self.news)
            hh = max(20, th * vis)
            g.rect(tx - 1, ty + (th - hh) * first / max_s, 6, hh, (0.35, 0.32, 0.28))
        # bottom bar with scroll buttons
        g.rect(14, d.h - 38, d.w - 28, 1, LABEL)
        g.text('SCROLL: WHEEL / ARROWS', 16, d.h - 25, 1, LABEL)
        for steps, (x, y2, w, h) in self.news_arrows(d):
            x, y2 = x - d.x, y2 - d.y
            can = (steps < 0 and first > 0) or (steps > 0 and first < max_s)
            g.rect(x, y2, w, h, (0.30, 0.28, 0.25) if can else (0.70, 0.67, 0.60))
            g.text('^' if steps < 0 else 'V', x + w / 2, y2 + 5, 2, LIGHT, 'center')

    # ------------------------------------------------------------ rulebook
    def rb_tab_rects(self):
        """Index tabs sticking out of the right edge: (page, local rect)."""
        return [(p, (RB_RX + RB_PW, 40 + i * 92, 24, 84)) for i, (p, _) in enumerate(RB_TABS)]

    def rb_contents_rects(self):
        return [(p, (RB_RX + 30, 96 + (p - 1) * 46, 250, 30)) for p in range(1, 5)]

    BOOKMARK = (RB_RX + RB_PW - 46, -6, 20, 46)

    def rb_click(self, d, lx, ly):
        """Page to open for a click at local (lx, ly), or None."""
        for p, r in self.rb_tab_rects():
            if inside(r, lx, ly):
                return p
        if d.page and inside(self.BOOKMARK, lx, ly):
            return 0
        if d.page == 0:
            for p, r in self.rb_contents_rects():
                if inside(r, lx, ly):
                    return p
        return None

    def rb_rule_layout(self):
        """(rule, number, x, y, wrapped lines, is new) - fills the left page, then the right."""
        out = []
        x, y = RB_LX + 16, 64
        for i, r in enumerate(self.active_rules()):
            lines = wrap(r[1], 21)
            h = len(lines) * 17 + 10
            if x == RB_LX + 16 and y + h > RB_BOTTOM - 14:
                x, y = RB_RX + 16, 40
            out.append((r, i + 1, x, y, lines, r[0] == self.day and self.day > 1))
            y += h
        return out

    def draw_rulebook(self, d, _):
        g = self.g
        # cover board, pages, spiral
        g.rect(0, 0, RB_RX + RB_PW + 8, d.lh, RB_COVER)
        g.frame(0, 0, RB_RX + RB_PW + 8, d.lh, 2, mul3(RB_COVER, 0.6))
        for x0 in (RB_LX, RB_RX):
            g.paper(x0, RB_TOP - 4, RB_PW, RB_BOTTOM - RB_TOP + 4, RB_PAPER, d.seed + x0)
        g.rect(RB_LX + RB_PW - 10, RB_TOP - 4, 10, RB_BOTTOM - RB_TOP + 4, (0, 0, 0, 0.10))
        g.rect(RB_RX, RB_TOP - 4, 10, RB_BOTTOM - RB_TOP + 4, (0, 0, 0, 0.10))
        for y in range(RB_TOP + 8, RB_BOTTOM - 4, 17):
            g.circle(RB_LX + RB_PW - 8, y + 4, 3, (0.20, 0.20, 0.18), seg=8)
            g.circle(RB_RX + 8, y + 4, 3, (0.20, 0.20, 0.18), seg=8)
            g.line(RB_LX + RB_PW - 8, y + 4, RB_RX + 8, y + 1, 4, (0.22, 0.23, 0.25))
            g.line(RB_LX + RB_PW - 6, y + 3, RB_RX + 6, y, 1.5, (0.70, 0.72, 0.75))
        # index tabs and the bookmark ribbon
        for p, (x, y, w, h) in self.rb_tab_rects():
            on = d.page == p
            g.rect(x, y, w, h, RB_PAPER if on else (0.66, 0.62, 0.50))
            g.frame(x, y, w, h, 1, (0.30, 0.27, 0.22))
            name = dict(RB_TABS)[p]
            for i, ch in enumerate(name):
                g.text(ch, x + w / 2, y + 8 + i * 13, 1, INK if on else (0.30, 0.27, 0.22), 'center')
        if d.page:
            bx, by, bw, bh = self.BOOKMARK
            g.polygon([(bx, by), (bx + bw, by), (bx + bw, by + bh), (bx + bw / 2, by + bh - 8),
                       (bx, by + bh)], (0.55, 0.14, 0.12))
        getattr(self, 'rb_page_' + ('contents', 'rules', 'map', 'seals', 'help')[d.page])(d)
        # page footer
        if d.page:
            g.text('CITY DISTRICTS' if d.page == 2 and d.sub else RB_PAGES[d.page],
                   RB_LX + 16, RB_BOTTOM - 16, 1, LABEL)
            if not (d.page == 2 and (self.day >= 2 or d.sub)):      # the map arrow sits there
                g.text('MINISTRY OF ADMISSION', RB_RX + RB_PW - 16, RB_BOTTOM - 16, 1, LABEL, 'right')

    def rb_title(self, x, y, text):
        g = self.g
        g.text(text, x, y, 2, (0.45, 0.10, 0.10))
        g.rect(x, y + 20, RB_PW - 40, 1, (0.55, 0.50, 0.40))

    def rb_page_contents(self, d):
        g = self.g
        # left page: the cover
        x0, cx = RB_LX, RB_LX + RB_PW / 2 - 4
        ink = (0.22, 0.30, 0.24)
        g.frame(x0 + 14, RB_TOP + 10, RB_PW - 36, RB_BOTTOM - RB_TOP - 24, 3, ink)
        g.frame(x0 + 20, RB_TOP + 16, RB_PW - 48, RB_BOTTOM - RB_TOP - 36, 1, ink)
        g.text('REPUBLIC OF VELMORA', cx, RB_TOP + 30, 1, ink, 'center')
        g.text('MINISTRY', cx, RB_TOP + 56, 3, ink, 'center')
        g.text('OF', cx, RB_TOP + 84, 2, ink, 'center')
        g.text('ADMISSION', cx, RB_TOP + 104, 3, ink, 'center')
        sy = RB_TOP + 150                                           # shield
        g.polygon([(cx - 96, sy), (cx + 96, sy), (cx + 96, sy + 120), (cx, sy + 168),
                   (cx - 96, sy + 120)], ink)
        g.polygon([(cx - 88, sy + 8), (cx + 88, sy + 8), (cx + 88, sy + 116), (cx, sy + 158),
                   (cx - 88, sy + 116)], (0.30, 0.40, 0.32))
        g.text('RULES', cx, sy + 26, 3, RB_PAPER, 'center')
        g.text('&', cx, sy + 56, 2, RB_PAPER, 'center')
        g.text('REGULATIONS', cx, sy + 78, 2, RB_PAPER, 'center')
        art.draw_seal(g, cx, sy + 128, 14, W.SEALS['ADMISSION']['valid'][0], ink=RB_PAPER,
                      paper=(0.30, 0.40, 0.32))
        g.text('FOR INSPECTORS', cx, RB_BOTTOM - 44, 2, ink, 'center')
        # right page: contents
        rx = RB_RX
        g.text('CONTENTS', rx + RB_PW / 2, RB_TOP + 26, 3, ink, 'center')
        for i in range(0, RB_PW - 60, 8):
            g.rect(rx + 30 + i, RB_TOP + 60, 4, 2, (0.55, 0.50, 0.40))
        for p, (x, y, w, h) in self.rb_contents_rects():
            g.rect(x, y + 10, 10, 10, ink)
            label = RB_PAGES[p]
            tw = g.text_width(label, 2) + 16
            s = d.scale
            hot = inside((d.x + x * s, d.y + y * s, w * s, h * s), *self.mouse)
            g.rect(x + 20, y + 3, tw, 24, (0.45, 0.10, 0.10) if hot else (0.24, 0.20, 0.17))
            g.text(label, x + 28, y + 8, 2, RB_PAPER)
        g.frame(rx + 70, RB_BOTTOM - 96, 180, 52, 3, (0.55, 0.30, 0.25, 0.55))
        g.text('PROPERTY OF THE', rx + 160, RB_BOTTOM - 86, 1, (0.55, 0.30, 0.25, 0.75), 'center')
        g.text('MINISTRY', rx + 160, RB_BOTTOM - 70, 2, (0.55, 0.30, 0.25, 0.75), 'center')
        g.text('CLICK A TOPIC OR A TAB', rx + RB_PW / 2, RB_BOTTOM - 24, 1, LABEL, 'center')

    def rb_page_rules(self, d):
        g = self.g
        self.rb_title(RB_LX + 16, 30, f'BASIC RULES - DAY {self.day}')
        for r, n, x, y, lines, new in self.rb_rule_layout():
            if new:
                g.text('NEW', x, y + 4, 1, (0.6, 0.1, 0.1))
            else:
                g.text(f'{n}.', x, y + 4, 1, LABEL)
            g.text_lines(lines, x + 26, y, 2, (0.55, 0.12, 0.12) if new else INK, gap=3)

    RB_MAP_ARROW = (RB_RX + RB_PW - 150, 392, 134, 24)         # local rect: flip map <-> districts
    DISTRICT_SHAPES = {       # Velmora's capital, on the left page: (polygon, label position)
        'NORTH': ([(40, 70), (170, 62), (180, 150), (52, 160)], (110, 108)),
        'HILLS': ([(170, 62), (292, 76), (288, 168), (180, 150)], (234, 112)),
        'OLD TOWN': ([(52, 160), (180, 150), (176, 236), (60, 244)], (116, 196)),
        'EAST': ([(180, 150), (288, 168), (286, 256), (176, 236)], (232, 204)),
        'RIVER': ([(60, 244), (176, 236), (182, 316), (66, 326)], (120, 282)),
        'HARBOR': ([(176, 236), (286, 256), (284, 340), (182, 316)], (234, 290)),
    }
    DISTRICT_COLS = [(0.80, 0.74, 0.56), (0.72, 0.78, 0.60), (0.84, 0.66, 0.58),
                     (0.70, 0.72, 0.82), (0.64, 0.78, 0.80), (0.80, 0.72, 0.78)]

    def rb_map_arrow(self, d, label):
        g = self.g
        x, y, w, h = self.RB_MAP_ARROW
        s = d.scale
        hot = inside((d.x + x * s, d.y + y * s, w * s, h * s), *self.mouse)
        g.rrect(x, y, w, h, 5, (0.45, 0.10, 0.10) if hot else (0.24, 0.20, 0.17))
        g.text(label, x + w / 2, y + 7, 1.5, RB_PAPER, 'center')

    def rb_page_districts(self, d):
        """Second map page: the districts of Velmora's capital. ID cards must name one."""
        g = self.g
        self.rb_title(RB_LX + 16, 30, 'VELMORA - DISTRICTS')
        ox, oy = RB_LX + 2, 0
        g.rect(ox + 22, oy + 52, 280, 300, (0.86, 0.84, 0.74))
        for i, n in enumerate(W.DISTRICTS):
            pts, (lx, ly) = self.DISTRICT_SHAPES[n]
            pts = [(ox + x, oy + y) for x, y in pts]
            g.polygon(pts, self.DISTRICT_COLS[i])
            for a, b in zip(pts, pts[1:] + pts[:1]):
                g.line(a[0], a[1], b[0], b[1], 1.2, (0.35, 0.30, 0.24))
            g.text(n, ox + lx, oy + ly - 4, 1, INK, 'center')
        # the river winding through, and the sea below the harbour
        river = [(30, 300), (80, 286), (130, 300), (180, 280), (230, 300), (300, 288)]
        for (x0, y0), (x1, y1) in zip(river, river[1:]):
            g.line(ox + x0, oy + y0, ox + x1, oy + y1, 7, (0.45, 0.62, 0.74))
        g.rect(ox + 22, oy + 340, 280, 12, (0.55, 0.70, 0.78))
        g.ball(ox + 116, oy + 214, 5, 5, (0.70, 0.12, 0.10))                 # the ministry
        g.text('MINISTRY', ox + 116, oy + 222, 1, (0.6, 0.1, 0.1), 'center')
        # right page: the list
        rx = RB_RX
        self.rb_title(rx + 16, 30, 'THE SIX DISTRICTS')
        for i, n in enumerate(W.DISTRICTS):
            y = 70 + i * 40
            g.rect(rx + 16, y, 20, 14, self.DISTRICT_COLS[i])
            g.frame(rx + 16, y, 20, 14, 1, (0.35, 0.30, 0.24))
            g.text(n, rx + 46, y, 2, INK)
        g.text_lines(wrap('AN ID CARD MUST NAME ONE OF THESE. ANY OTHER DISTRICT IS A FORGERY.', 26),
                     rx + 16, 318, 1.5, (0.45, 0.10, 0.10), gap=4)
        self.rb_map_arrow(d, '< REGIONAL MAP')

    def rb_page_map(self, d):
        g = self.g
        if d.sub:
            return self.rb_page_districts(d)
        self.rb_title(RB_LX + 16, 30, 'REGIONAL MAP')
        ox, oy = RB_LX + 6, 40
        g.rect(ox + 14, oy + 22, 272, 340, (0.70, 0.78, 0.80))           # sea
        for n in W.NATION_ORDER:
            pts = [(ox + x, oy + y) for x, y in MAP_SHAPES[n]]
            c = W.COUNTRIES[n]['color']
            g.polygon(pts, tuple(0.45 * v + 0.5 for v in c))
            for a, b in zip(pts, pts[1:] + pts[:1]):
                g.line(a[0], a[1], b[0], b[1], 1.5, (0.25, 0.22, 0.18))
            cx = sum(p[0] for p in pts) / len(pts)
            cy = sum(p[1] for p in pts) / len(pts)
            g.text(n, cx, cy - 4, 1, INK, 'center')
            if n in W.bans(self.day):
                g.line(cx - 26, cy - 14, cx + 26, cy + 14, 3, (0.7, 0.1, 0.1))
                g.line(cx - 26, cy + 14, cx + 26, cy - 14, 3, (0.7, 0.1, 0.1))
        g.circle(ox + 196, oy + 190, 5, (0.7, 0.1, 0.1), seg=12)          # the checkpoint
        g.text('CHECKPOINT', ox + 196, oy + 198, 1, (0.6, 0.1, 0.1), 'center')
        # right page: valid issuing cities
        rx = RB_RX
        self.rb_title(rx + 16, 30, 'VALID ISSUING CITIES')
        for j, n in enumerate(W.NATION_ORDER):
            y = 62 + j * 64
            c = W.COUNTRIES[n]
            g.rect(rx + 16, y, 20, 14, c['color'])
            tag = '  (HOME)' if n == W.HOME else ('  (BANNED)' if n in W.bans(self.day) else '')
            g.text(n + tag, rx + 44, y, 2, INK)
            g.text_lines(wrap(', '.join(c['cities']), 20), rx + 44, y + 22, 2, (0.30, 0.27, 0.22), gap=2)
            g.rect(rx + 16, y + 58, RB_PW - 40, 1, (0.6, 0.55, 0.45))
        if self.day >= 2:
            self.rb_map_arrow(d, 'DISTRICTS >')

    def rb_page_seals(self, d):
        g = self.g
        for k, a in enumerate(('ADMISSION', 'LABOUR')):
            x = (RB_LX, RB_RX)[k] + 16
            s = W.SEALS[a]
            self.rb_title(x, 30, s['name'])
            if a not in self.active_seals():
                g.text_lines(['NOT IN USE YET.'], x, 74, 2, LABEL)
                continue
            g.text_lines(wrap('SEALS THE ' + s['doc'] + '. ONLY THESE ARE VALID:', 24), x, 66, 2, INK, gap=3)
            for m, design in enumerate(s['valid']):
                art.draw_seal(g, x + 66 + m * 150, 180, 46, design, paper=RB_PAPER)
            g.text_lines(wrap('ANY OTHER DESIGN IS A FORGERY. DETAIN THE HOLDER.', 24), x, 250, 2,
                         (0.45, 0.10, 0.10), gap=3)

    def rb_page_help(self, d):
        g = self.g
        x = RB_LX + 16
        self.rb_title(x, 30, 'BOOTH PROCEDURE')
        steps = ['1. PULL THE LEVER TO', '   OPEN THE SHUTTER.',
                 '2. SPEAKER: CALL THE', '   NEXT ENTRANT, THEN', '   ASK QUESTIONS.',
                 '3. CHECK THE PAPERS', '   AGAINST THE RULES.',
                 '4. INSPECT: CLICK TWO', '   THINGS TO COMPARE.',
                 '5. STAMP THE PASSPORT.', '   LAST STAMP COUNTS.',
                 '6. DRAG ALL PAPERS', '   BACK TO THE WINDOW.']
        g.text_lines(steps, x, 66, 2, INK, gap=6)
        x = RB_RX + 16
        self.rb_title(x, 30, 'CONTROLS')
        keys = [('L', 'LEVER / SHUTTER'), ('N', 'SPEAKER'), ('H', 'NEWSPAPER'), ('R', 'RULEBOOK'),
                ('M', 'MINISTRY COMPUTER'), ('SPACE', 'INSPECT'), ('TAB', 'STAMPS'),
                ('D', 'DETAIN'), ('A', 'RIFLE'), ('P', 'PAUSE'),
                ('V', 'SCREEN FX')]
        for i, (k, v) in enumerate(keys):
            y = 66 + i * 30
            g.rect(x, y - 3, 70, 22, (0.24, 0.20, 0.17))
            g.text(k, x + 35, y + 1, 2, RB_PAPER, 'center')
            g.text(v, x + 82, y + 1, 2, INK)

    # ---------------------------------------------------------- inspect
    def draw_inspect(self):
        g = self.g
        g.rect(0, 0, VW, VH, (0.04, 0.07, 0.16, 0.38))
        g.rect(0, TOP_H + 2, VW, 24, (0.05, 0.05, 0.05, 0.85))
        msg = ('SELECT A SECOND ITEM TO COMPARE' if self.sel else 'INSPECT MODE - SELECT TWO ITEMS TO COMPARE')
        g.text(msg + '   [SPACE/ESC] EXIT', VW / 2, TOP_H + 8, 2, AMBER, 'center')
        if self.sel:
            x, y, w, h = self.sel.rect
            g.rect(x, y, w, h, (1.0, 0.6, 0.1, 0.25))
            g.frame(x - 2, y - 2, w + 4, h + 4, 3, (1.0, 0.55, 0.1))
        f = self.field_at(*self.mouse)
        if f:
            x, y, w, h = f.rect
            g.rect(x, y, w, h, (1.0, 0.95, 0.5, 0.18))
            g.frame(x - 1, y - 1, w + 2, h + 2, 2, (1.0, 0.88, 0.25))
            mx, my = self.mouse
            tw = g.text_width(f.label, 2) + 12
            lx = min(mx + 16, VW - tw - 4)
            g.rect(lx, my + 18, tw, 22, (0.05, 0.05, 0.05, 0.9))
            g.text(f.label, lx + 6, my + 22, 2, AMBER)

    def draw_result(self):
        g = self.g
        R = self.result
        a = min(1.0, R['t'] / 0.5)
        col = {'match': (0.3, 0.85, 0.4), 'mismatch': (0.95, 0.25, 0.2), 'none': (0.7, 0.7, 0.7)}[R['status']]
        c = (*col, a)
        for r in (R['a'], R['b']):
            g.frame(r[0] - 3, r[1] - 3, r[2] + 6, r[3] + 6, 3, c)
        ca = (R['a'][0] + R['a'][2] / 2, R['a'][1] + R['a'][3] / 2)
        cb = (R['b'][0] + R['b'][2] / 2, R['b'][1] + R['b'][3] / 2)
        g.line(ca[0], ca[1], cb[0], cb[1], 3, c)
        if R['status'] == 'mismatch':
            text = 'DISCREPANCY: ' + TOPIC_NAMES[R['topic']]
        elif R['status'] == 'match':
            text = R['msg'] or 'NO DISCREPANCY'
        else:
            text = R['msg'] or 'NOTHING TO COMPARE'
        mx, my = (ca[0] + cb[0]) / 2, (ca[1] + cb[1]) / 2
        tw = g.text_width(text, 2) + 20
        mx = clamp(mx, tw / 2 + 4, VW - tw / 2 - 4)
        g.rect(mx - tw / 2, my - 15, tw, 30, (0.05, 0.05, 0.05, 0.9 * a))
        g.frame(mx - tw / 2, my - 15, tw, 30, 2, c)
        g.text(text, mx, my - 7, 2, c, 'center')


def __getattr__(name):
    """game.PAY etc. still work (tests, tools): they read the live difficulty settings."""
    if hasattr(T, name):
        return getattr(T, name)
    raise AttributeError(name)
