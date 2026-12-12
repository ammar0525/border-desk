"""Game data, entrant generation (truth first, then faults) and the rule engine."""
import datetime as dt
import random

HOME = 'VELMORA'
BANNED = 'DRASSK'          # nationality filter added on day 3

COUNTRIES = {
    'VELMORA': dict(cities=['HALVEN', 'TORVIK', 'MERECH'], fake=['VOSKA', 'LINDRA'],
                    color=(0.16, 0.32, 0.22),
                    last=['VOLKAN', 'MERIK', 'SOREL', 'TALVO', 'BRANEK', 'KOSTA', 'HALDEN', 'ORVIK']),
    'DRASSK': dict(cities=['KOLV', 'ZERAN', 'OSTRIM'], fake=['PELLE', 'VARNO'],
                   color=(0.42, 0.12, 0.14),
                   last=['DRAZEK', 'KOLVIN', 'ZARANOV', 'STROM', 'VESK', 'RUDAK', 'MALEK']),
    'CORVAIN': dict(cities=['LUSSE', 'BRAMEL', 'SAINT ODO'], fake=['MIRANT', 'DOUVE'],
                    color=(0.16, 0.22, 0.45),
                    last=['LAURENT', 'BRISSE', 'DUMONT', 'VALLE', 'CORBET', 'ARNAUD', 'FERRAND']),
    'HOLLIN': dict(cities=['ASHMARK', 'DUNHOLT', 'WYLE'], fake=['CRESSBY', 'TARNLEY'],
                   color=(0.40, 0.28, 0.14),
                   last=['ASHBY', 'CROWE', 'FENN', 'HOLT', 'MARLOW', 'WREN', 'BARROW']),
    'TESHAR': dict(cities=['AMRUN', 'QADIS', 'SEFRA'], fake=['ZUMAR', 'OLBEK'],
                   color=(0.12, 0.36, 0.38),
                   last=['AMARI', 'QASSEM', 'NADIR', 'SEFAR', 'TAHIR', 'ZEMAN', 'RASHED']),
}
NATION_ORDER = ['VELMORA', 'DRASSK', 'CORVAIN', 'HOLLIN', 'TESHAR']

FIRST_M = ['ANTON', 'BORIS', 'CASIMIR', 'DMITRI', 'EMIL', 'FELIX', 'GREGOR', 'HUGO', 'IVAN',
           'JONAS', 'KAREL', 'LUKAS', 'MATEJ', 'NIKOLAI', 'OTTO', 'PAVEL', 'RADEK', 'STEFAN',
           'TOMAS', 'VIKTOR', 'YURI', 'ARMAND', 'OMAR']
FIRST_F = ['ADA', 'BEATA', 'CLARA', 'DANA', 'ELENA', 'FRIDA', 'GALINA', 'HANA', 'IRENA', 'JANA',
           'KLARA', 'LENA', 'MARTA', 'NADIA', 'OLGA', 'PETRA', 'RENATA', 'SOFIA', 'TANYA', 'VERA',
           'ZOFIA', 'LEILA', 'MIRA']
DISTRICTS = ['NORTH', 'EAST', 'RIVER', 'OLD TOWN', 'HARBOR', 'HILLS']
FAKE_DISTRICTS = ['SOUTH', 'WEST', 'LAKESIDE', 'NEW TOWN', 'PORT', 'VALLEY']   # sound right, don't exist
FIELDS = ['CONSTRUCTION', 'MINING', 'FARMING', 'MEDICINE', 'FACTORY', 'TEACHING', 'TRANSPORT']

SEALS = {
    'ADMISSION': dict(name='MINISTRY OF ADMISSION', doc='ENTRY PERMIT',
                      valid=[(6, 'dot'), (8, 'ring')],
                      forged=[(7, 'dot'), (6, 'ring'), (5, 'square'), (8, 'dot')]),
    'LABOUR': dict(name='MINISTRY OF LABOUR', doc='WORK PASS',
                   valid=[(5, 'ring'), (4, 'square')],
                   forged=[(6, 'square'), (5, 'dot'), (4, 'ring'), (5, 'square')]),
}

DAY_DATES = {1: dt.date(1991, 3, 4), 2: dt.date(1991, 3, 5), 3: dt.date(1991, 3, 6),
             4: dt.date(1991, 3, 7)}       # day 4: the epilogue shift

