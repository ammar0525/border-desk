# Border Desk

**A border-checkpoint game where the forgers learn how you play.**

You inspect papers at a 1991 border booth for three days (and a final fourth). Every forgery you miss teaches the forgers where you are weak, and they aim the next ones there. The Ministry's AI helps you, until the forgers buy a copy of it and learn to fool it too.

> **Inspired by [Papers, Please](https://papersplea.se/) by Lucas Pope.** The booth, the stamps, the rulebook and the family waiting at home are a tribute to it. What Border Desk adds is the other side of the glass: **the forgers learn you.** Three small neural networks watch what you check, what you skip and when you trust the computer, and every forgery is chosen to slip through exactly where you are weakest. The game then shows you your own blind spots.

![The booth: the Ministry Computer approves a forged passport](docs/booth.png)



https://github.com/user-attachments/assets/da58bbcd-fe75-4aaa-8b03-8f04c1accd85



### Download and play (Windows)

Download `BorderDesk.exe` from the [Releases](../../releases) page and run it. You don't need Python; you do need a graphics driver with OpenGL 3.3. Windows may warn that the file is from an unknown publisher: click **More info**, then **Run anyway**.

New to it? Press **F5** on the title screen for a guided demo that walks through every mechanic in about 10 minutes.

![Day 3, 14:00: the rifle scope](docs/rifle.png)

Everything (graphics, font, sound, music and the neural networks) is generated in code with numpy and OpenGL: there are no image, sound or model files. See [TECHNICAL.md](TECHNICAL.md) for how it all works.

---

## About the code

A three-day document-inspection game in Python. All graphics are drawn with OpenGL 3.3 core (shaders, a vertex buffer and offscreen framebuffers). pygame only opens the window, creates the GL context, reads input and plays the sound that `engine/audio.py` synthesises. Text uses a hand-drawn stroke font (with a 5x7 bitmap font as a fallback for the few glyphs it lacks), turned into a signed distance field and uploaded as a GL texture.

Each frame is drawn into a 4x multisampled offscreen framebuffer by one scene shader, which also draws procedural paper and wood grain. A post-processing shader then adds scanlines, a vignette, film grain, slight colour fringing and a red pulse when a citation prints. Press **V** to turn the effects on or off.

## Run

```
python -m pip install -r requirements.txt
python main.py
```

Or run `BorderDesk.exe` from the Releases page (or `dist\BorderDesk.exe` after building it yourself): a single file (about 30 MB) that needs no Python installed. It only needs Windows and a graphics driver with OpenGL 3.3. It takes a few seconds to start, because it unpacks itself first.

To rebuild the exe after changing the code:

```
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed --name BorderDesk --hidden-import OpenGL.platform.win32 --collect-submodules OpenGL.arrays --hidden-import OpenGL.GL.shaders --exclude-module tkinter main.py
```

The game opens in a window sized to fit your screen. You can resize or maximise it, and F11 switches fullscreen on and off. The game keeps its 16:10 shape, with black bars if the window is a different shape. Press Esc or P to pause; Q then quits.

On the title screen, pick the starting day (1-3, for demos) and the difficulty (EASY / NORMAL / HARD, or press D).

## Screen and controls

The border view runs across the top. The booth is on the left and the desk on the right.

- **Lever [L]**: opens or closes the steel shutter over the booth window. It starts each day closed.
- **Speaker [N]**: calls the next entrant. While someone is at the window, it asks them a question. Answers are small talk: honest people and forgers sound the same. Dialogue appears as speech bubbles that scroll up the booth window.
- **Paper [H]**: the day's newspaper. Scroll it with the mouse wheel, the arrow keys or its arrow buttons.
- **Rules [R]**: a compact spiral-bound rulebook. It opens on the cover and contents. Click a topic, or a tab on the right edge (rules, map of valid cities, seals, help). The red bookmark returns to the contents. From day 2, the **DISTRICTS >** button on the map page flips to a plan of Velmora's six districts. An ID card naming any other district is a forgery. Drag a paper back onto the booth to put it away.
- **Stamps and inspect always come first**: the stamp tab, the stamp bar and the inspect button take the click even when a document lies over them.
- **Day 1 briefing**: once the shutter opens, the chief inspector walks up and explains each part of the booth, highlighting it. Press N or click the window to continue, or S to skip. The clock waits until the briefing is over.
- **Desk**: the stamp tab (TAB) on the right edge, inspect (SPACE) bottom-right, and DETAIN [D] on the counter.
- **Rifle [A]**: day 3 only. When someone runs for the fence, a drawer slowly slides out from under the stamp tab with a scoped bolt-action rifle in it. Click it (or press A) to look down the scope: the cursor becomes a crosshair that sways with your breathing. Click to fire; each shot needs about a second to work the bolt. Esc lowers the rifle.
- **Ministry Computer [M]** (top-left of the booth): scans the papers in about a second and recommends APPROVE or DENY, with a confidence and the readings that worried it. Its accuracy and how much you lean on it show under the screen. It starts minimised to a small bar that still shows the verdict: click the bar to open the full terminal, and its **–** button to shrink it again. **M** works either way. See "The Ministry Computer" below.
- **Accessibility**: **C** cycles colour modes (normal, deuteranopia, protanopia, tritanopia). **Z** turns large text on or off.
- **Sound [F3]**: cycles all on / music off / all off.
- **Volume**: drag the slider at the top right of the title screen, or on the pause screen [P]. During play, **-** and **=** change it in 10% steps.
- **Presenter menu [F2]**: during a shift, 1 to 9 and 0 jump straight to a feature for a demo: Georgio, an Open Gate contact, a bribe, a returning entrant, skip to the day 3 attack, end the shift, skip the briefing, flip the reputation meters, a forgery built to fool the computer (9), or a forgery aimed at your blind spot (0, once you have judged 3 forgeries and one has got past you).
- **Messages**: in normal play, system news ("day 2, pull the lever", "a contact", fines) appears as a short line under the status bar that fades. The booth window shows only the conversation, with the last 4 bubbles. The computer's verdict stays on its terminal. You are told the first time the forgers aim a forgery at you in each way; after that the shift report counts them ("the forgers aimed 4 forgeries at you today. 2 got through"). The guided demo keeps the full, noisier version on purpose.
- **Guided demo [F5]**: press F5 on the title screen for an EASY run from day 1 that walks through every mechanic and the whole story in 14 steps (about 10 to 15 minutes). F5 is the only key to remember. Each press sets up the next moment: it calls the right person, skips to the right time, and plays the filler entrants for you. A card at the top left says what to do and what to tell the audience. When it matters, it also shows the real flaw in a forgery. Between shifts, F5 goes through the report, buys food and heat, sleeps and starts the next morning. At the end of a day's steps, F5 auto-plays just enough of the shift to pay tonight's bills, then ends it. You still do the interesting parts yourself. F6 decides for you (the correct call for whoever is at the window), and F7 hides the card. The clock is frozen during the demo, except while it runs up to the 14:00 attack. The steps are, by day:
  - Day 1: the chief's briefing, the Ministry Computer, Georgio.
  - Day 2: the Open Gate contact, Mirko, a bribe, two forged ID heights waved through to plant a blind spot, a forgery aimed at that blind spot, five people decided exactly as the computer says, and a forgery built to fool the computer.
  - Day 3: the morning paper, the runner's note, the 14:00 attack.
  - Day 4: the final choice.
  - Then the end screen.
  The steps are a plain list in `game/demo.py`, so you can reorder or cut them.
- **Readouts**: the date, the scale and a family photo at the bottom of the booth. The photo fades, then darkens, as your family gets hungry, cold, sick or dies. Hover over it for their status.

## Files

```
main.py          start here: the window, the OpenGL context and the event loop
settings.py      every balance number in one place (EASY / NORMAL / HARD)
engine/          low level, knows nothing about the game
  gfx.py           OpenGL renderer: scene and post shaders, one-VBO batching, MSAA, shapes, text
  font.py          the 5x7 font data (turned into a distance-field texture by gfx.py)
  audio.py         every sound, voice and both music tracks, synthesised with numpy
ai/              the learning systems (numpy only)
  ministry.py      the Ministry Computer: noisy machine readings, a 21-16-1 network, saliency,
                   and the forgers' adversarial attack on it
  forgers.py       the forgers' network: who you wave through without checking
  attention.py     blind spots: per-field miss rates and a 19-10-18 network
  director.py      Elo ratings for you and each kind of forgery (adaptive difficulty)
game/            the game itself
  core.py          the Game class: states, booth and desk, inspect mode, stamping, scoring,
                   evenings, bribes, the Open Gate, the chief, the day 3 attack and rifle, endings
  world.py         countries, rules by day, the entrant generator (truth first, then a fault),
                   the validator and inspect comparisons
  story.py         the final day's branches, Mirko and the relatives
  georgio.py       Georgio and his pencil-drawn papers
  family.py        the family at home: hunger, cold, sickness, home events
  art.py           procedural faces, photos, seals and stamps
  borderview.py    the view of the border: queue, fence, post, sky, and the attack's animation
  demo.py          the guided demo (F5) and its autoplayer
```

The arrows only go one way: `game` uses `ai` and `engine`, `ai` reads the paperwork rules in `game/world.py`, and `engine` uses nothing of the game.

## Adaptive difficulty

`ai/director.py` keeps an Elo rating for you and for each kind of forgery. After every decision both ratings move. The game then aims for about a 75% chance that you get each entrant right:

- if you catch forgeries easily, more of them appear and they get subtler: an expiry date just passed, one wrong letter in a name, a height that is only slightly off;
- if forgeries keep slipping past you, fewer appear and they're more obvious.

Your rating and rank (Trainee to Chief Inspector) appear in the evening ledger and on the end screen. Press **F4** on the title screen to turn adaptive difficulty off.

## Look

Text uses a hand-drawn vector font, stored as a signed distance field, so it stays smooth at any size. The scene shader adds:

- lit, rounded shapes for faces and knobs;
- soft glows and shadows;
- brushed metal for the counter and shutter;
- soft drop shadows under documents and speech bubbles.

The post pass adds a gentle bloom and a filmic contrast curve, with only faint scanlines.

## Sound

There are no audio files. `engine/audio.py` builds everything with numpy in a background thread, which takes a few seconds; the game starts while it runs. If there is no audio device, the game runs silently.

- **Effects**: the intercom "NEXT!" and the entrant's footsteps, the lever and steel shutter, the stamps, papers and rulebook pages, the inspect blips and the discrepancy buzzer, the citation printer, the detain buzzer, the bribe coins, the end-of-shift bell. On day 3 there are also your own rifle shots and bolt, the guards' volleys, the explosion and shattering glass.
- **Voices**: everyone "speaks" in a babble of synthetic syllables through the intercom. Pitch follows the speaker: men, women, guards and the chief. Nervous liars stammer in a shakier voice. An angry crowd shouts.
- **Ambience**: a cold wind outside. It's louder when the shutter is open and when the People meter is low.
- **Music**: two original compositions written for this game:
  - *Anthem of Velmora*: a stern D-minor march for brass, strings and snare. It plays on the title, the morning briefings and the end screen if you served the Ministry.
  - *Kitchen Waltz*: a tired A-minor accordion waltz with record crackle, for the evenings at home and the other endings.

## Days

1. Passport only: expiry, issuing city, photo, and age (18 or older).
2. Adds the ID card for citizens (whose district must be on the rulebook's city plan) and the entry permit with a seal for foreigners. Detain becomes available.
3. Adds permit weight vs. the scale, the work pass for workers, and a ban on Drassk.
4. **The final day** (a full shift). How day 3 ended decides who runs the border and which rules apply. The 4th person in line brings one last hard choice, with a note. That choice costs no citation, because the rulebook has no answer to it. Approve, deny or detain, and your choice becomes the last line of the end screen:
   - **The Gate Is Open**: only the day 1 rules apply. A former Deputy Minister, disguised as a schoolteacher, begs to slip out. The Committee wants him detained.
   - **Hero of the Ministry**: martial law. Day 3 rules, plus no visitors or transit for foreigners. The mother of the man at the fence is on the Colonel's list, and her papers are perfect.
   - **Playing Both Sides / Just Another Inspector**: day 3 rules, plus Hollin is banned. A forger offers stamped passports for your whole family and a truck out tonight. Let him through and the ending becomes *Gone by Morning*.

From day 2, each morning opens with a **What's new today** card on the desk. It lists the new rules and the new things at the desk. Any click or key puts it away.

## Recurring characters

- **Mirko the smuggler** joins the line on days 2, 3 and 4, with the same face and a new trick each day: a forged permit seal, then contraband under his coat (the permit weight is off), then a bought citizenship with an ID card from a district that doesn't exist. He remembers whether you caught him, and the end screen keeps score.
- **The relative**: when you detain someone, their husband or wife may come to your window on a later day asking where they are. Their papers are fine. Turning them away angers the line.

## End-of-day report card

Before the evening ledger, the Ministry hands you a shift report:

- a grade (A to F) and a tick or cross for every decision;
- **what fooled you** (forgeries you approved, and good papers you turned away) and **what you caught**;
- how often you asked the computer, how often it was right, how often you followed it and how often that led you wrong;
- how many forgeries were built to fool the computer or hidden in your blind spots, and how many got past you, plus the fields where forgeries got past you;
- how many people you waved through quickly, without a close look;
- the forgery types to **train on**, from the Elo ratings.

## The Ministry Computer

`ai/ministry.py`. The Ministry has installed a computer that reads every entrant's papers. It is a neural network (21 inputs, 16 tanh hidden units, one sigmoid output) that gives P(bad papers).

- **What it sees:** not the papers themselves but 21 machine readings: OCR of names, numbers and dates, a photo match score, a measured height and weight, a seal-pattern match, and checks against the day's rules. Every reading is noisy. OCR misreads about 1 field in 10 and the scale drifts, so it is usually right, not always.
- **Training:** pretrained once per launch on 900 archived entrants from days 1 to 3. During the run it keeps learning from the Ministry's records: after each decision it is told the truth and takes a few gradient steps, mixed with replayed archive cases so it does not forget.
- **Using it:** press **M** or click the terminal. After a short scan it shows APPROVE or DENY, its confidence, and the three readings that pushed it most towards DENY (gradient × input attributions). Georgio's papers just give an error.
- **Detain:** from day 2, a scan at 90% or more unlocks Detain. The computer can be wrong, so so can your detention.
- **Reliance:** every time you ask it and then do what it said, your reliance goes up; deciding without it, or against it, brings it down. The forgers watch this. The more you lean on it, the more of their forgeries are **built to fool it**. They own a copy of the program and run a black-box adversarial attack: each forgery is re-forged up to 24 ways, as subtly as the rules allow (an ID height 4 cm off when the limit is 3, a weight 1 kg off, a birth date a day off, the most convincing forged seal), and they keep the version the network is least suspicious of. They only start on day 2 (on day 1 the computer is honest, so you learn to trust it), and they can afford only a few a day: 3 on day 2, 4 after that. In tests this cut the computer's catch rate from about 91% to 65%. Numeric forgeries fell to 0-23%, while expired dates, fake cities and missing papers stayed at 100%. Every re-forged paper still breaks a rule, so an inspector who compares the numbers still catches it. If your reliance passes 50%, the newspaper reports that the program is for sale in the camp.
- **End screen:** the **THE COMPUTER** page shows its accuracy over the run against your reliance, a saliency bar for every reading (mean |gradient| of its verdict), the readings where forgeries fooled it, and the last forgeries it called good.

## The chief comes back

On day 2, once you have judged six people, Chief Inspector Halvor walks back up to your window between entrants and reads you your file, built from what the forgers' networks have learned:
- your worst blind spot, with the real count ("3 of 4 with a fake ID height") and the fact that the forgers are now forging that field for your booth;
- or, if you lean on the computer, how often you obey it, and that the forgers bought its program;
- or, if your work is clean, that they are studying you anyway.

He also says how many of the forgeries that got past you were made for you, warns of an attack on the post, and leaves. It happens once per run. In the guided demo it is its own step at the end of day 2.

## Blind spots

`ai/attention.py`. Every forgery hides in one field (a permit weight, an ID height, a seal), and you either catch it or let it through. That is the ground truth, and every player produces it whatever their play style.

- **Per field:** a Bayesian miss rate, smoothed towards your overall miss rate, so a single unlucky miss doesn't brand a field and a field no forgery has used yet says nothing.
- **Per person:** a network with 19 inputs (the same entrant traits the forgers' brain uses), 10 tanh hidden units and 18 sigmoid outputs, one per field. It learns how your misses depend on who is at the window. Each forgery trains only the field it hid in (a masked loss), and the network's say grows with the evidence.
- **The pointer is a bonus, not the basis.** The game records where the pointer rests on each field (0.4 seconds counts) and every inspect comparison. Most people read with their eyes, not the mouse, so this only counts once your pointer rests on at least 15% of the fields shown. Before that it is ignored.
- **What the forgers do with it:** once you have judged 3 forgeries, each candidate forgery gets a **blind-spot** score, the chance you'll miss the field it hides in. If you have missed nothing, no field stands out and the blind-spot score doesn't favour anyone.
- **End screen:** the **BLIND SPOTS** page draws every document with each field tagged by how many forgeries got past you there out of how many you judged (green to red), a red dot for forgeries the forgers aimed there, and a "seen" figure only if your pointer counted. It also lists your worst fields, the people forgeries get past you with, and how the forgers chose who to send. A forger that no model favoured is reported as chance.

## Money and family

The numbers below are for NORMAL; see `settings.py` for EASY and HARD. Each correct decision pays 7 credits. You get 2 free citations per day, then each one costs 10. Each shift lasts about 3 minutes and 35 seconds of real time.

Every evening, rent (25) comes out automatically. If you can't pay it, you are evicted and the game ends. Then you choose what else to pay for:

| Item | Cost | Effect |
|---|---|---|
| Food | 15 | Feeds the whole family tonight. Without it, everyone's hunger goes up. |
| Heating | 15 | Heats the flat tonight. Without it, everyone's cold goes up. |
| Medicine | 25 | Cures one sick member. A sick member who doesn't get it dies that night. |

Hunger and cold only reset when you pay for food or heating. When hunger plus cold reaches a member's limit, they fall sick. The spouse and son can take 2; the frail mother only 1. You lose when the whole family has died.

At about 10 correct decisions a shift, you can afford only one of food or heating after rent. That means someone falls sick on the first night, and you have to plan ahead to keep everyone alive.

Some evenings bring a home event: the son needs a winter coat, mother's heart pills run out, a window breaks (buy the item with [E] or someone gets colder), the landlord raises the rent by 5, or a neighbour shares bread. The next morning, the intro screen shows what happened at home overnight.

## Bribes

From day 2, an entrant with bad papers sometimes slips an envelope (20 credits) onto the desk. If it is still on the desk when they leave, you have taken it. To refuse it, drag the envelope back to the window. Approving their bad papers still earns a citation.

Some envelopes are **Ministry integrity tests** and look exactly like the real thing. The chance starts at 15% and rises by 20% for every bribe you have taken, up to 75%.

| | Real bribe | Ministry test |
|---|---|---|
| **Take it** | +20 credits, Ministry -1, People -1. From the second bribe, tomorrow's paper reports "bribery rumours" | The money is seized and you get a 30-credit fine slip. Ministry -2, People -1, and a "caught in a bribe sting" headline |
| **Hand it back** | People +0.5, Ministry +0.5 | People +0.5, Ministry +1, and a 10-credit reward |

A message on the desk confirms each outcome, and the fine or reward appears in the evening ledger.

## The Open Gate

- **Day 2**: the 3rd entrant is an Open Gate contact with a forged permit and a note. Clicking the note unlocks Detain.
  - **Approve**: costs a citation, but a rebel parcel arrives that night with free food, plus medicine for one sick member. Gains Open Gate trust.
  - **Detain**: +10 credits and Ministry trust.
- **Day 3**: the 2nd entrant brings a note: at 14:00 a friend crosses the wire; leave your rifle alone, and close your shutter.
  - **Detain him**: the attack is called off (+10 and a lot of Ministry trust).
  - **Otherwise, at 14:00**: a man runs from the line, climbs the fence and heads for the border post.
    - **You shoot him**: take the rifle and hit him before he reaches the post (+30 credits, Ministry trust). He blows a hole in the fence and zig-zags for the door. The guards fire too, but they only ever miss, so the shot has to be yours.
    - Either way, the checkpoint is locked down a few seconds later and the shift ends early. If you took up the rifle, the Ministry pays 25 credits for the lost hours; if you didn't, the Open Gate leaves a parcel that night.
    - **You don't, or you miss**: the post explodes and the guards die (Open Gate trust). If your shutter is open, flying glass costs you a 15-credit doctor's bill.

## Reputation

Three meters sit in the top bar, each running from -5 to +5. Small + and - marks float up when one moves. At +2 or higher a meter starts helping you; at -2 or lower it starts hurting you.

| Meter | Moved by | High | Low |
|---|---|---|---|
| **Ministry** | citations (-0.5), detaining real forgers (+0.5), bribes (-1, or -2 if it was a test), refusing bribes (+0.5), the Open Gate choices, taking up the rifle | +10 commendation each evening; a "model inspector" headline | An auditor re-checks your last 3 decisions each evening: 10 credits per mistake (+1 trust if they are all correct) |
| **Open Gate** | helping contacts, letting the attack happen | A note under your door with a tip for tomorrow | A brick through your window at home ("TRAITOR"), and you have to buy glass |
| **People** | approving (+0.34), turning away good papers or detaining (-1), any denial (-0.15), bribes (-1), refusing a bribe in view of the line (+0.5) | Neighbours bring soup, so the whole family is fed | The crowd raises fists and placards, jeers at you, and throws a stone once a day (5 credits if the shutter is open) |

- **Returning entrants:** anyone you deny may come back on a later day with new papers and the same face. If their papers were good the first time, they say so. Approving them then gives +1 People.
- **Headlines:** each meter that is high or low puts a story about you on the front page of tomorrow's newspaper.
- **End screen:** shows the three meters and a closing line about how the People remember you.

All reputation numbers are in `settings.py` (`REP_*`, `REP_MOVES`, `COMMENDATION`, `AUDIT_FINE`, `STONE_BILL`, `RETURN_CHANCE`).

## Georgio

Georgio wants to reach his sister's wedding in the capital. He is the 4th person you call each day until you let him in or detain him. His papers are always hopeless:

- **Day 1:** a passport drawn in pencil on notebook paper.
- **Day 2:** an "ID card + permit" cut from a cereal box, with the name "NOT GEORGIO".
- **Day 3:** no papers at all, just a napkin that says "please stamp here".

You can stamp them like a passport, and from day 2 you can detain him straight away.

| Choice | Result |
|---|---|
| Let him in | Always a citation, but the whole line cheers (+1 People). Tomorrow's paper reports an accordion mystery at a wedding. |
| Turn him away | He comes back the next day with new papers. |
| Detain him | -1 People, and the paper reports a "crayon forger" in custody. |

His fate gets a line on the end screen.

## Learning forgers (neural network)

`ai/forgers.py` holds a small neural network: 19 inputs, 8 hidden units with tanh, and one sigmoid output, trained online with numpy gradient descent.

- **What it learns from:** after every ordinary decision, it is told who the entrant was (nationality, sex, age, purpose, time of day, glasses, beard). It is also told whether you **waved them through without a close look**: you approved them without comparing anything in inspect mode, and faster than you usually decide. The speed is measured against your own median, so the signal works for players who never use inspect.
- **How forgers are picked:** every forger is chosen from up to 16 candidates at a planning table that combines three learned models: this network (people you trust blindly), the Ministry Computer (papers it will call good, weighted by how much you rely on it) and the blind-spot model (fields where forgeries get past you). Each gets a say only once it has seen enough of you, and the choice is a softmax over the combined score. In tests, after a player always waved through Teshar visitors, about 90% of forgers came from Teshar (the base rate is about 17%).
- **In the story:** the day 2 newspaper warns that forgers "study the inspectors".
- **End screen:** the timeline page reveals what it learned. It shows how many people you waved through unchecked and how many tailored forgers got past you. It also lists the traits you trusted most, with the size of each effect, next to a drawing of the network with its weights coloured green or red.

## Timeline

On the end screen, press **T** or click the tab at the top right to page through **TIMELINE**, **THE COMPUTER** and **BLIND SPOTS**. The timeline shows the whole run:

- The three reputation meters plotted over every decision and event, with dividers between days.
- A marker for each decision: green if right, red if wrong, ringed if you detained them.
- Lettered flags for events: Georgio, bribes, rebels, the attack, audits and home events. **M** marks a forgery built to fool the computer that got past you, **E** one aimed at your blind spot.
- Hover over any point to see what happened and the meters at that moment.

## Endings

After day 3, the ending depends on whose side you took. It decides the rules of day 4, and the run ends after that final full shift:

| Ending | When |
|---|---|
| The Gate Is Open | The post was bombed and you trusted the Open Gate more than the Ministry |
| Hero of the Ministry | Ministry trust is at least 2 above Open Gate trust |
| Playing Both Sides | Both Ministry and Open Gate trust are high |
| Just Another Inspector | Anything else |

The end screen also shows which family members survived.
