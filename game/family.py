"""Your family at home: each night you choose to pay for food, heating and medicine.

Rules for each living member, applied when you go to sleep:
  - Sick and no medicine bought for them  -> they die.
  - Sick and medicine bought              -> they recover.
  - No food tonight -> hunger +1 (food resets it). No heating -> cold +1 (heating resets it).
  - hunger + cold reaching their limit -> they fall sick (and need medicine the next night).
    Limits come from settings.FAMILY_LIMITS (spouse, son, mother); the mother is the frailest.
You lose when every member has died.

Each evening may also bring a home event (EVENTS): an extra bill, an optional purchase that
protects someone, or a small kindness.
"""
from settings import T

NAMES = ['SPOUSE', 'SON', 'MOTHER']

# Home events. 'item': optional purchase (label, cost). 'miss': what happens if it is not bought
# (name -> (hunger|cold, +points)). 'fee': unavoidable cost. 'gift': name -> 'fed' / 'warm'.
EVENTS = [
    dict(key='coat', text='THE SON HAS OUTGROWN HIS WINTER COAT.', item=('WINTER COAT', 10),
         miss={'SON': ('cold', 1)}),
    dict(key='pills', text="MOTHER'S HEART PILLS HAVE RUN OUT.", item=('HEART PILLS', 10),
         miss={'MOTHER': ('cold', 1)}),
    dict(key='rent', text='THE LANDLORD RAISES THE RENT. PAY 5 MORE TONIGHT.', fee=5),
    dict(key='window', text='A WINDOW IS BROKEN. THE FLAT IS FREEZING.', item=('GLASS PANE', 8),
         miss={'SPOUSE': ('cold', 1), 'SON': ('cold', 1), 'MOTHER': ('cold', 1)}),
    dict(key='bread', text='A NEIGHBOUR SHARES SOME BREAD WITH MOTHER.', gift={'MOTHER': 'fed'}),
    dict(key='quiet', text='A QUIET EVENING AT HOME.'),
]


# events forced by your reputation (not in the random pool)
BRICK = dict(key='brick', text='A BRICK THROUGH THE WINDOW. ON THE WALL: "TRAITOR". THE OPEN GATE IS ANGRY.',
             item=('GLASS PANE', 8), miss={'SPOUSE': ('cold', 1), 'SON': ('cold', 1), 'MOTHER': ('cold', 1)})
SOUP = dict(key='soup', text='NEIGHBOURS SAY YOU ARE KIND AT THE BORDER. THEY BRING HOT SOUP.',
            gift={'SPOUSE': 'fed', 'SON': 'fed', 'MOTHER': 'fed'})


def make_family():
    return [dict(name=n, limit=lim, hunger=0, cold=0, sick=False, alive=True)
            for n, lim in zip(NAMES, T.FAMILY_LIMITS)]


def alive(family):
    return [m for m in family if m['alive']]


def sick(family):
    return [m for m in family if m['alive'] and m['sick']]


def pick_event(rng, day):
    if day == 1:
        return EVENTS[-1]                       # the first evening is quiet
    return rng.choice(EVENTS)


def status(m):
    """(text, colour key) for the evening screen."""
    if not m['alive']:
        return 'DEAD', 'dead'
    if m['sick']:
        return 'SICK - NEEDS MEDICINE', 'bad'
    worries = [w for w, v in (('HUNGRY', m['hunger']), ('COLD', m['cold'])) if v]
    if worries:
        return ' AND '.join(worries), 'warn'
    return 'FINE', 'ok'


def condition(m):
    """0 fine .. 1 at their limit, 2 sick, 3 dead (for the photo in the booth)."""
    if not m['alive']:
        return 3
    if m['sick']:
        return 2
    return min(1.0, (m['hunger'] + m['cold']) / max(1, m['limit']))


def resolve_night(family, food, heat, medicine, event=None, event_bought=False):
    """Apply one night. medicine: set of member names who got medicine. Returns report lines."""
    report = []
    event = event or {}
    gift = event.get('gift', {})
    miss = {} if event_bought else event.get('miss', {})
    for m in family:
        if not m['alive']:
            continue
        name = m['name']
        if m['sick']:
            if name in medicine:
                m['sick'] = False
                report.append(f'{name} TOOK THE MEDICINE AND RECOVERED.')
            else:
                m['alive'] = False
                report.append(f'{name} DIED IN THE NIGHT.')
                continue
        fed = food or gift.get(name) == 'fed'
        warm = heat or gift.get(name) == 'warm'
        m['hunger'] = 0 if fed else m['hunger'] + 1
        m['cold'] = 0 if warm else m['cold'] + 1
        if name in miss:
            what, pts = miss[name]
            m[what] += pts
        if m['hunger'] + m['cold'] >= m['limit']:
            m['sick'] = True
            why = ' AND '.join(w for w, v in (('HUNGER', m['hunger']), ('COLD', m['cold'])) if v)
            report.append(f'{name} FELL SICK FROM {why}.')
        elif m['hunger'] or m['cold']:
            report.append(f'{name} IS ' + ' AND '.join(
                w for w, v in (('HUNGRY', m['hunger']), ('COLD', m['cold'])) if v) + '.')
    if not report:
        report.append('THE FAMILY IS WARM AND FED.')
    return report
