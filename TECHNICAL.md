# Border Desk: everything technical

About 9,300 lines of Python: `main.py` and `settings.py`, plus three folders, `engine/` (graphics, font, sound), `ai/` (the learning systems) and `game/` (everything else). The only libraries are **pygame-ce** (the window, input and playing sound), **PyOpenGL** (all drawing) and **numpy** (all maths, machine learning and sound synthesis). There are no image, font, sound or model files: everything is generated in code when the game starts.

---

## 1. Machine learning (numpy only, written from scratch)

There are four learning systems. Every network is written by hand: forward pass, backpropagation and gradient descent, with no ML library.

### 1.1 The Ministry Computer (`ai/ministry.py`)
- **What it does:** advises you to APPROVE or DENY, with a confidence and the readings that worried it.
- **What it sees:** not the truth, but **21 simulated machine readings**. Each reading runs from 1 (looks fine) to 0 (suspicious), and each comes from imperfect 1991 hardware:
  - **OCR** that sometimes misreads one character, compared with `difflib` string similarity;
  - **photo matching** on a black-and-white scan, so hair colour barely shows;
  - **height** from a camera against the wall chart, and **weight** from a cheap scale (both noisy);
  - **seal matching** by pattern similarity, so a seal with one point too many still looks close;
  - **days of validity**, squashed through a curve: about 0.5 on the expiry date, about 0 when long expired.
- **The network:** 21 inputs → 16 tanh → 1 sigmoid, giving P(the papers are bad).
- **Training:**
  - Pre-trained on a few hundred generated "archive" entrants.
  - Keeps learning **online** after every decision: 24 SGD steps, learning rate 0.4, L2 weight decay. It's a replay of the Ministry's records.
- **Explaining itself (saliency):** it takes the **gradient of the output with respect to each reading** (d logit / d reading). That shows which readings pushed it towards "bad". The same gradients are averaged over the run for the end screen.
- **Reliance:** tracks how often you ask it and then do what it said. The forgers use this number.

### 1.2 The adversarial attack (`ai/ministry.py: harden`)
- The forgers "own a copy of the program". This is a **black-box adversarial attack**:
  - each forgery is re-forged up to **24 ways**, as subtly as the rules allow (an ID height 4 cm off when the limit is 3, a weight 1 kg off, a birth date one day off);
  - every variant must **still break a rule**;
  - they keep the variant the network is **least** suspicious of.
- **In tests:** the computer's catch rate fell from about 91% to 65%. Numeric forgeries fell to 0–23%. Expired dates, fake cities and missing papers stayed at 100%.
- **Balancing:** the attack is off on day 1, so you learn to trust the computer. After that it is capped at 3 forgeries a day on day 2 and 4 a day after that.

### 1.3 The forgers' brain: your habits (`ai/forgers.py`)
- A **2-layer perceptron**:
  - the input is a one-hot description of the person (nationality, sex, age band, purpose, time of day, glasses, beard);
  - 8 tanh hidden units → 1 sigmoid output.
- **It predicts** P(you wave this kind of person through *without checking anything*).
- **Training:** online SGD over a replay buffer of everything it has seen, after every decision.
- **The end screen** shows what it learned, for example *"they get past you most with mornings, people in glasses"*.

### 1.4 Blind spots: where forgeries get past you (`ai/attention.py`)
- Every forgery hides in **one of 18 fields**, for example permit weight, ID height or labour seal.
- **A Bayesian miss rate per field:**
  - **Beta-smoothed** towards your overall miss rate, so one unlucky miss doesn't brand a field;
  - a field with no forgeries yet says nothing.
- **A neural network:** 19 person traits → 10 tanh → **18 sigmoid outputs**, one per field. It learns P(you miss a forgery in field f | who is at the window). Each forgery trains only its own field's output (a masked loss).
- **Pointer evidence (a bonus):** how long the mouse rests on each field (0.4 s counts). It only counts if your pointer actually follows your reading, meaning it rests on at least 15% of the fields shown.

### 1.5 The forgers' planner (`game/core.py: Game.plan_forger`): putting it together
1. Roll about 16 candidate forgeries.
2. Optionally re-forge each one against the computer (1.2).
3. Score each candidate with the **three models**: habits (1.3), fooling the machine (1.1) and blind spot (1.4).
4. Each model only gets a say once it has seen enough of you. Its weight grows with its confidence and with your reliance on the computer.
5. Pick one by **softmax sampling**, which is random but favours the best.
6. Record **which model swung the pick**: habits, machine, blind spot or chance. That reason drives:
   - the in-game reveals ("that forgery was aimed at your weak spot");
   - the chief's visit;
   - the camp notes;
   - the shift report;
   - the end screen.

