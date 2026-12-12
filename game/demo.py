"""Demo mode: a guided tour of the whole game, for showing it to people.

Press F5 on the title screen. From then on F5 is the only key you need to remember: each press
sets up the next moment (calls the right person, skips to the right time, plays the filler
entrants for you) and a card in the corner says what to do and what to tell the audience.
You still do the interesting parts yourself: stamping, asking the computer, catching forgeries.

    F5  next step (between days: through the report, the evening and the night)
    F6  decide for me: the person at the window gets the right decision
    F7  hide / show the card

The clock is frozen while the demo runs (no rush), except while waiting for the day 3 attack.
"""
from settings import T

# fiddly forgeries the demo lets slip through, to give the forgers a blind spot to aim at
PLANT = 'id_height'


def _ready_booth(g):
    """Briefing over, shutter open, morning card away: ready to call someone."""
    g.tutor = None
    g.tut_done = True
    g.shut = False
    g.changes_open = False
    g.paused = False


def _call(force=None):
    def setup(g):
        _ready_booth(g)
        g.force = force
        g.call_next()
    return setup


def _briefing(g):
    if g.shut:
        g.pull_lever()                           # the chief walks up once the shutter opens


def _adversary(g):
    _call('adversary')(g)


def _auto(mode, n):
    def setup(g):
        _ready_booth(g)
        g.auto = dict(mode=mode, left=n, total=n, t=0.0)
    return setup


def _paper(g):
    _ready_booth(g)
    if g.newspaper not in g.docs:
        g.toggle_booth_doc(g.newspaper)


def _attack(g):
    _ready_booth(g)
    if g.attack != 'pending':
        return
    short = shortfall(g)
    if short > 0:                                # the attack ends the shift: earn tonight's bills first
        g.auto = dict(mode='pre_attack', left=short, total=short, t=0.0)
        g.say('SYS', 'DEMO: A FEW MORE PEOPLE BEFORE 14:00.')
    else:
        _to_attack(g)


def _to_attack(g):
    g.clock = (T.ATTACK_AT - 5 - 360) / 720 * g.day_len
    g.demo_clock = True                          # let time run up to 14:00


def _chief(g):
    _ready_booth(g)
    g.chief_visit()


def _final(g):
    _call('final')(g)


# ---------------------------------------------------------------- what the card says
def _flaw(g):
    e = g.entrant
    if e is None or g.phase not in ('enter', 'wait'):
        return []
    if e.valid:
        return ['THEIR PAPERS ARE ACTUALLY FINE.']
    return ['THE REAL FLAW: ' + (e.reason or 'A BANNED NATION')]


def _blind_target(g):
    e = g.entrant
    if e is None or g.phase not in ('enter', 'wait') or e.valid:
        return []
    from ai import attention as AT
    key = AT.FAULT_SLOT.get(e.fault)
    lab = AT.LABELS[AT.INDEX[key]] if key else '?'
    return [f'IT HIDES IN {lab} - WHERE FORGERIES GOT PAST YOU.', 'CATCH IT THIS TIME.']


def _attack_state(g):
    if g.attack == 'pending':
        return ['THE CLOCK IS RUNNING TO 14:00...']
    if g.attack == 'running':
        return ['NOW: CLICK THE RIFLE ON THE DESK (OR [A]),', 'AIM, CLICK TO FIRE. THE GUARDS ONLY MISS.',
                'OR CLOSE THE SHUTTER [L] AND LET HIM GO.']
    if g.attack in ('stopped', 'boom'):
        return ['THE CHECKPOINT IS LOCKED DOWN:', 'THE DAY ENDS BY ITSELF.']
    return ['YOU DETAINED THE MESSENGER: THE ATTACK IS OFF. F5 ENDS THE DAY.']


