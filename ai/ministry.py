"""The Ministry Computer: a neural network on the desk that reads the papers and advises you.

It does not see the truth. It sees MACHINE READINGS of each check, and 1991 machines are
imperfect:
  - text is read by OCR, which sometimes misreads a letter (an honest name can look forged,
    and a forged name one letter off can look honest),
  - the photo is compared on a black-and-white scan (hair colour barely shows),
  - height comes from a camera against the wall chart, weight from a cheap scale,
  - seals are matched by pattern similarity, so a seal with one point too many looks close.

Every reading is a number where 1 means "looks fine" and lower means "suspicious". A small
neural network (21 readings -> 16 tanh -> P(papers are bad)) is pre-trained on a few hundred
past entrants, then keeps learning from the Ministry's records after every decision.

THE TWIST: the forgers have a copy of the program. The more you follow its advice, the more
of them build forgeries to slip past the machine instead of past you (see Game.plan_forger).
The end screen shows what the machine weighs most, how often it was fooled, and by what.
"""
import copy
import datetime as dt
import difflib
import math
import random

import numpy as np

from game import world as W

# (key, label) of every machine reading, in input order
FEATURES = [
    ('pp_expiry', 'PASSPORT EXPIRY'), ('pp_city', 'ISSUING CITY'), ('pp_photo', 'PASSPORT PHOTO'),
    ('pp_age', 'AGE'),
    ('id_have', 'ID CARD PRESENT'), ('id_name', 'ID CARD NAME'), ('id_dob', 'ID BIRTH DATE'),
    ('id_height', 'ID HEIGHT'), ('id_district', 'ID DISTRICT'),
    ('pm_have', 'PERMIT PRESENT'), ('pm_expiry', 'PERMIT EXPIRY'), ('pm_name', 'PERMIT NAME'),
    ('pm_passno', 'PERMIT PASSPORT NO.'), ('pm_seal', 'PERMIT SEAL'), ('pm_weight', 'PERMIT WEIGHT'),
    ('wp_have', 'WORK PASS PRESENT'), ('wp_expiry', 'WORK PASS EXPIRY'), ('wp_name', 'WORK PASS NAME'),
    ('wp_seal', 'LABOUR SEAL'),
    ('nation', 'NATIONALITY'), ('martial', 'MARTIAL LAW'),
]
N_IN = len(FEATURES)
# which reading each kind of forgery shows up in (for the end screen)
FAULT_FEATURE = {
    'passport_expired': 'pp_expiry', 'bad_city': 'pp_city', 'wrong_photo': 'pp_photo', 'underage': 'pp_age',
    'missing_doc': None, 'id_name': 'id_name', 'id_dob': 'id_dob', 'id_height': 'id_height',
    'id_district': 'id_district', 'permit_expired': 'pm_expiry', 'permit_name': 'pm_name',
    'permit_passno': 'pm_passno', 'permit_seal': 'pm_seal', 'permit_weight': 'pm_weight',
    'workpass_missing': 'wp_have', 'workpass_expired': 'wp_expiry', 'workpass_name': 'wp_name',
    'workpass_seal': 'wp_seal',
}
INDEX = {k: i for i, (k, _) in enumerate(FEATURES)}
LABELS = [lab for _, lab in FEATURES]
HIDDEN = 16

OCR_ERROR = 0.10          # chance that OCR misreads one character of a text field
PHOTO_NOISE = 0.06        # scan quality
HEIGHT_NOISE = 3.5        # cm, camera against the wall chart
SCALE_NOISE = 1.5         # kg
SEAL_NOISE = 0.05
SCAN_TIME = 1.2           # seconds the terminal takes to "read" the papers
DETAIN_AT = 0.90          # from day 2, this much certainty lets you detain