### 1.6 Adaptive difficulty: an Elo director (`ai/director.py`)
- Every decision is a chess-style **match** between you and the paperwork:
  - expected E = 1 / (1 + 10^((D − R)/400));
  - then R += K·(result − E) and D −= K′·(result − E).
- You have a rating, and so does **every kind of forgery**. The game learns both how good you are and which forgeries fool you.
- **It uses them to:**
  - set the share of forgeries;
  - pick fault types where your expected success is near a target;
  - set **subtlety**, from blatant to a hair off;
  - choose the "train on" list in the report.

---

## 2. Graphics (OpenGL 3.3 core profile, `engine/gfx.py`)

### 2.1 Pipeline
1. `begin_frame()` binds an **offscreen framebuffer (FBO)**, with **4× MSAA** where the GPU supports it.
2. Every shape and every letter becomes triangles collected on the CPU in one array. Each vertex has 8 floats: x, y, u, v, r, g, b, a.
3. `flush()` does **one VBO upload and one `glDrawArrays`**, a single draw call for most of the scene.
4. `present()` **resolves the MSAA** into a texture, then draws it to the window through a **post-process shader**.

### 2.2 The scene shader (materials chosen by the u coordinate)
- **u < 2:** normal colour, or the font atlas.
- **u ≥ 2:** **paper**: procedural fibre grain from a hash/noise function.
- **u ≥ 4:** **wood**: procedural wood grain for the desk.
- **Shape helpers built on top:**
  - lit rounded shapes (`ball`, lit from the upper left);
  - soft glows;
  - blurred drop shadows;
  - rounded rectangles;
  - brushed metal (counter, shutter).

### 2.3 The post-process shader
- Bloom and a **filmic contrast curve**.
- Faint **scanlines** (one line per 3 window pixels).
- A **vignette** and animated **film grain**.
- **The red flash** (`u_flash`): above 1 it floods the whole screen, used for the attack and the explosion.

### 2.4 The font
- A **hand-made 5×7 bitmap font** (`engine/font.py`), capitals only.
- At startup each glyph is turned into **pen strokes**: segments between neighbouring ink pixels.
- The strokes are baked into a **signed-distance-field (SDF) atlas texture**, so text stays sharp at any size.
- Text meshes are cached (up to 6,000 strings).

### 2.5 Procedural art (`game/art.py`, `game/georgio.py`)
- **Faces:** heads, hair, eyes, glasses and beards from parameters, lit from the upper left, plus mono **passport photos**.
- **Paperwork details:** seals with N-point stars, and inked rubber-stamp impressions.
- **Georgio's papers** use a **"pencil" renderer** that jitters every line and letter (the same way each frame) so they look hand-drawn.

### 2.6 The border view (`game/borderview.py`)
- **A small perspective scene:**
  - hundreds of queue silhouettes along a **snake path with U-turns**;
  - a tent camp, and people clinging to the fence;
  - the chain-link fence receding to the horizon, the border post and the guards;
  - a sweeping searchlight.
- **Day cycle:** the sky, sun and lit windows follow the shift clock (dawn at 06:00, dusk at 18:00).
- **Caching:** the static scenery is **captured into cached vertex arrays** and only rebuilt when something changes (for example the fence breach).
- **The day 3 attack** is a small state machine: approach → plant the charge (fuse sparks) → breach (the fence is torn open, with debris) → zig-zag run → explosion or "down". It includes:
  - guard gunfire with misses (dust or wire sparks);
  - a smoke column, fire embers and a mushroom blast;
  - a **hit test** for your rifle shot.

### 2.7 Window
- Resizable and maximisable, with fullscreen on F11.
- The game is drawn on a 1280×800 canvas and **letterboxed** to 16:10.
- All offscreen targets are rebuilt on resize.

---

## 3. Sound (`engine/audio.py`, numpy synthesis)

There are no audio files. Everything is **synthesised at startup in a background thread**, and a sound that isn't ready yet is skipped silently.

- **Effects** (built from sine and noise, envelopes, falling-pitch thumps, inharmonic "pings" for metal and glass, and **FFT band filters**):
  - the intercom, footsteps, the shutter, stamps and paper;
  - the citation printer, gunfire, the explosion;
  - coins and the bell.
- **Voices:** entrants, guards and the chief "speak" in **synthetic syllables**: additive synthesis through **vowel formants**, heard through the intercom.
- **Ambience:** wind that gets louder when the shutter is open or the crowd is angry.
- **Music:** two original pieces rendered from note data by a small synth, with brass, strings, bass, accordion reed, pluck and drums:
  - "Anthem of Velmora": a minor-key march;
  - "Kitchen Waltz": an accordion waltz.