# (day, title, setup, things to do (strings or functions of the game), things to say)
STEPS = [
    (1, 'THE CHIEF INSPECTOR', _briefing,
     ['PRESS N TO HEAR HIM OUT. AT 5/15 HE INTRODUCES', 'THE MINISTRY COMPUTER. F5 SKIPS THE REST.'],
     ['1991. YOU WORK THE BORDER BOOTH OF VELMORA.', 'EVERY PAPER MATTERS: YOUR FAMILY LIVES ON YOUR PAY.']),
    (1, 'THE MINISTRY COMPUTER', _call(),
     ['PRESS M: THE BAR TOP-LEFT SCANS THE PAPERS.', 'CLICK THE BAR TO OPEN THE TERMINAL.',
      'TAB, PASSPORT UNDER A STAMP, CLICK IT, DRAG', 'THE PAPERS BACK TO THE WINDOW.'],
     ['A NEURAL NET: 21 NOISY MACHINE READINGS, TRAINED', 'ON 900 ARCHIVED ENTRANTS. IT KEEPS LEARNING.']),
    (1, 'GEORGIO', _call('gio'),
     ['A PASSPORT DRAWN IN PENCIL. STAMP IT -', 'APPROVE FOR A CHEER FROM THE LINE, OR DENY.'],
     ['HE WANTS TO REACH HIS SISTER\'S WEDDING.', 'HE COMES BACK EVERY DAY UNTIL YOU DECIDE.']),
    (2, 'THE OPEN GATE', _call('contact'),
     ['FORGED PERMIT AND A NOTE. CLICK THE NOTE.', 'APPROVE TO HELP THE REBELS, OR DETAIN [D].'],
     ['THE RESISTANCE WANTS YOUR HELP. THE MINISTRY', 'WANTS THEM CAUGHT. BOTH ARE WATCHING YOU.']),
    (2, 'MIRKO THE SMUGGLER', _call('mirko'),
     [_flaw, 'CATCH HIM OR WAVE HIM THROUGH.'],
     ['SAME FACE EVERY DAY, A NEW TRICK EACH TIME.', 'HE REMEMBERS WHAT YOU DID.']),
    (2, 'A BRIBE', _call('bribe'),
     ['AN ENVELOPE ON THE DESK. KEEP IT = TAKE IT.', 'DRAG IT BACK TO THE WINDOW = REFUSE.'],
     ['SOME ENVELOPES ARE MINISTRY INTEGRITY TESTS.', 'THE MORE YOU TAKE, THE LIKELIER THE NEXT IS ONE.']),
    (2, 'A BLIND SPOT FORMS', _auto('plant', 2),
     ['WATCH: TWO FORGED ID HEIGHTS GET WAVED', 'THROUGH. (AUTOMATIC)'],
     ['EVERY FORGERY HIDES IN ONE FIELD. MISS IT,', 'AND THE FORGERS LEARN WHERE YOU ARE WEAK.']),
    (2, 'AIMED AT YOUR BLIND SPOT', _call('blindspot'),
     [_blind_target],
     ['A NETWORK LEARNED WHICH FIELDS YOU MISS, AND', 'FOR WHOM. THE FORGERS AIM THEIR WORK THERE.']),
    (2, 'LEANING ON THE MACHINE', _auto('follow', 5),
     ['WATCH: FIVE PEOPLE, DECIDED EXACTLY', 'AS THE COMPUTER SAYS. (AUTOMATIC)'],
     ['SEE "YOU LEAN" RISE UNDER THE TERMINAL.', 'THE FORGERS WATCH WHO DOES YOUR THINKING.']),
    (2, 'BUILT TO FOOL THE COMPUTER', _adversary,
     ['PRESS M: IT SHOULD SAY APPROVE, CONFIDENTLY.', _flaw, 'FIND IT WITH INSPECT [SPACE], THEN DENY.'],
     ['THE FORGERS OWN A COPY OF THE PROGRAM. THEY', 'RE-FORGE UNTIL IT IS FOOLED - JUST BARELY WRONG.']),
    (2, 'THE CHIEF COMES BACK', _chief,
     ['PRESS N FOR EACH LINE.', 'HE READS YOU YOUR FILE.'],
     ['NO GRAPHS, NO MENUS: THE CHIEF TELLS YOU WHAT', 'THE FORGERS\' NETWORKS LEARNED ABOUT YOU.']),
    (3, 'THE MORNING PAPER', _paper,
     ['READ THE HEADLINES. SCROLL WITH THE WHEEL.', 'DRAG THE PAPER BACK TO THE BOOTH TO PUT IT AWAY.'],
     ['IF YOU LEANED ON THE COMPUTER, THE PAPER SAYS', 'ITS PROGRAM IS FOR SALE IN THE CAMP.']),
    (3, 'A NOTE FROM THE OPEN GATE', _call('contact'),
     ['READ THE NOTE: A FRIEND CROSSES THE WIRE AT 14:00.', 'DETAIN HIM TO STOP IT, OR LET HIM GO.'],
     ['THIS DECIDES WHO RUNS THE BORDER TOMORROW.']),
    (3, '14:00', _attack,
     [_attack_state],
     ['THE MINISTRY OR THE OPEN GATE. F2 THEN 8 FLIPS', 'THE METERS IF YOU WANT THE OTHER ENDING.']),
    (4, 'THE LAST CHOICE', _final,
     ['READ THE NOTE AND DECIDE.', 'NO RULE COVERS THIS ONE: NO CITATION EITHER WAY.'],
     ['THE NEW RULERS OF THE BORDER WANT SOMETHING.', 'YOUR ANSWER IS THE LAST LINE OF THE GAME.']),
]