# Day 4 (epilogue): who runs the border depends on your ending. REGIME is set by the game.
REGIME = None
REGIMES = {
    'gate': dict(
        title='THE GATE IS OPEN', rule_day=1, bans=[],
        rules=[(4, 'COMMITTEE: PASSPORT IS ENOUGH', None, None), (4, 'BAN ON ' + 'DRASSK' + ' LIFTED', None, None)],
        bulletin=["THE OPEN GATE NOW RUNS THE CHECKPOINT.", "ORDERS OF THE PEOPLE'S COMMITTEE:",
                  "- A VALID PASSPORT IS ALL ANYONE NEEDS.", "  PERMITS, ID CARDS AND WORK PASSES",
                  "  NO LONGER MATTER.", "- THE BAN ON DRASSK IS LIFTED.", "",
                  "FINAL SHIFT: 06:00 - 18:00."]),
    'hero': dict(
        title='MARTIAL LAW', rule_day=3, bans=['DRASSK'],
        rules=[(4, 'MARTIAL LAW: NO VISIT/TRANSIT', 'martial', None)],
        bulletin=["THE MINISTRY HAS DECLARED MARTIAL LAW.", "- EVERY RULE OF DAY 3 STILL APPLIES.",
                  "- NO VISITORS. NO TRANSIT.", "  ONLY CITIZENS, AND WORKERS WITH A",
                  "  VALID WORK PASS, MAY ENTER.", "", "FINAL SHIFT: 06:00 - 18:00."]),
    'grey': dict(
        title='BUSINESS AS USUAL', rule_day=3, bans=['DRASSK', 'HOLLIN'],
        rules=[(4, 'NO ENTRY: CITIZENS OF HOLLIN', 'ban', 'HOLLIN')],
        bulletin=["NOTHING HAS CHANGED.", "- EVERY RULE OF DAY 3 STILL APPLIES.",
                  "- NEW: NO ENTRY FOR CITIZENS OF HOLLIN.", "", "THE LINE IS AS LONG AS EVER.", "",
                  "FINAL SHIFT: 06:00 - 18:00."]),
}
REGIMES['double'] = REGIMES['grey']


def rule_day(day):
    """Which day's rulebook applies: the epilogue keeps day 1 or day 3 rules."""
    return REGIMES[REGIME]['rule_day'] if day >= 4 and REGIME else day


def bans(day):
    if day >= 4 and REGIME:
        return REGIMES[REGIME]['bans']
    return [BANNED] if day >= 3 else []

# (day introduced, text, kind, value) -- text kept within 30 characters
RULES = [
    (1, 'PASSPORT REQUIRED', 'req', 'passport'),
    (1, 'PASSPORT MUST BE CURRENT', None, None),
    (1, 'ISSUING CITY MUST BE VALID', None, None),
    (1, 'PHOTO MUST MATCH ENTRANT', None, None),
    (1, 'ENTRANTS MUST BE 18 OR OLDER', None, None),
    (2, 'CITIZENS: ID CARD REQUIRED', 'req', 'idcard'),
    (2, 'ID HEIGHT MUST MATCH ENTRANT', None, None),
    (2, 'ID DISTRICT MUST BE ON THE MAP', None, None),
    (2, 'FOREIGNERS: ENTRY PERMIT REQ.', 'req', 'permit'),
    (2, 'PERMIT NEEDS A VALID SEAL', None, None),
    (2, 'DOCS MUST MATCH AND BE CURRENT', None, None),
    (3, 'NO ENTRY: CITIZENS OF ' + BANNED, 'ban', BANNED),
    (3, 'WORKERS: WORK PASS REQUIRED', 'req', 'workpass'),
    (3, 'PERMIT WEIGHT MUST MATCH SCALE', None, None),
]

