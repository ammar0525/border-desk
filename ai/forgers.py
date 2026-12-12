"""The forgers' brain: a small neural network that learns the inspector's habits.

Every time you decide on an entrant, the network sees who they were (nationality, sex, age,
purpose, time of day, glasses, beard) and whether you waved them through WITHOUT checking
anything (approved with no inspect comparison). It is a 2-layer perceptron trained online
with plain numpy gradient descent, so it adapts during the run.

When the game needs a forger, it rolls a dozen candidate forgers and lets the network pick
the ones that look most like the people you trust blindly. The end screen reveals what it
learned.
"""
import numpy as np

from game import world as W

AGES = [('UNDER 30', 0, 30), ('30 TO 55', 30, 56), ('OVER 55', 56, 200)]
PURPOSES = ['CITIZEN', 'VISIT', 'TRANSIT', 'WORK']
TIMES = [('MORNINGS', 0, 10 * 60), ('MIDDAY', 10 * 60, 14 * 60), ('AFTERNOONS', 14 * 60, 24 * 60)]

# feature groups, in vector order: (group, [labels shown to the player])
GROUPS = [
    ('nation', list(W.NATION_ORDER)),
    ('sex', ['MEN', 'WOMEN']),
    ('age', [a[0] for a in AGES]),
    ('purpose', ['CITIZENS', 'VISITORS', 'TRAVELLERS IN TRANSIT', 'WORKERS']),
    ('time', [t[0] for t in TIMES]),
    ('glasses', ['PEOPLE IN GLASSES']),
    ('beard', ['MEN WITH BEARDS']),
]
OFFSETS = {}
_n = 0
for _g, _labels in GROUPS:
    OFFSETS[_g] = _n
    _n += len(_labels)
N_IN = _n
HIDDEN = 8


def features(e, day, minute):
    """One-hot description of an entrant, as the forgers see them."""
    t = e.truth
    x = np.zeros(N_IN, np.float32)
    x[OFFSETS['nation'] + W.NATION_ORDER.index(t['nation'])] = 1
    x[OFFSETS['sex'] + (0 if t['sex'] == 'M' else 1)] = 1
    age = W.age_on(t['dob'], W.DAY_DATES[day])
    x[OFFSETS['age'] + next(i for i, (_, lo, hi) in enumerate(AGES) if lo <= age < hi)] = 1
    p = 'CITIZEN' if t['citizen'] else (t['purpose'] or 'VISIT')
    x[OFFSETS['purpose'] + PURPOSES.index(p)] = 1
    x[OFFSETS['time'] + next(i for i, (_, lo, hi) in enumerate(TIMES) if lo <= minute < hi)] = 1
    x[OFFSETS['glasses']] = 1 if t['face']['glasses'] else 0
    x[OFFSETS['beard']] = 1 if t['face']['beard'] != 'none' else 0
    return x


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


class ForgerBrain:
    def __init__(self, seed=0):
        r = np.random.default_rng(seed)
        self.W1 = r.normal(0, 0.4, (N_IN, HIDDEN)).astype(np.float32)
        self.b1 = np.zeros(HIDDEN, np.float32)
        self.W2 = r.normal(0, 0.4, HIDDEN).astype(np.float32)
        self.b2 = np.float32(0.0)
        self.X, self.Y = [], []      # everything seen so far
        self.rng = r
        self.sent = 0                # forgers it chose
        self.fooled = 0              # ... that you approved

    # ------------------------------------------------------------ model
    def predict(self, X):
        """P(the inspector waves this person through unchecked), for one or many rows."""
        X = np.atleast_2d(X)
        h = np.tanh(X @ self.W1 + self.b1)
        return sigmoid(h @ self.W2 + self.b2)

    def learn(self, x, trusted, steps=40, lr=0.25):
        """Add one observation, then a few SGD steps over a replay of everything seen."""
        self.X.append(x)
        self.Y.append(1.0 if trusted else 0.0)
        X, Y = np.array(self.X), np.array(self.Y, np.float32)
        for _ in range(steps):
            i = self.rng.integers(0, len(X), size=min(16, len(X)))
            xb, yb = X[i], Y[i]
            h = np.tanh(xb @ self.W1 + self.b1)
            p = sigmoid(h @ self.W2 + self.b2)
            d = (p - yb) / len(i)                         # d(cross-entropy)/d(logit)
            gW2 = h.T @ d
            gb2 = d.sum()
            dh = np.outer(d, self.W2) * (1 - h * h)
            gW1 = xb.T @ dh
            gb1 = dh.sum(0)
            self.W2 -= lr * gW2 + 1e-3 * self.W2          # a little weight decay
            self.b2 -= lr * gb2
            self.W1 -= lr * gW1 + 1e-3 * self.W1
            self.b1 -= lr * gb1

    def ready(self):
        return len(self.Y) >= 5

    # ------------------------------------------------------------ use
    def choose(self, candidates, feats, sharp=6.0):
        """Pick one candidate forger, favouring those the inspector is likely to trust."""
        p = self.predict(np.array(feats))
        w = np.exp(sharp * (p - p.max()))
        i = int(self.rng.choice(len(candidates), p=w / w.sum()))
        self.sent += 1
        return candidates[i], float(p[i])

    def report(self, top=3):
        """What it learned: [(label, lift)] for the traits that most raise blind trust,
        plus (rubber-stamped, seen). Lift is measured by switching one trait on across
        everyone it has seen and comparing the average prediction."""
        if not self.Y:
            return [], (0, 0)
        X = np.array(self.X)
        base = float(self.predict(X).mean())
        out = []
        for g, labels in GROUPS:
            off = OFFSETS[g]
            for j, lab in enumerate(labels):
                Xp = X.copy()
                if len(labels) > 1:
                    Xp[:, off:off + len(labels)] = 0
                Xp[:, off + j] = 1
                out.append((lab, float(self.predict(Xp).mean()) - base))
        out.sort(key=lambda t: -t[1])
        return [o for o in out[:top] if o[1] > 0.01], (int(sum(self.Y)), len(self.Y))