def _sim(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def _ocr(rng, s):
    """What the OCR read: now and then one character comes out wrong."""
    if s and rng.random() < OCR_ERROR:
        i = rng.randrange(len(s))
        if s[i] not in ' ,-':
            s = s[:i] + rng.choice('ABCDEFGHKLMNOPRSTUVZ') + s[i + 1:]
    return s


def _days(d, today, span=25.0):
    """Days of validity left, squashed: ~1 for months left, ~0.5 at the expiry date, ~0 long expired."""
    return 0.5 + 0.5 * math.tanh((d - today).days / span)


def _photo(rng, a, b):
    """Similarity of two faces as a black-and-white scan sees them (hair colour barely shows)."""
    d = (0.15 * (a['hair'] != b['hair']) + 0.06 * (a['hair_col'] != b['hair_col'])
         + 0.20 * (a['glasses'] != b['glasses']) + 0.06 * min(2, abs(a['skin'] - b['skin']))
         + 0.15 * (a['beard'] != b['beard']) + 0.8 * abs(a['head_w'] - b['head_w'])
         + 0.3 * abs(a['eye_gap'] - b['eye_gap']))
    return max(0.0, min(1.0, 1.0 - d + rng.gauss(0, PHOTO_NOISE)))


def _seal(rng, design, authority):
    """Pattern match against the nearest valid design: one point too many still looks close."""
    pts, inner = design
    best = max(1.0 - 0.12 * abs(pts - vp) - (0.30 if inner != vi else 0.0)
               for vp, vi in W.SEALS[authority]['valid'])
    return max(0.0, min(1.0, best + rng.gauss(0, SEAL_NOISE)))


def readings(e, day):
    """The machine's readings for an entrant's papers (cached on the entrant), or None if it
    cannot read them at all (Georgio's crayon drawings)."""
    cache = getattr(e, '_scan', None)
    if cache is not None and cache[0] == day:
        return cache[1]
    p = e.docs.get('passport')
    if p is None:
        e._scan = (day, None)
        return None
    rng = random.Random(f"{e.truth['passno']}|{e.truth['name']}|{day}|{id(e)}")
    today = W.DAY_DATES[day]
    rd = W.rule_day(day)
    t = e.truth
    x = np.ones(N_IN, np.float32)

    def put(k, v):
        x[INDEX[k]] = v

    name = _ocr(rng, p['name'])
    put('pp_expiry', _days(p['expiry'], today))
    put('pp_city', 1.0 if p['city'] in W.COUNTRIES[p['nation']]['cities'] else 0.0)
    put('pp_photo', _photo(rng, p['face'], t['face']))
    put('pp_age', 0.5 + 0.5 * math.tanh((W.age_on(p['dob'], today) - 17.5) / 1.5))
    citizen = p['nation'] == W.HOME
    if rd >= 2 and citizen:
        i = e.docs.get('idcard')
        if i is None:
            put('id_have', 0.0)
        else:
            put('id_name', _sim(_ocr(rng, i['name']), name))
            put('id_dob', 1.0 - math.tanh(abs((i['dob'] - p['dob']).days) / 20.0))
            measured = t['height'] + rng.gauss(0, HEIGHT_NOISE)
            put('id_height', 1.0 - math.tanh(abs(i['height'] - measured) / 12.0))
            put('id_district', 1.0 if i['district'] in W.DISTRICTS else 0.0)
    if rd >= 2 and not citizen:
        m = e.docs.get('permit')
        if m is None:
            put('pm_have', 0.0)
        else:
            put('pm_expiry', _days(m['expiry'], today))
            put('pm_name', _sim(_ocr(rng, m['name']), name))
            put('pm_passno', _sim(_ocr(rng, m['passno']), _ocr(rng, p['passno'])))
            put('pm_seal', _seal(rng, m['seal'], 'ADMISSION'))
            if rd >= 3 and m.get('weight') is not None:
                scale = t['weight'] + rng.gauss(0, SCALE_NOISE)
                put('pm_weight', 1.0 - math.tanh(abs(m['weight'] - scale) / 8.0))
    if rd >= 3 and t['purpose'] == 'WORK':
        w = e.docs.get('workpass')
        if w is None:
            put('wp_have', 0.0)
        else:
            put('wp_expiry', _days(w['expiry'], today))
            put('wp_name', _sim(_ocr(rng, w['name']), name))
            put('wp_seal', _seal(rng, w['seal'], 'LABOUR'))
    put('nation', 0.0 if p['nation'] in W.bans(day) else 1.0)
    if day >= 4 and W.REGIME == 'hero' and not citizen and t['purpose'] != 'WORK':
        put('martial', 0.0)
    e._scan = (day, x)
    return x


# --------------------------------------------------------------------- the forgers' attack
def _variant(e, day, rng):
    """One re-forging of e's fault, as subtle as the forger dares: the papers must still break
    the rule (a careful inspector can catch it), but by as little as possible."""
    today = W.DAY_DATES[day]
    docs = copy.deepcopy(e.docs)
    t = e.truth
    f = e.fault
    p = docs.get('passport')
    if f in ('passport_expired', 'permit_expired', 'workpass_expired'):
        d = {'passport_expired': p, 'permit_expired': docs.get('permit'),
             'workpass_expired': docs.get('workpass')}[f]
        if d is None:
            return None
        d['expiry'] = today - dt.timedelta(days=rng.randint(1, 6))
    elif f == 'wrong_photo':
        p['face'] = W.different_face(rng, t['face'], t['sex'])
    elif f in ('id_name', 'permit_name', 'workpass_name'):
        d = docs.get({'id_name': 'idcard', 'permit_name': 'permit', 'workpass_name': 'workpass'}[f])
        if d is None:
            return None
        d['name'] = W.alter_name(rng, t['name'], t['nation'], t['sex'], subtle=True)
    elif f == 'permit_passno' and 'permit' in docs:
        docs['permit']['passno'] = W.alter_passno(rng, t['passno'], subtle=True)
    elif f == 'permit_seal' and 'permit' in docs:
        docs['permit']['seal'] = rng.choice(W.SEALS['ADMISSION']['forged'])
    elif f == 'workpass_seal' and 'workpass' in docs:
        docs['workpass']['seal'] = rng.choice(W.SEALS['LABOUR']['forged'])
    elif f == 'id_dob' and 'idcard' in docs:
        docs['idcard']['dob'] = p['dob'] + dt.timedelta(days=rng.choice([-1, 1]) * rng.randint(1, 4))
    elif f == 'id_height' and 'idcard' in docs:
        docs['idcard']['height'] = t['height'] + rng.choice([-1, 1]) * rng.randint(4, 6)
    elif f == 'permit_weight' and 'permit' in docs and docs['permit'].get('weight') is not None:
        docs['permit']['weight'] = t['weight'] + rng.choice([-1, 1]) * rng.randint(1, 3)
    else:
        return None                     # nothing to tune: a missing document is just missing
    v = W.Entrant(t, docs, f)
    v.valid, v.reason = W.validate(v, day)
    return None if v.valid else v


def harden(e, day, machine, rng, tries=24):
    """Adversarial forgery: the forgers own a copy of the Ministry's program. They re-forge
    the same fault many ways and keep the version the network is least suspicious of
    (a black-box attack: they only ever see its output). Returns (entrant, p_bad)."""
    x = readings(e, day)
    if x is None or e.valid:
        return e, 0.5
    best, best_p = e, float(machine.predict(x)[0])
    for _ in range(tries):
        v = _variant(e, day, rng)
        if v is None:
            break
        xv = readings(v, day)
        pv = float(machine.predict(xv)[0])
        if pv < best_p:
            best, best_p = v, pv
    if best is not e:
        for k in ('plan', 'learned'):
            if hasattr(e, k):
                setattr(best, k, getattr(e, k))
    return best, best_p


def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


# --------------------------------------------------------------------- pre-training
_PRETRAINED = None


def _training_set(n=900, seed=1991):
    """Past entrants from the Ministry's archive: days 1-3, ordinary rules."""
    rng = random.Random(seed)
    saved = W.DIRECTOR, W.REGIME
    W.DIRECTOR, W.REGIME = None, None
    X, Y = [], []
    try:
        for i in range(n):
            e = W.make_entrant(1 + i % 3, rng)
            X.append(readings(e, 1 + i % 3))
            Y.append(0.0 if e.valid else 1.0)
    finally:
        W.DIRECTOR, W.REGIME = saved
    return np.array(X, np.float32), np.array(Y, np.float32)


class MinistryComputer:
    def __init__(self, seed=0):
        global _PRETRAINED
        self.rng = np.random.default_rng(seed)
        if _PRETRAINED is None:                    # train once per launch, copy for each run
            _PRETRAINED = self._pretrain()
        w = _PRETRAINED
        self.W1, self.b1, self.W2, self.b2 = (w[0].copy(), w[1].copy(), w[2].copy(), float(w[3]))
        self.base_X, self.base_Y = w[4], w[5]
        self.X, self.Y = [], []                    # the Ministry's records from this run
        self.log = []                              # one dict per entrant judged (see Game.finalize)
        self.reliance = 0.0                        # how much you lean on it (0..1), the forgers watch this
        self.acc_curve = []                        # rolling accuracy, for the end screen
        self.rel_curve = []                        # your reliance after each entrant

    # ------------------------------------------------------------ the network
    @staticmethod
    def _pretrain():
        X, Y = _training_set()
        r = np.random.default_rng(7)
        W1 = r.normal(0, 0.5, (N_IN, HIDDEN)).astype(np.float32)
        b1 = np.zeros(HIDDEN, np.float32)
        W2 = r.normal(0, 0.5, HIDDEN).astype(np.float32)
        b2 = 0.0
        # inputs are "1 = fine"; centre them so the net starts in a sensible place
        for _ in range(900):
            i = r.integers(0, len(X), 64)
            W1, b1, W2, b2 = MinistryComputer._step(W1, b1, W2, b2, X[i], Y[i], 0.6)
        return W1, b1, W2, b2, X, Y

    @staticmethod
    def _step(W1, b1, W2, b2, xb, yb, lr):
        h = np.tanh((xb - 1.0) @ W1 + b1)
        p = _sigmoid(h @ W2 + b2)
        d = (p - yb) / len(yb)
        gW2, gb2 = h.T @ d, d.sum()
        dh = np.outer(d, W2) * (1 - h * h)
        gW1, gb1 = (xb - 1.0).T @ dh, dh.sum(0)
        return (W1 - lr * gW1 - 1e-4 * W1, b1 - lr * gb1, W2 - lr * gW2 - 1e-4 * W2, b2 - lr * gb2)

    def predict(self, X):
        """P(the papers are bad), for one or many reading vectors."""
        X = np.atleast_2d(X)
        h = np.tanh((X - 1.0) @ self.W1 + self.b1)
        return _sigmoid(h @ self.W2 + self.b2)

    def grad(self, x):
        """d logit / d readings at x: how much each reading moves the verdict."""
        h = np.tanh((x - 1.0) @ self.W1 + self.b1)
        return self.W1 @ (self.W2 * (1 - h * h))

    def explain(self, x, n=3):
        """The readings that pushed the verdict towards 'bad papers' most: [(label, reading, share)].
        Attribution = gradient x (reading - 1): how far each reading is from 'all fine', weighted
        by how much the network cares about it there."""
        contrib = self.grad(x) * (x - 1.0)       # first-order change in the logit from "all fine"
        order = np.argsort(-contrib)
        tot = float(np.abs(contrib).sum()) or 1.0
        return [(LABELS[i], float(x[i]), float(contrib[i]) / tot) for i in order[:n]
                if contrib[i] > 0.02 * tot and x[i] < 0.97]

    def learn(self, x, bad, steps=24, lr=0.4):
        """The Ministry's records arrive: this entrant's papers really were bad (or not)."""
        self.X.append(x)
        self.Y.append(1.0 if bad else 0.0)
        X, Y = np.array(self.X), np.array(self.Y, np.float32)
        r = self.rng
        for _ in range(steps):
            i = r.integers(0, len(X), min(12, len(X)))
            j = r.integers(0, len(self.base_X), 12)          # replay the archive: no forgetting
            xb = np.concatenate([X[i], self.base_X[j]])
            yb = np.concatenate([Y[i], self.base_Y[j]])
            self.W1, self.b1, self.W2, self.b2 = self._step(self.W1, self.b1, self.W2, self.b2, xb, yb, lr)

    def saliency(self):
        """Mean |gradient| per reading over everything it has seen this run (the archive if none)."""
        X = np.array(self.X) if self.X else self.base_X[:200]
        g = np.array([np.abs(self.grad(x)) for x in X]).mean(0)
        return g / (g.max() or 1.0)

    # ------------------------------------------------------------ bookkeeping
    def record(self, entry):
        """entry: p, bad, consulted, followed, adv, fault, decision. Updates reliance and accuracy."""
        self.log.append(entry)
        lean = 1.0 if (entry['consulted'] and entry['followed']) else 0.0
        self.reliance = 0.75 * self.reliance + 0.25 * lean
        recent = self.log[-12:]
        self.acc_curve.append(sum((x['p'] >= 0.5) == x['bad'] for x in recent) / len(recent))
        self.rel_curve.append(self.reliance)

    def fooled_by(self, n=4):
        """The latest bad papers it called good: [entry]."""
        return [x for x in self.log if x['bad'] and x['p'] < 0.5][-n:]

    def stats(self):
        L = self.log
        con = [x for x in L if x['consulted']]
        fol = [x for x in con if x['followed']]
        adv = [x for x in L if x['adv']]
        return dict(
            n=len(L), right=sum((x['p'] >= 0.5) == x['bad'] for x in L),
            consulted=len(con), followed=len(fol),
            misled=sum(1 for x in fol if (x['p'] >= 0.5) != x['bad']),
            adv=len(adv), adv_fooled_machine=sum(1 for x in adv if x['p'] < 0.5),
            adv_fooled_you=sum(1 for x in adv if x['decision'] == 'approve'))