BULLETINS = {
    1: ["THE VELMORA CHECKPOINT OPENS TODAY.",
        "EVERY ENTRANT MUST PRESENT A PASSPORT.",
        "CHECK: EXPIRY DATE, ISSUING CITY (SEE",
        "RULEBOOK REGIONS), PHOTO AND AGE.",
        "ENTRANTS MUST BE 18 OR OLDER.",
        "",
        "PAY: {PAY} CREDITS PER CORRECT DECISION.",
        "RENT: {RENT} EACH NIGHT. FOOD {FOOD}, HEAT {HEAT},",
        "MEDICINE {MEDICINE}. YOUR FAMILY IS COUNTING ON YOU."],
    2: ["NEW DOCUMENTS IN EFFECT:",
        "- CITIZENS OF VELMORA: ID CARD",
        "  (NAME, BIRTH DATE, HEIGHT).",
        "- FOREIGNERS: ENTRY PERMIT WITH A",
        "  VALID MINISTRY OF ADMISSION SEAL.",
        "",
        "ENTRANTS WITH MISMATCHED IDENTITY OR",
        "FORGED SEALS MAY BE DETAINED (+{DETAIN_BONUS})."],
    3: ["SMUGGLING ALERT AND BORDER NOTICE:",
        "- ENTRY PERMITS NOW LIST WEIGHT.",
        "  COMPARE IT WITH THE BOOTH SCALE.",
        "- WORKERS NEED A WORK PASS SEALED BY",
        "  THE MINISTRY OF LABOUR.",
        "- NO ENTRY FOR CITIZENS OF " + BANNED + ".",
        "",
        "THE CAMP IS RESTLESS. STAY ALERT."],
}
# BULLETINS lines may name difficulty values as {PAY}, {RENT} ...: format them with settings.T

DETAINABLE = {'name', 'passno', 'dob', 'photo', 'weight', 'seal'}

FAULTS_BY_DAY = {
    1: ['passport_expired', 'bad_city', 'wrong_photo', 'underage'],
    2: ['missing_doc', 'permit_expired', 'permit_name', 'permit_passno', 'permit_seal',
        'id_name', 'id_dob', 'id_height', 'id_district'],
    3: ['permit_weight', 'workpass_missing', 'workpass_expired', 'workpass_name', 'workpass_seal'],
    4: [],
}
FAULT_RATE = {1: 0.55, 2: 0.48, 3: 0.50, 4: 0.45}
DIRECTOR = None        # the adaptive-difficulty director (ai/director.py) while a game is running


def age_on(dob, today):
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

ALNUM = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


def fmt_date(d):
    return d.strftime('%Y.%m.%d')


# ----------------------------------------------------------------- faces
MALE_HAIR = ['bald', 'short', 'crew', 'side']
FEMALE_HAIR = ['long', 'bun', 'bob', 'short']


def random_face(rng, sex):
    return dict(
        skin=rng.randrange(6),
        hair=rng.choice(MALE_HAIR if sex == 'M' else FEMALE_HAIR),
        hair_col=rng.randrange(6),
        head_w=rng.uniform(0.86, 1.05),
        eye_gap=rng.uniform(0.85, 1.15),
        brow=rng.random() < 0.4,
        nose=rng.uniform(0.8, 1.25),
        mouth=rng.uniform(0.7, 1.2),
        beard=rng.choice(['none', 'none', 'none', 'mustache', 'full', 'stubble']) if sex == 'M' else 'none',
        glasses=rng.random() < 0.25,
    )


def different_face(rng, face, sex):
    """A clearly different person of the same sex."""
    while True:
        f = random_face(rng, sex)
        diffs = sum([f['hair'] != face['hair'], f['hair_col'] != face['hair_col'],
                     f['glasses'] != face['glasses'], abs(f['skin'] - face['skin']) >= 2,
                     f['beard'] != face['beard']])
        if diffs >= 2:
            return f


# ------------------------------------------------------------- mutations
def alter_name(rng, name, nation, sex, subtle=False):
    """A wrong name. subtle: a single letter added, swapped or changed in the surname."""
    last, first = name.split(', ')
    for _ in range(20):
        mode = 2 if subtle else rng.randrange(2)
        if mode == 0:
            new_last = rng.choice(COUNTRIES[nation]['last'])
            cand = f'{new_last}, {first}'
        elif mode == 1:
            new_first = rng.choice(FIRST_M if sex == 'M' else FIRST_F)
            cand = f'{last}, {new_first}'
        else:
            s = list(last)
            i = rng.randrange(1, len(s))
            op = rng.randrange(3)
            if op == 0:
                s.insert(i, s[i - 1])
            elif op == 1 and i < len(s) - 1:
                s[i], s[i + 1] = s[i + 1], s[i]
            else:
                s[i] = rng.choice('AEIOUY')
            cand = f"{''.join(s)}, {first}"
        if cand != name:
            return cand
    return name + 'A'