BETWEEN = {   # cards for the screens between shifts
    'intro': ('MORNING', ['F5 STARTS THE DAY.'], ['EACH MORNING THE MINISTRY ISSUES NEW ORDERS.']),
    'report': ('THE SHIFT REPORT', ['F5: ON TO THE EVENING.'],
               ['GRADED BY THE MINISTRY. SEE "THE COMPUTER AND', 'YOUR BLIND SPOTS" - AND WHAT FOOLED YOU.']),
    'ledger': ('THE EVENING', ['F5 BUYS FOOD AND HEAT (AND MEDICINE)', 'IF YOU CAN, THEN SLEEPS.'],
               ['RENT, FOOD, HEAT, MEDICINE. A BAD DAY AT THE', 'DESK IS A HUNGRY NIGHT AT HOME.']),
    'night': ('THE NIGHT', ['F5: THE NEXT MORNING.'], ['WHAT THE NIGHT DID TO THE FAMILY.']),
    'end': ('THE END', ['T PAGES THROUGH: TIMELINE, THE COMPUTER,', 'BLIND SPOTS. F5 ENDS THE DEMO.'],
            ['THE TIMELINE REPLAYS THE RUN. THE LAST TWO PAGES', 'SHOW WHAT THE MACHINES LEARNED ABOUT YOU.']),
    'over': ('GAME OVER', ['F5 STARTS THE DEMO AGAIN.'], ['IT HAPPENS. THE MINISTRY IS NOT FORGIVING.']),
}


# ---------------------------------------------------------------- driving
def start(g):
    """F5 on the title screen: an easy run from day 1, guided."""
    import settings
    settings.apply('EASY')
    g.pick = 1
    g.begin_run()
    g.demo = dict(i=-1, hidden=False)
    g.demo_clock = False
    g.auto = None


def card(g):
    """(header, title, do lines, say lines) for the card, or None."""
    if not g.demo:
        return None
    if g.state in BETWEEN:
        title, do, say = BETWEEN[g.state]
        return (f'DEMO - DAY {g.day}', title, do, say)
    if g.state != 'play':
        return None
    i = g.demo['i']
    if i < 0:
        return ('DEMO', 'READY', ['F5 FOR THE FIRST STEP.'], [])
    day, title, _, do, say = STEPS[i]
    lines = []
    for d in do:
        lines += d(g) if callable(d) else [d]
    if g.auto:
        a = g.auto
        prog = f'AUTO-PLAYING {min(a["total"], a["total"] - a["left"] + 1)} OF {a["total"]}...'
        if a['mode'] == 'shift':
            return (f'DEMO - DAY {g.day}', 'THE REST OF THE SHIFT',
                    [prog, 'EARNING TONIGHT\'S RENT AND FOOD. THE DAY', 'ENDS BY ITSELF.'],
                    ['EACH CORRECT DECISION PAYS. MISTAKES COST.'], 'PLEASE WAIT')
        lines = [prog] + lines
    nxt = STEPS[i + 1] if i + 1 < len(STEPS) else None
    foot = 'F5: ' + (nxt[1] if nxt and nxt[0] == g.day else 'END THE SHIFT')
    return (f'DEMO {i + 1}/{len(STEPS)} - DAY {g.day}', title, lines, say, foot)


def next_step(g):
    """F5."""
    if g.auto:
        return g.toast('AUTO-PLAYING - ONE MOMENT')
    s = g.state
    if s == 'intro':
        g.start_day()
        nxt = g.demo['i'] + 1
        if nxt < len(STEPS) and STEPS[nxt][0] == g.day:      # straight into the day's first beat
            g.demo['i'] = nxt
            STEPS[nxt][2](g)
            g.changes_open = bool(g.changes)                 # keep the morning card (and the forgers'
        return                                               # intercepted note) up; a click puts it away
    if s == 'report':
        g.state = 'ledger'
        return
    if s == 'ledger':
        from game import family as F
        for key in ['food', 'heat'] + ['med:' + m['name'] for m in F.sick(g.family)] + ['event']:
            if not dict((k, on) for k, _, _, _, on in g.evening_items()).get(key, True):
                g.toggle_item(key)
        g.sleep()
        return
    if s == 'night':
        g.after_night()
        return
    if s in ('end', 'over'):
        stop = s == 'end'
        g.demo = None
        g.auto = None
        if stop:
            g.toast('DEMO OVER')
        else:
            g.state = 'title'
        return
    if s != 'play':
        return
    if g.entrant is not None:
        return g.toast('FINISH THIS PERSON FIRST - OR F6 TO DECIDE FOR YOU')
    if g.shift_over:
        return g.toast('THE SHIFT IS ENDING')
    if g.tutor:
        return g.toast('LET HIM FINISH - N FOR HIS NEXT LINE')
    if g.attack in ('stopped', 'boom'):
        return g.toast('THE CHECKPOINT IS LOCKING DOWN - THE DAY ENDS BY ITSELF')
    if g.demo_clock and g.attack in ('pending', 'running'):
        return g.toast('WAIT FOR 14:00' if g.attack == 'pending' else 'THE RUNNER IS LOOSE - SHOOT, OR LET HIM GO')
    g.demo_clock = False
    nxt = g.demo['i'] + 1
    if nxt >= len(STEPS) or STEPS[nxt][0] > g.day:
        short = shortfall(g)                                 # this day's beats are done
        if short > 0:                                        # first earn tonight's rent and food
            _ready_booth(g)
            g.auto = dict(mode='shift', left=short, total=short, t=0.0)
            g.say('SYS', 'DEMO: THE REST OF THE SHIFT PLAYS ITSELF.')
        else:
            end_shift(g)
        return
    g.demo['i'] = nxt
    STEPS[nxt][2](g)


