"""Blind spots: the forgers learn where forgeries get past you.

The ground truth is what every player produces, however they play: each forgery hides in one
field (a permit weight, an ID height, a seal), and you either caught it or let it through.

  * Per field, a Bayesian miss rate: Beta-smoothed towards your overall miss rate, so one
    unlucky miss does not brand a field, and a field with no forgeries yet says nothing.
  * A small neural network (19 traits -> 10 tanh -> 18 sigmoids, one per field) learns how
    that changes with who is at the window: P(you miss a forgery in field f | nationality,
    sex, age, purpose, time of day, glasses, beard). Each forgery trains only its own field
    (a masked loss), and the network's say grows with the evidence.
  * The mouse pointer is a bonus, not the basis. While someone is at the window the game
    records how long the pointer rests on each field (and every inspect comparison). Some
    players read with the mouse, most don't. The pointer data is only used once it shows
    the pointer really follows your reading (you rest it on a fair share of fields).

The forgers then put their mistake where you are most likely to miss it (Game.plan_forger).
The end screen shows every document as a map of where forgeries got past you.
"""
import numpy as np

from ai import forgers as FB

# every field a forgery can hide in: (document kind, field kind as in Game.doc_fields), label
SLOTS = [
    (('passport', 'name'), 'PASSPORT NAME'), (('passport', 'dob'), 'PASSPORT BIRTH DATE'),
    (('passport', 'photo'), 'PASSPORT PHOTO'), (('passport', 'city'), 'ISSUING CITY'),
    (('passport', 'expiry'), 'PASSPORT EXPIRY'), (('passport', 'passno'), 'PASSPORT NUMBER'),
    (('idcard', 'name'), 'ID CARD NAME'), (('idcard', 'dob'), 'ID BIRTH DATE'),
    (('idcard', 'height'), 'ID HEIGHT'), (('idcard', 'district'), 'ID DISTRICT'),
    (('permit', 'name'), 'PERMIT NAME'), (('permit', 'passno'), 'PERMIT PASSPORT NO.'),
    (('permit', 'expiry'), 'PERMIT EXPIRY'), (('permit', 'seal'), 'PERMIT SEAL'),
    (('permit', 'weight'), 'PERMIT WEIGHT'),
    (('workpass', 'name'), 'WORK PASS NAME'), (('workpass', 'expiry'), 'WORK PASS EXPIRY'),
    (('workpass', 'seal'), 'LABOUR SEAL'),
]
KEYS = [k for k, _ in SLOTS]
INDEX = {k: i for i, k in enumerate(KEYS)}
LABELS = [lab for _, lab in SLOTS]
N_OUT = len(SLOTS)
HIDDEN = 10
LOOK_SECONDS = 0.4          # this much pointer rest on a field counts as looking at it
COMPARE_SECONDS = 1.0       # a comparison in inspect mode counts as this much looking
PRIOR = 3.0                 # Beta smoothing: a field's miss rate starts as 3 'virtual' forgeries
POINTER_MIN = 0.15          # the pointer counts once it rests on this share of the fields shown
NEEDED = 3                  # forgeries seen (caught or missed) before the forgers act on this

# where each kind of forgery hides (missing documents and banned nations have no field)
FAULT_SLOT = {
    'passport_expired': ('passport', 'expiry'), 'bad_city': ('passport', 'city'),
    'wrong_photo': ('passport', 'photo'), 'underage': ('passport', 'dob'),
    'permit_expired': ('permit', 'expiry'), 'permit_name': ('permit', 'name'),
    'permit_passno': ('permit', 'passno'), 'permit_seal': ('permit', 'seal'),
    'id_name': ('idcard', 'name'), 'id_dob': ('idcard', 'dob'), 'id_district': ('idcard', 'district'),
    'id_height': ('idcard', 'height'), 'permit_weight': ('permit', 'weight'),
    'workpass_expired': ('workpass', 'expiry'), 'workpass_name': ('workpass', 'name'),
    'workpass_seal': ('workpass', 'seal'),
}