def make_passno(rng):
    return ''.join(rng.choice(ALNUM) for _ in range(5)) + '-' + ''.join(rng.choice(ALNUM) for _ in range(5))


def alter_passno(rng, p, subtle=False):
    """A wrong passport number: one character off (subtle) or two."""
    s = list(p)
    idx = [i for i in range(len(s)) if s[i] != '-']
    for i in rng.sample(idx, 1 if subtle else 2):
        s[i] = rng.choice([c for c in ALNUM if c != s[i]])
    return ''.join(s)


# ------------------------------------------------------------- entrants
class Entrant:
    def __init__(self, truth, docs, fault):
        self.truth = truth
        self.docs = docs
        self.fault = fault
        self.valid = True
        self.reason = ''


def make_entrant(day, rng, person=None):
    """A new entrant. person: an earlier entrant's identity (they come back with new papers)."""
    today = DAY_DATES[day]
    weights = [34, 14, 18, 17, 17]
    nation = rng.choices(NATION_ORDER, weights)[0]
    citizen = nation == HOME
    sex = rng.choice('MF')
    first = rng.choice(FIRST_M if sex == 'M' else FIRST_F)
    last = rng.choice(COUNTRIES[nation]['last'])
    name = f'{last}, {first}'
    dob = today - dt.timedelta(days=rng.randint(18 * 365, 72 * 365))
    height = rng.randint(152, 198) if sex == 'M' else rng.randint(150, 186)
    weight = max(45, min(115, int((height - 100) * rng.uniform(0.75, 1.15))))
    face = random_face(rng, sex)
    purpose = None
    if not citizen:
        purpose = rng.choices(['VISIT', 'TRANSIT', 'WORK'], [4, 3, 3 if day >= 3 else 2])[0]
    coat, passno = rng.randrange(6), make_passno(rng)
    if person:
        nation, sex, name, dob = person['nation'], person['sex'], person['name'], person['dob']
        height, weight, face = person['height'], person['weight'], person['face']
        coat, passno = person['coat'], person['passno']
        citizen = nation == HOME
        purpose = None if citizen else (person['purpose'] or 'VISIT')

    truth = dict(name=name, sex=sex, dob=dob, nation=nation, citizen=citizen, height=height,
                 weight=weight, face=face, purpose=purpose, coat=coat, passno=passno)

    def future():
        return today + dt.timedelta(days=rng.randint(15, 1100))

    docs ={'passport': dict(type='passport', nation=nation, name=name, dob=dob, sex=sex,
                             city=rng.choice(COUNTRIES[nation]['cities']), expiry=future(),
                             passno=truth['passno'], face=face)}
    if day >= 2:
        if citizen:
            docs['idcard'] = dict(type='idcard', name=name, dob=dob, height=height,
                                  district=rng.choice(DISTRICTS), face=face)
        else:
            docs['permit'] = dict(type='permit', name=name, passno=truth['passno'], purpose=purpose,
                                  duration=rng.choice(['2 DAYS', '14 DAYS', '1 MONTH', '3 MONTHS', '6 MONTHS']),
                                  weight=weight if day >= 3 else None, expiry=future(),
                                  seal=rng.choice(SEALS['ADMISSION']['valid']))
    if day >= 3 and purpose == 'WORK':
        docs['workpass'] = dict(type='workpass', name=name, field=rng.choice(FIELDS), expiry=future(),
                                seal=rng.choice(SEALS['LABOUR']['valid']))

    # ---- inject at most one fault (the adaptive director, if any, steers how often and how subtle)
    fault = None
    rate = DIRECTOR.fault_rate(FAULT_RATE[day]) if DIRECTOR else FAULT_RATE[day]
    subtle = rng.random() < (DIRECTOR.subtlety() if DIRECTOR else 0.5)

    def past():                                   # an expired date: subtle = only just expired
        return today - dt.timedelta(days=rng.randint(1, 20) if subtle else rng.randint(20, 700))

    if rng.random() < rate:
        # only faults the rulebook in force can catch (day 4 under the Open Gate keeps day 1 rules)
        rd = rule_day(day)
        pool = []
        for d in range(1, rd + 1):
            pool += FAULTS_BY_DAY[d]
        if rd == day:                             # favour the newest fault types a little
            pool += FAULTS_BY_DAY[day]
        applicable = []
        for f in pool:
            if f.startswith('permit') and 'permit' not in docs:
                continue
            if f.startswith('id_') and 'idcard' not in docs:
                continue
            if f.startswith('workpass') and 'workpass' not in docs:
                continue
            applicable.append(f)
        if DIRECTOR:
            fault = rng.choices(applicable, DIRECTOR.fault_weights(applicable))[0]
        else:
            fault = rng.choice(applicable)
        p = docs['passport']
        if fault == 'passport_expired':
            p['expiry'] = past()
        elif fault == 'bad_city':
            other = rng.choice([n for n in NATION_ORDER if n != nation])
            p['city'] = rng.choice(COUNTRIES[nation]['fake'] + [rng.choice(COUNTRIES[other]['cities'])])
        elif fault == 'wrong_photo':
            p['face'] = different_face(rng, face, sex)
        elif fault == 'underage':
            # 15-17 years old, sometimes only days short of 18
            young = today - dt.timedelta(days=18 * 365 + 4 - rng.randint(1, 25) if subtle
                                         else rng.randint(15 * 365 + 10, 17 * 365))
            while age_on(young, today) >= 18:
                young += dt.timedelta(days=3)
            truth['dob'] = young
            for doc in docs.values():
                if 'dob' in doc:
                    doc['dob'] = young
        elif fault == 'missing_doc':
            docs.pop('idcard' if citizen else 'permit', None)
        elif fault == 'permit_expired':
            docs['permit']['expiry'] = past()
        elif fault == 'permit_name':
            docs['permit']['name'] = alter_name(rng, name, nation, sex, subtle)
        elif fault == 'permit_passno':
            docs['permit']['passno'] = alter_passno(rng, truth['passno'], subtle)
        elif fault == 'permit_seal':
            docs['permit']['seal'] = rng.choice(SEALS['ADMISSION']['forged'])
        elif fault == 'id_name':
            docs['idcard']['name'] = alter_name(rng, name, nation, sex, subtle)
        elif fault == 'id_dob':
            d = dob
            while d == dob:
                d = dob + dt.timedelta(days=rng.choice([-1, 1]) * (
                    rng.randint(1, 28) if subtle else rng.choice([rng.randint(30, 400), 365 * rng.randint(1, 6)])))
            docs['idcard']['dob'] = d
        elif fault == 'id_district':
            docs['idcard']['district'] = rng.choice(FAKE_DISTRICTS)
        elif fault == 'id_height':
            docs['idcard']['height'] = height + rng.choice([-1, 1]) * (
                rng.randint(12, 16) if subtle else rng.randint(17, 24))
        elif fault == 'permit_weight':
            docs['permit']['weight'] = weight - (rng.randint(5, 8) if subtle else rng.randint(9, 14))
        elif fault == 'workpass_missing':
            docs.pop('workpass')
        elif fault == 'workpass_expired':
            docs['workpass']['expiry'] = past()
        elif fault == 'workpass_name':
            docs['workpass']['name'] = alter_name(rng, name, nation, sex, subtle)
        elif fault == 'workpass_seal':
            docs['workpass']['seal'] = rng.choice(SEALS['LABOUR']['forged'])

    e = Entrant(truth, docs, fault)
    e.valid, e.reason = validate(e, day)
    return e