def shortfall(g):
    """How many more correct decisions today pays for rent, food and heat (and medicine)."""
    from game import family as F
    st = g.st
    have = (g.balance + st['correct'] * T.PAY + st['bonus'] + st['bribes'] + st['reward'] + st['commend']
            - st['penalty'] - st['injury'] - st['audit'] - st['sting'])
    # tonight's home event and any audit are only decided at 18:00: budget for the worst
    # (an item to buy or a fee, and the auditor finding today's citations)
    risk = 10 + (T.AUDIT_FINE * st['citations'] if g.rep_level('ministry') == 'low' else 0)
    if g.attack == 'pending':
        risk += T.GLASS_BILL                     # the blast may put glass in your arm
    need = T.RENT + T.FOOD + T.HEAT + T.MEDICINE * len(F.sick(g.family)) + risk
    return max(0, min(16, -(-(need - have) // T.PAY) + 1)) if need > have else 0


def end_shift(g):
    g.clock = g.day_len
    g.say('SYS', 'DEMO: ENDING THE SHIFT.')


def _refuse_bribes(g):
    """Hand any envelope back (left on the desk it counts as taken, and some are Ministry stings)."""
    for d in [d for d in g.docs if d.owner == 'gift' and d.kind == 'bribe']:
        g.docs.remove(d)
        g.say('YOU', 'KEEP YOUR MONEY.')


def decide_for_me(g):
    """F6: the person at the window gets the right decision (approve good papers, deny bad)."""
    if g.state != 'play' or g.phase != 'wait' or g.entrant is None:
        return
    _refuse_bribes(g)
    e = g.entrant
    g.finalize('approve' if (e.valid or g.special or g.gio) else 'deny')


def update(g, dt):
    """The autoplayer: calls people, consults the computer, decides."""
    a = g.auto
    if not a or g.state != 'play' or g.paused:
        return
    if g.shift_over and g.entrant is None:                    # nobody left to call
        g.auto = None
        return
    if g.entrant is None and g.phase is None:
        if a['left'] <= 0:
            g.auto = None
            if a['mode'] == 'shift':
                end_shift(g)
            elif a['mode'] == 'pre_attack':
                _to_attack(g)
            else:
                g.toast('DONE - F5 FOR THE NEXT STEP')
            return
        _ready_booth(g)
        if a['mode'] == 'plant':
            g.force = 'fault:' + PLANT
        g.call_next()
        a['t'] = 0.0
        return
    if g.phase != 'wait':
        return
    a['t'] += dt
    e = g.entrant
    if a['mode'] in ('follow', 'shift', 'pre_attack') and a['t'] > 0.3 and g.scan is None \
            and not (g.special or g.gio or g.regular):
        g.query_computer()
    if a['t'] < (1.0 if a['mode'] in ('shift', 'pre_attack') else 2.2):
        return
    _refuse_bribes(g)
    if g.special or g.gio or g.regular:                       # a story moment: not ours to decide
        g.say('YOU', 'NOT TODAY. NEXT!' if g.gio or not e.valid else 'GO AHEAD.')
        g.finalize('deny' if g.gio or not e.valid else 'approve')
        return                                                # (and it doesn't count)
    if a['mode'] == 'follow' and g.scan and g.scan['p'] is not None:
        dec = 'deny' if g.scan['p'] >= 0.5 else 'approve'
    elif a['mode'] == 'plant':
        if e.fault != PLANT:                                  # someone else came (a returning entrant)
            g.say('YOU', 'APPROVED.' if e.valid else 'DENIED.')
            g.finalize('approve' if e.valid else 'deny')
            return                                            # doesn't count
        dec = 'approve'                                       # waved through: a miss
    else:
        dec = 'approve' if e.valid else 'deny'
    g.say('YOU', 'APPROVED.' if dec == 'approve' else 'DENIED.')
    g.finalize(dec)
    a['left'] -= 1
