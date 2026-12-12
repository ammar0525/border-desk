"""Adaptive difficulty: an Elo rating for you, and one for every kind of forgery.

Every decision is a "match" between the inspector and the entrant's papers. The expected
chance that you get it right is the Elo curve

    E = 1 / (1 + 10 ** ((D - R) / 400))

where R is your rating and D is the difficulty rating of that kind of paperwork ('clean'
for valid papers, or the fault type, e.g. 'permit_seal'). After the decision both move:

    R += K  * (result - E)        result is 1 if you were right, 0 if not
    D -= K' * (result - E)

So the game learns two things at once: how good you are, and which forgeries actually
fool you (it does not trust the starting guesses below for long).

The director then aims every entrant at a target success chance of about 75%, the zone
where a game feels tense but fair:
  - better inspectors see more forgeries (the fault rate scales with R),
  - each fault type is picked with a weight that peaks where E is near the target,
  - "subtlety" (0..1) makes forgeries closer to the truth: a permit that expired
    yesterday, one swapped letter in a name, a height off by 12 cm instead of 24.
"""
import math

START = 1000.0
TARGET = 0.75          # aim for this chance of a correct decision
K_PLAYER = 28.0
K_ITEM = 14.0

# first guesses at how hard each kind of paperwork is to judge (the ratings learn from play)
ITEM_START = {
    'clean': 940,                 # valid papers: the risk is denying them by mistake
    'passport_expired': 880, 'missing_doc': 840, 'workpass_missing': 860,
    'bad_city': 1000, 'wrong_photo': 1020, 'underage': 1080,
    'permit_expired': 960, 'workpass_expired': 980,
    'permit_name': 1040, 'id_name': 1040, 'workpass_name': 1060,
    'permit_passno': 1100, 'id_dob': 1120, 'id_district': 1080, 'id_height': 1000, 'permit_weight': 1040,
    'permit_seal': 1140, 'workpass_seal': 1160,
}

BANDS = [(950, 'TRAINEE'), (1050, 'JUNIOR INSPECTOR'), (1180, 'INSPECTOR'),
         (1320, 'SENIOR INSPECTOR'), (99999, 'CHIEF INSPECTOR')]


def expect(r_player, d_item):
    return 1.0 / (1.0 + 10 ** ((d_item - r_player) / 400.0))


class Director:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.r = START
        self.items = dict(ITEM_START)
        self.seen = {}                     # item -> (decisions, correct)
        self.history = [START]             # rating after every decision
        self.day_start = START

    # ------------------------------------------------------------------ learning
    def expect(self, item):
        return expect(self.r, self.items.get(item, START))

    def update(self, item, correct):
        """One decision on paperwork of kind `item` ('clean' or a fault type)."""
        e = self.expect(item)
        o = 1.0 if correct else 0.0
        # waving through valid papers says little about skill: it moves your rating less
        self.r += K_PLAYER * (0.35 if item == 'clean' else 1.0) * (o - e)
        self.items[item] = self.items.get(item, START) - K_ITEM * (o - e)
        n, c = self.seen.get(item, (0, 0))
        self.seen[item] = (n + 1, c + int(correct))
        self.history.append(self.r)
        return e

    # ------------------------------------------------------------------ steering
    def catch_chance(self):
        """Your expected chance of catching a forgery, averaged over every kind of fault."""
        faults = [k for k in self.items if k != 'clean']
        return sum(self.expect(k) for k in faults) / len(faults)

    def fault_rate(self, base):
        """More forgeries when you catch them easily, fewer when they slip past you."""
        if not self.enabled:
            return base
        k = 1.0 + 2.0 * (self.catch_chance() - TARGET)
        return max(0.25, min(0.75, base * k))

    def fault_weights(self, faults):
        """Pick weights for the applicable fault types: highest where E is near the target."""
        if not self.enabled:
            return [1.0] * len(faults)
        return [math.exp(-((self.expect(f) - TARGET) / 0.14) ** 2) + 0.08 for f in faults]

    def subtlety(self):
        """0 = blatant forgeries, 1 = forgeries a hair away from the truth."""
        if not self.enabled:
            return 0.5
        return max(0.0, min(1.0, 0.5 + 2.5 * (self.catch_chance() - TARGET)))

    # ------------------------------------------------------------------ reporting
    def band(self):
        return next(name for top, name in BANDS if self.r < top)

    def hardest(self, n=3):
        """The kinds of forgery that have fooled you most (by learned difficulty)."""
        seen = [k for k in self.items if k != 'clean' and self.seen.get(k, (0, 0))[0] > 0]
        return sorted(seen, key=lambda k: -self.items[k])[:n]