def make_contact(day, rng):
    """An Open Gate contact: a foreigner whose permit carries a forged seal (detainable)."""
    for _ in range(400):
        e = make_entrant(day, rng)
        if e.fault == 'permit_seal' and not e.valid:
            return e
    e = make_entrant(day, rng)             # fallback: force the forgery
    if 'permit' in e.docs:
        e.docs['permit']['seal'] = rng.choice(SEALS['ADMISSION']['forged'])
        e.fault = 'permit_seal'
        e.valid, e.reason = validate(e, day)
    return e


# ----------------------------------------------------------- rule engine
def validate(e, day):
    """R(d): rules accumulate by day. Returns (valid, reason)."""
    today = DAY_DATES[day]
    rd = rule_day(day)
    v, why = _validate(e, rd, today)
    if v and day >= 4 and REGIME == 'hero' and not e.truth['citizen'] and e.truth['purpose'] != 'WORK':
        return False, 'MARTIAL LAW: NO VISITORS OR TRANSIT'
    if v and e.docs.get('passport') and e.docs['passport']['nation'] in bans(day):
        n = e.docs['passport']['nation']
        return False, f'CITIZENS OF {n} ARE BANNED FROM ENTRY'
    return v, why


def _validate(e, day, today):
    t, docs = e.truth, e.docs
    p = docs.get('passport')
    if p is None:
        return False, 'ENTRANT HAD NO PASSPORT'
    if p['expiry'] < today:
        return False, "ENTRANT'S PASSPORT HAD EXPIRED"
    if p['city'] not in COUNTRIES[p['nation']]['cities']:
        return False, 'PASSPORT WAS ISSUED IN AN INVALID CITY'
    if p['face'] != t['face']:
        return False, 'PASSPORT PHOTO DID NOT MATCH THE ENTRANT'
    if age_on(p['dob'], today) < 18:
        return False, 'ENTRANT WAS UNDER 18 YEARS OLD'
    if day >= 2:
        if t['citizen']:
            i = docs.get('idcard')
            if i is None:
                return False, 'CITIZEN DID NOT HAVE AN ID CARD'
            if i['name'] != p['name']:
                return False, 'NAME ON ID CARD DID NOT MATCH PASSPORT'
            if i['dob'] != p['dob']:
                return False, 'DATE OF BIRTH ON ID CARD DID NOT MATCH'
            if abs(i['height'] - t['height']) > 3:
                return False, 'HEIGHT ON ID CARD DID NOT MATCH ENTRANT'
            if i['district'] not in DISTRICTS:
                return False, 'ID CARD NAMED A DISTRICT THAT DOES NOT EXIST'
        else:
            m = docs.get('permit')
            if m is None:
                return False, 'FOREIGNER DID NOT HAVE AN ENTRY PERMIT'
            if m['expiry'] < today:
                return False, 'ENTRY PERMIT HAD EXPIRED'
            if m['name'] != p['name']:
                return False, 'NAME ON ENTRY PERMIT DID NOT MATCH'
            if m['passno'] != p['passno']:
                return False, 'PASSPORT NUMBER ON PERMIT DID NOT MATCH'
            if m['seal'] not in SEALS['ADMISSION']['valid']:
                return False, 'ENTRY PERMIT HAD A FORGED SEAL'
            if day >= 3 and m['weight'] != t['weight']:
                return False, 'ENTRANT WEIGHT DID NOT MATCH PERMIT'
    if day >= 3 and t['purpose'] == 'WORK':
        w = docs.get('workpass')
        if w is None:
            return False, 'WORKER DID NOT HAVE A WORK PASS'
        if w['expiry'] < today:
            return False, 'WORK PASS HAD EXPIRED'
        if w['name'] != p['name']:
            return False, 'NAME ON WORK PASS DID NOT MATCH'
        if w['seal'] not in SEALS['LABOUR']['valid']:
            return False, 'WORK PASS HAD A FORGED SEAL'
    return True, ''