- **Volume:** starts at 10%.

---

## 4. Game systems

### 4.1 Paperwork and rules (`game/world.py`)
- **Generation is "truth first, then faults":**
  - a real person is generated first (name, birth date, face, height, weight, nationality);
  - documents are derived from them;
  - one fault is injected. It can be **subtle**: one letter changed, one character off a passport number, a different face of the same sex.
- **The rule engine** `validate()` has rules that **accumulate by day**:
  - **day 1:** passport only;
  - **later days:** ID card, entry permit, work pass, seals, weight and height checks, banned nations and martial law.
- **`compare()`** powers inspect mode: any two fields can be compared, and it returns match or mismatch with a reason.

### 4.2 The booth (`game/core.py`)
- **States:** title → intro → play → report → ledger (evening) → night → … → end / over.
- **The desk:**
  - paper drag-and-drop;
  - a stamp bar with exact stamp footprints;
  - the **inspect mode** (compare any two things);
  - the rulebook with a city map and seals;
  - the newspaper.
- **The counter:** the lever and shutter, the speaker, detain, a height chart and a scale.
- **Scoring:** citations (a few free each day, then fines), and pay per correct call.
- **Messages:** speech bubbles at the window, and a two-line message strip under the status bar.

### 4.3 The economy and family (`game/family.py`, `settings.py`)
- **Each night:** rent is paid automatically. Then you choose food, heat and medicine for each family member.
- **Hunger and cold** add up towards each person's limit. At the limit they fall sick, and sick without medicine means they die.
- **Home events:** extra bills, optional purchases, gifts.
- **One file for every number:** all balance values are in **one settings file** with EASY / NORMAL / HARD presets.

### 4.4 Reputation (three meters)
- **The meters:** Ministry, Open Gate and People, each from −5 to +5.
- **Every action moves them** (a table of moves in `settings.py`).
- **High or low meters have effects:**
  - commendation pay;
  - an **auditor** who re-checks your last 3 decisions;
  - stones thrown through the window;
  - newspaper headlines.

### 4.5 Story and characters (`game/story.py`, `game/georgio.py`)
- **Georgio:** an accordion player with hopeless papers. They're drawn in pencil on day 1, cut from a cereal box on day 2, and on day 3 there are none, just a napkin to stamp.
- **Mirko:** a smuggler with the same face every day and a new trick each time. He remembers whether you caught him.
- **Others:**
  - returning entrants you turned away;
  - the relative of someone you detained;
  - Open Gate contacts;
  - **bribes and Ministry stings**: the sting chance rises with every bribe you take.
- **The chief inspector:**
  - day 1 briefing: points at each part of the booth;
  - day 2 visit: reads you your real numbers from the forgers' models.
- **Day 3, 14:00 attack:**
  - a **rifle in a drawer** that slides out from under the stamp tab;
  - a **scope with breathing sway**, recoil kick and a bolt-action delay;
  - then a **lockdown** that ends the shift.
- **Endings:** four regimes (The Gate Is Open, Hero of the Ministry, Playing Both Sides, Just Another Inspector). The one you get sets **day 4's rules** and its final choice, and the end screen has **four pages**:
  - **summary:** table, accuracy, rating, family, epilogue lines;
  - **timeline:** every decision;
  - **computer:** what it weighed, what fooled it;
  - **blind spots:** a document map of where forgeries got past you, and who with.

### 4.6 The guided demo (`game/demo.py`)
- **F5 steps through 15 scripted beats.** Each one:
  - sets up the moment (calls the right person, forces a specific forgery, jumps the clock);
  - shows a presenter card.
- **An autoplayer** fills in the boring shifts. It works out the **shortfall**: how many correct calls pay tonight's rent, food, heat, medicine and expected fines. Then it plays exactly that many, refusing bribes.
- **The clock is frozen** during the demo, except during the run-up to the attack.

---

## 5. Engineering

- **Packaging:** a single-file **`BorderDesk.exe`** built with PyInstaller (about 30 MB, no Python needed). It includes the hidden imports PyOpenGL needs.
- **Determinism:** seeded random number generators, so faces, the pencil jitter and the networks' starting weights are repeatable.
- **Automated testing:** scripted players drive the **real game window**. They inject keys and mouse events, run frames and capture screenshots, both before and after the post shader. The tests cover:
  - **full four-day playthroughs** on NORMAL and HARD, including a player that reads at human speed;
  - the day 3 attack, both with the rifle and without;
  - the chief's visit;
  - window resizing;
  - the complete guided demo.
- **Performance:** about 9 ms per frame on integrated Intel graphics, over about 20,000 frames per run.
