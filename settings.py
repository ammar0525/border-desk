"""Every difficulty number in one place.

The title screen picks a preset (EASY / NORMAL / HARD); the game reads the live values from `T`.
To tune the game, edit the presets below.
"""
from types import SimpleNamespace

PRESETS = {
    'EASY': dict(
        DAY_SECONDS=250,       # real seconds for the 06:00-18:00 shift
        PAY=8,                 # credits per correct decision
        PENALTY=5,             # credits per citation after the free ones
        FREE_CITATIONS=3,      # warnings per day
        RENT=20, FOOD=10, HEAT=10, MEDICINE=20,
        FAMILY_LIMITS=(3, 3, 2),   # spouse, son, mother: missed food/heat nights before falling sick
    ),
    'NORMAL': dict(
        DAY_SECONDS=215, PAY=7, PENALTY=10, FREE_CITATIONS=2,
        RENT=25, FOOD=15, HEAT=15, MEDICINE=25,
        FAMILY_LIMITS=(2, 2, 1),
    ),
    'HARD': dict(
        DAY_SECONDS=195, PAY=7, PENALTY=15, FREE_CITATIONS=1,
        RENT=30, FOOD=15, HEAT=15, MEDICINE=30,
        FAMILY_LIMITS=(2, 1, 1),
    ),
}

# the same on every difficulty
COMMON = dict(
    START_BALANCE=0,
    DETAIN_BONUS=5,        # detaining a forger
    BRIBE=20,              # cash in an envelope from a desperate entrant
    BRIBE_CHANCE=0.30,     # chance that an entrant with bad papers offers one (day 2+)
    STING_CHANCE=0.15,     # chance that an envelope is a Ministry integrity test ...
    STING_STEP=0.20,       # ... rising with every bribe you have taken (they hear the rumours)
    STING_FINE=30,         # caught taking a test envelope: fined, and the money is seized
    STING_REWARD=10,       # handing a test envelope back: a small Ministry reward
    REBEL_REWARD=10,       # Ministry reward for detaining an Open Gate contact
    ALARM_REWARD=30,       # Ministry reward for stopping the day 3 attack
    LOCKDOWN_PAY=25,       # day 3: the Ministry pays the hours lost to the lockdown (if you sided with it)
    GLASS_BILL=15,         # doctor's bill if the blast hits an open booth window
    ATTACK_AT=14 * 60,     # day 3: minute of the day the attack happens (14:00)
    # reputation: three meters (MINISTRY, OPEN GATE, PEOPLE), shown from -5 to +5
    REP_HIGH=2,            # at or above: the meter starts helping you
    REP_LOW=-2,            # at or below: it starts hurting you
    COMMENDATION=10,       # Ministry high: bonus pay each evening
    AUDIT_FINE=10,         # Ministry low: fine per wrong decision the auditor finds
    STONE_BILL=5,          # People low: a stone through the open booth window
    RETURN_CHANCE=0.35,    # chance per call that someone you turned away comes back
)
# how each decision moves the meters
REP_MOVES = dict(
    citation=('ministry', -0.5),       # the Ministry notices mistakes
    detain_ok=('ministry', +0.5),      # ... and detentions of real forgers
    approve=('people', +0.34),         # the line sees people get through
    deny_bad=('people', -0.15),        # turning people away, even rightly, sours the crowd
    deny_good=('people', -1.0),        # turning away someone with good papers
    detain=('people', -1.0),           # dragging someone off in front of the line
    bribe=('people', -1.0),            # everyone saw the envelope
    refuse=('people', +0.5),           # ... or saw you hand it back
    refuse_ministry=('ministry', +0.5),  # the Ministry hears about honest officers too
)

ORDER = ['EASY', 'NORMAL', 'HARD']
T = SimpleNamespace()


def apply(name):
    T.NAME = name
    for k, v in {**COMMON, **PRESETS[name]}.items():
        setattr(T, k, v)


apply('NORMAL')