# ---------------------------------------------------------- inspect mode
QA = {
    'name': ("YOUR NAME DOES NOT MATCH ACROSS DOCUMENTS.", "A CLERICAL ERROR. IT HAPPENS ALL THE TIME."),
    'passno': ("THE PASSPORT NUMBERS DO NOT MATCH.", "THEY MUST HAVE COPIED IT WRONG."),
    'dob': ("THE BIRTH DATES ARE DIFFERENT.", "I... DO NOT REMEMBER EXACTLY."),
    'photo': ("THIS PHOTO IS NOT YOU.", "IT IS AN OLD PHOTO. I HAVE CHANGED."),
    'height': ("YOUR HEIGHT DOES NOT MATCH YOUR ID.", "MAYBE I AM STANDING STRAIGHTER TODAY."),
    'weight': ("YOU WEIGH MORE THAN YOUR PERMIT SAYS.", "I HAD A VERY LARGE BREAKFAST."),
    'expiry': ("THIS DOCUMENT HAS EXPIRED.", "IT WAS VALID LAST WEEK! PLEASE."),
    'city': ("THAT CITY DOES NOT ISSUE PASSPORTS.", "IT IS A NEW OFFICE. VERY NEW."),
    'seal': ("THIS SEAL IS NOT GENUINE.", "IT IS REAL! I PAID GOOD MONEY FOR IT."),
    'district': ("THERE IS NO SUCH DISTRICT IN VELMORA.", "IT WAS RENAMED. EVERYONE CALLS IT THAT."),
    'req': ("YOU ARE MISSING A REQUIRED DOCUMENT.", "I DID NOT KNOW I NEEDED IT."),
    'ban': ("YOUR NATION IS BANNED FROM ENTRY.", "PLEASE. I HAVE TRAVELLED SO FAR."),
    'martial': ("UNDER MARTIAL LAW, NO VISITORS MAY ENTER.", "MARTIAL LAW? SINCE WHEN?"),
    'age': ("YOU ARE NOT 18. YOU CANNOT ENTER.", "I AM OLDER THAN I LOOK. REALLY."),
}