def present_slots(e):
    """The fields this entrant's papers actually have."""
    out = set()
    for (kind, field) in KEYS:
        doc = e.docs.get(kind)
        if doc is not None and (field == 'photo' and 'face' in doc or field in doc and doc[field] is not None):
            out.add((kind, field))
    return out


def _logit(p):
    return float(np.log(p / (1 - p)))


class Attention:
    def __init__(self, seed=0):
        r = np.random.default_rng(seed)
        self.rng = r
        self.W1 = r.normal(0, 0.3, (FB.N_IN, HIDDEN)).astype(np.float32)
        self.b1 = np.zeros(HIDDEN, np.float32)
        self.W2 = r.normal(0, 0.1, (HIDDEN, N_OUT)).astype(np.float32)
        self.b2 = np.full(N_OUT, _logit(0.3), np.float32)
        # outcomes: one row per forgery with a field (traits, field index, missed 0/1)
        self.oX, self.oS, self.oY = [], [], []
        self.tried = np.zeros(N_OUT)                 # forgeries hidden in this field you judged
        self.fooled = np.zeros(N_OUT)                # ... and let through (missed)
        self.planted = np.zeros(N_OUT)               # forgeries the forgers aimed at this field
        # the pointer: per entrant, which fields it rested on
        self.shown = np.zeros(N_OUT)
        self.looked = np.zeros(N_OUT)
        self.watched = 0
        self.dwell = {}
        self.present = set()

    # ------------------------------------------------------------ the pointer (optional signal)
    def begin(self, e):
        self.dwell = {}
        self.present = present_slots(e)

    def hover(self, key, dt):
        if key in self.present:
            self.dwell[key] = self.dwell.get(key, 0.0) + dt

    def compared(self, key):
        if key in self.present:
            self.dwell[key] = self.dwell.get(key, 0.0) + COMPARE_SECONDS

    def looked_at(self, key):
        return self.dwell.get(key, 0.0) >= LOOK_SECONDS

    def end(self, x=None):
        """The entrant leaves: count which fields the pointer rested on."""
        if not self.present:
            return
        self.watched += 1
        for key in self.present:
            i = INDEX[key]
            self.shown[i] += 1
            if self.looked_at(key):
                self.looked[i] += 1
        self.present = set()

    def pointer_used(self):
        """Does the pointer follow this player's reading? Only then is it evidence."""
        return self.watched >= 4 and self.looked.sum() >= POINTER_MIN * max(1.0, self.shown.sum())

    def look_rate(self, key):
        """How often the pointer rested on this field when it was there (None if not used)."""
        i = INDEX[key]
        if not self.pointer_used() or not self.shown[i]:
            return None
        return self.looked[i] / self.shown[i]

    # ------------------------------------------------------------ outcomes (the ground truth)
    def outcome(self, x, fault, missed):
        """A forgery was judged: it hid in fault's field, and you let it through (missed) or not."""
        key = FAULT_SLOT.get(fault)
        if key is None:
            return
        i = INDEX[key]
        self.tried[i] += 1
        self.fooled[i] += 1 if missed else 0
        self.oX.append(np.asarray(x, np.float32))
        self.oS.append(i)
        self.oY.append(1.0 if missed else 0.0)
        self._train()

    def _train(self, steps=40, lr=0.4):
        X, S, Y = np.array(self.oX), np.array(self.oS), np.array(self.oY, np.float32)
        rows = np.arange(min(16, len(X)))
        for _ in range(steps):
            i = self.rng.integers(0, len(X), len(rows))
            xb, sb, yb = X[i], S[i], Y[i]
            h = np.tanh(xb @ self.W1 + self.b1)
            p = FB.sigmoid(h @ self.W2 + self.b2)
            d = np.zeros_like(p)
            d[rows, sb] = (p[rows, sb] - yb) / len(rows)     # masked: each forgery trains its field
            gW2, gb2 = h.T @ d, d.sum(0)
            dh = (d @ self.W2.T) * (1 - h * h)
            self.W2 -= lr * gW2 + 3e-3 * self.W2              # strong decay: little data per run
            self.b2 -= lr * gb2
            self.W1 -= lr * (xb.T @ dh) + 3e-3 * self.W1
            self.b1 -= lr * dh.sum(0)

    def n(self):
        """Forgeries judged so far (the evidence the forgers have)."""
        return len(self.oY)

    def ready(self):
        return self.n() >= NEEDED

    def confidence(self):
        return min(1.0, self.n() / 8.0)

    def overall(self):
        """Your miss rate over every forgery with a field, smoothed."""
        return (self.fooled.sum() + 1.0) / (self.tried.sum() + 3.0)

    def posterior(self):
        """Per field: Beta-smoothed miss rate, pulled towards your overall rate."""
        g = self.overall()
        return (self.fooled + PRIOR * g) / (self.tried + PRIOR)

    def net(self, X):
        h = np.tanh(np.atleast_2d(np.asarray(X, np.float32)) @ self.W1 + self.b1)
        return FB.sigmoid(h @ self.W2 + self.b2)

    def p_miss(self, X):
        """P(you let a forgery in each field through), for one or many trait vectors: (n, N_OUT).
        The field's own record, adjusted for who is at the window as the evidence grows, and
        nudged by the pointer when it is a real signal."""
        post = self.posterior()[None, :]
        w = min(0.5, self.n() / 40.0)                       # the network's say grows with data
        p = (1 - w) * post + w * self.net(X)
        if self.pointer_used():
            look = np.where(self.shown > 0, self.looked / np.maximum(1, self.shown), 0.5)
            p = 0.75 * p + 0.25 * (1 - look)[None, :]
        return p

    def blind(self, feats, faults):
        """For each candidate forger: how likely you are to MISS their forgery (0..1)."""
        P = self.p_miss(np.array(feats))
        base = min(0.3, self.overall())                    # a missing document is hard to miss
        return np.array([base if FAULT_SLOT.get(f) is None else float(row[INDEX[FAULT_SLOT[f]]])
                         for row, f in zip(P, faults)])

    def evidence(self, fault):
        """Is there real evidence this forgery's field is a blind spot? A forgery in it has got
        past you, or (when the pointer counts) you rarely rest the pointer on it."""
        key = FAULT_SLOT.get(fault)
        if key is None:
            return False
        if self.fooled[INDEX[key]] > 0:
            return True
        lr = self.look_rate(key)
        return lr is not None and self.shown[INDEX[key]] >= 3 and lr < 0.35

    def any_blind_spot(self):
        """Has anything shown up to aim at?"""
        return any(self.evidence(f) for f in FAULT_SLOT)

    # ------------------------------------------------------------ reporting
    def rate(self, key):
        """(missed, judged) for forgeries in this field, or None if none came through it."""
        i = INDEX[key]
        return None if not self.tried[i] else (int(self.fooled[i]), int(self.tried[i]))

    def blind_spots(self, n=3):
        """Fields where forgeries got past you: [(label, missed, judged)], worst first."""
        post = self.posterior()
        rows = [(post[i], LABELS[i], int(self.fooled[i]), int(self.tried[i]))
                for i in range(N_OUT) if self.fooled[i] > 0]
        rows.sort(reverse=True)
        return [(lab, m, t) for _, lab, m, t in rows[:n]]

    def trait_report(self, n=3):
        """Who forgeries get past you with: [(trait label, change in P(miss))].
        Like forgers.ForgerBrain.report: switch one trait on for every forgery judged and
        compare the network's average P(miss) on the field each one hid in."""
        if self.n() < 6:
            return []
        X, S = np.array(self.oX), np.array(self.oS)
        rows = np.arange(len(X))

        def mean_miss(Xp):
            return float(self.net(Xp)[rows, S].mean())
        base = mean_miss(X)
        out = []
        for g, labels in FB.GROUPS:
            off = FB.OFFSETS[g]
            for j, lab in enumerate(labels):
                Xp = X.copy()
                if len(labels) > 1:
                    Xp[:, off:off + len(labels)] = 0
                Xp[:, off + j] = 1
                out.append((lab, mean_miss(Xp) - base))
        out.sort(key=lambda t: -t[1])
        return [o for o in out[:n] if o[1] > 0.02]
