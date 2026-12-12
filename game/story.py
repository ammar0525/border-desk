"""The final day's branches and the recurring characters.

FINAL DAY (day 4): how day 3 ended decides who runs the border, and each regime brings
one hard choice to your window (the 4th person in line). Approve, deny or detain them:
your choice becomes the last line of the game.

RECURRING CHARACTERS:
  - MIRKO, a smuggler with the same face every day and a new trick each time (days 2-4).
    He remembers whether you caught him.
  - THE RELATIVE: if you detained someone, a relative of theirs comes asking a day later.
"""
from game import world as W

FINAL_SERVED = 4          # the final choice is the 4th person called on day 4
MIRKO_SERVED = 6          # Mirko joins the line as the 6th person, days 2-4
RELATIVE_SERVED = 5       # the relative comes 5th, on a day after a detention

FINAL = {
    'gate': dict(
        card=['A FORMER MINISTER MAY TRY TO SLIP OUT', 'COMMITTEE ORDER: DETAIN MINISTRY MEN'],
        who='THE DEPUTY MINISTER',
        hello='GOOD MORNING. I AM... A SCHOOLTEACHER. JUST A SCHOOLTEACHER.',
        note='I WAS DEPUTY MINISTER OF ADMISSION. THE COMMITTEE WILL HANG ME IN THE SQUARE. '
             'I HAVE A GRANDDAUGHTER. PLEASE.',
        outcomes={
            'approve': ('mercy', 'YOU LET THE OLD MINISTER WALK AWAY. THE COMMITTEE NEVER FOUND OUT - '
                                 'OR CHOSE NOT TO.', dict(rebels=-1, people=+0.5)),
            'detain': ('iron', 'THE COMMITTEE TRIED HIM IN THE SQUARE THAT AFTERNOON. NEW FLAG, '
                               'SAME GALLOWS.', dict(rebels=+2, people=-0.5)),
            'deny': ('shrug', 'YOU SENT HIM BACK INTO THE CROWD. WHAT BECAME OF HIM IS NOT YOUR '
                              'PROBLEM. YOU TELL YOURSELF THAT.', dict()),
        }),
    'hero': dict(
        card=["THE COLONEL'S LIST: DETAIN THE FAMILIES", 'OF THE OPEN GATE ON SIGHT'],
        who='A MOTHER ON THE LIST',
        hello='MY SON WAS THE ONE AT THE FENCE. I ONLY WANT TO BURY HIM.',
        note='MY NAME IS ON THEIR LIST. MY PAPERS ARE GOOD. I HAVE NOTHING LEFT BUT A GRAVE TO VISIT.',
        outcomes={
            'detain': ('iron', 'YOU HANDED A GRIEVING MOTHER TO THE COLONEL. THE MEDAL IS HEAVY ON '
                               'YOUR COAT.', dict(ministry=+2, people=-1.5)),
            'approve': ('mercy', 'YOU LET HER THROUGH TO BURY HER SON. NO ONE CHECKED THE LIST AGAINST '
                                 'YOUR LOG. NOT YET.', dict(ministry=-2, people=+1)),
            'deny': ('shrug', 'YOU TURNED HER AWAY WITHOUT A WORD. SHE STOOD AT THE FENCE UNTIL DARK.',
                     dict(people=-0.5)),
        }),
    'grey': dict(
        card=['A STRANGER MAY OFFER YOU A WAY OUT', 'THE MINISTRY IS WATCHING EVERY BOOTH'],
        who='A FORGER WITH AN OFFER',
        hello='YOU LOOK TIRED, INSPECTOR. I CAN HELP WITH THAT.',
        note='FOUR PASSPORTS FOR YOUR FAMILY, ALREADY STAMPED. A TRUCK LEAVES FOR HOLLIN TONIGHT. '
             'LET ME THROUGH AND THEY ARE YOURS.',
        outcomes={
            'approve': ('escape', 'THAT NIGHT YOU PACKED ONE BAG EACH. BY MORNING YOUR BOOTH WAS EMPTY, '
                                  'AND SOMEONE ELSE WAS CALLING "NEXT!"', dict(ministry=-2)),
            'detain': ('loyal', 'YOU HANDED THE FORGER TO THE GUARDS. THE MINISTRY NOTED YOUR LOYALTY '
                                'IN A FILE THAT NO ONE WILL EVER READ.', dict(ministry=+2)),
            'deny': ('stay', 'YOU SENT HIM AWAY. THE FOUR PASSPORTS WENT TO ANOTHER FAMILY.', dict()),
        }),
}
FINAL['double'] = FINAL['grey']

# Mirko's tricks, one a day: (fault to give him, line when he arrives, line if he was caught last time)
MIRKO_FACE = dict(skin=2, hair='side', hair_col=0, head_w=1.04, eye_gap=1.05, brow=True, nose=1.15,
                  mouth=1.0, beard='stubble', glasses=False)
MIRKO_TRICKS = {
    2: ('permit_seal', 'MIRKO. TRADER. EVERYTHING IS IN ORDER, AS ALWAYS.', None),
    3: ('permit_weight', 'MIRKO AGAIN. NO SEALS TODAY, INSPECTOR. LOOK - ALL GENUINE.',
        'YOU CAUGHT MY SEAL YESTERDAY. GENUINE PERMIT TODAY. LOOK ALL YOU LIKE.'),
    4: ('id_district', 'MIRKO. CITIZEN NOW. FUNNY HOW THINGS CHANGE.',
        'TWICE YOU CAUGHT ME. THIS TIME I AM ONE OF YOU. A CITIZEN.'),
}
MIRKO_RESULT = {     # (caught?, line from the system)
    True: 'MIRKO GRINS AS THE GUARDS TAKE HIM. "SEE YOU TOMORROW, INSPECTOR."',
    False: 'MIRKO WINKS ON HIS WAY THROUGH. SOMEWHERE IN THE CITY, CONTRABAND CHANGES HANDS.',
}


def mirko_person(day):
    """Mirko's fixed identity: same name, face and build every day. On day 4 he has bought
    himself Velmoran citizenship (and an ID card from a district that does not exist)."""
    import datetime as dt
    return dict(name='VASIC, MIRKO', sex='M', dob=dt.date(1953, 8, 14),
                nation=W.HOME if day >= 4 else 'TESHAR', height=181, weight=88, face=MIRKO_FACE,
                purpose='WORK', coat=3, passno='MV53K-81402')


def make_mirko(day, rng):
    """Mirko with today's trick. Falls back to any forgery if the trick cannot be arranged."""
    want = MIRKO_TRICKS[day][0]
    person = mirko_person(day)
    best = None
    for _ in range(400):
        e = W.make_entrant(day, rng, person=person)
        if e.fault == want and not e.valid:
            return e
        if best is None and not e.valid:
            best = e
    return best or W.make_entrant(day, rng, person=person)


def relative_lines(name, sex):
    who = 'HUSBAND' if sex == 'M' else 'WIFE'
    return (f'MY {who}, {name}, WAS TAKEN AT THIS WINDOW. NO ONE WILL TELL ME WHERE.',
            f'YOU STAMPED HIS PAPERS. YOU MUST KNOW. PLEASE.' if sex == 'M' else
            f'YOU STAMPED HER PAPERS. YOU MUST KNOW. PLEASE.')