DOC_NAMES = {'passport': 'PASSPORT', 'idcard': 'ID CARD', 'permit': 'ENTRY PERMIT', 'workpass': 'WORK PASS'}


def compare(a, b, e, day):
    """Compare two inspect fields. Returns (status, topic, message).
    status: 'match' | 'mismatch' | 'none'."""
    today = DAY_DATES[day]
    ka, kb = a.kind, b.kind
    pair = {ka, kb}

    def get(k):
        return a if a.kind == k else b

    if ka == kb and ka in ('name', 'passno', 'dob'):
        if a.doc is b.doc:
            return 'none', None, 'SAME DOCUMENT'
        ok = a.value == b.value
        return ('match' if ok else 'mismatch'), ka, None
    if pair == {'photo', 'face'} or (ka == kb == 'photo' and a.doc is not b.doc):
        ok = a.value == b.value
        return ('match' if ok else 'mismatch'), 'photo', None
    if pair == {'height', 'chart'}:
        ok = abs(get('height').value - e.truth['height']) <= 3
        return ('match' if ok else 'mismatch'), 'height', None
    if pair == {'weight', 'scale'}:
        ok = get('weight').value == e.truth['weight']
        return ('match' if ok else 'mismatch'), 'weight', None
    if pair == {'dob', 'date'}:
        ok = age_on(get('dob').value, today) >= 18
        return ('match' if ok else 'mismatch'), 'age', None
    if pair == {'expiry', 'date'}:
        ok = get('expiry').value >= today
        return ('match' if ok else 'mismatch'), 'expiry', None
    if pair == {'city', 'citylist'}:
        city, nation = get('city').value
        if nation != get('citylist').value:
            return 'none', None, 'WRONG COUNTRY ENTRY'
        ok = city in COUNTRIES[nation]['cities']
        return ('match' if ok else 'mismatch'), 'city', None
    if pair == {'district', 'districtlist'}:
        ok = get('district').value in DISTRICTS
        return ('match' if ok else 'mismatch'), 'district', None
    if pair == {'seal', 'sealref'}:
        auth, design = get('seal').value
        if auth != get('sealref').value:
            return 'none', None, 'DIFFERENT MINISTRY'
        ok = design in SEALS[auth]['valid']
        return ('match' if ok else 'mismatch'), 'seal', None
    if pair == {'purpose', 'martial'}:
        ok = get('purpose').value == 'WORK'
        return ('match' if ok else 'mismatch'), 'martial', None
    if pair == {'nation', 'ban'}:
        ok = get('nation').value != get('ban').value
        return ('match' if ok else 'mismatch'), 'ban', None
    if 'req' in pair and pair & {'face', 'nation', 'purpose'}:
        need = get('req').value
        t = e.truth
        applies = (need == 'passport' or (need == 'idcard' and t['citizen'])
                   or (need == 'permit' and not t['citizen'])
                   or (need == 'workpass' and t['purpose'] == 'WORK'))
        if not applies:
            return 'match', None, 'RULE DOES NOT APPLY TO ENTRANT'
        ok = need in e.docs
        return ('match' if ok else 'mismatch'), 'req', None
    if pair == {'sex', 'face'}:
        return 'match', None, None
    return 'none', None, None
