"""Sound for Border Desk: every effect and both music tracks are synthesised here with numpy.
There are no audio files. pygame.mixer only plays the arrays.

- Effects: the intercom "NEXT!", footsteps, the shutter, stamps, papers, the citation
  printer, the alarm siren, gunfire, the explosion, a stone, coins and the end-of-shift bell.
- Voices: entrants, guards and the chief "speak" in a babble of synthetic syllables
  (additive synthesis through vowel formants), heard through the intercom.
- Ambience: a cold wind outside, louder when the shutter is open and when the People meter is low.
- Music (original compositions): "Anthem of Velmora", a stern minor-key march for the title,
  briefings and the end; and "Kitchen Waltz", a tired accordion waltz for the evenings.

Building everything takes a second or two, so it runs in a background thread. A sound that
isn't ready yet is skipped silently. If there's no audio device the game runs without sound.
"""
import math
import threading

import numpy as np
import pygame

SR = 44100                     # replaced by the mixer's real rate in Audio.__init__
MODES = ['SOUND: ALL ON', 'SOUND: MUSIC OFF', 'SOUND: ALL OFF']


# ===================================================================== building blocks
def secs(d):
    return np.arange(int(d * SR)) / SR


def silence(d):
    return np.zeros(int(d * SR))


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def decay(n, tau, attack=0.002):
    t = np.arange(n) / SR
    e = np.exp(-t / tau)
    if attack > 0:
        e *= np.minimum(1.0, t / attack)
    return e


def filt(x, lo=None, hi=None, order=2):
    """Smooth FFT band filter (zero-padded so tails don't wrap around)."""
    pad = int(0.15 * SR)
    n = len(x) + pad
    X = np.fft.rfft(x, n)
    f = np.fft.rfftfreq(n, 1 / SR)
    m = np.ones_like(f)
    if hi:
        m /= 1 + (f / hi) ** (2 * order)
    if lo:
        m /= 1 + (lo / np.maximum(f, 1e-3)) ** (2 * order)
    return np.fft.irfft(X * m, n)[:len(x)]


def mix(*parts):
    """Overlay (offset_seconds, array, gain) parts into one array."""
    n = max(int(o * SR) + len(a) for o, a, _ in parts)
    out = np.zeros(n)
    for o, a, g in parts:
        i = int(o * SR)
        out[i:i + len(a)] += a * g
    return out


def over(*arrays):
    """Sum arrays of different lengths (shorter ones are padded with silence)."""
    out = np.zeros(max(len(a) for a in arrays))
    for a in arrays:
        out[:len(a)] += a
    return out


def seq(*arrays):
    return np.concatenate(arrays)


def norm(x, peak=0.9):
    m = np.max(np.abs(x)) or 1.0
    return x * (peak / m)


def ping(freqs, d, tau, amps=None):
    """Inharmonic struck metal / glass: a few decaying sines."""
    t = secs(d)
    out = np.zeros_like(t)
    for i, f in enumerate(freqs):
        a = amps[i] if amps else 1.0 / (1 + i * 0.6)
        out += a * np.sin(2 * math.pi * f * t) * np.exp(-t / (tau / (1 + i * 0.35)))
    return out


def thump(f0, f1, d, tau):
    """Low drum-like hit with a falling pitch."""
    t = secs(d)
    f = f1 + (f0 - f1) * np.exp(-t / 0.04)
    return np.sin(2 * math.pi * np.cumsum(f) / SR) * decay(len(t), tau)


class Synth:
    def __init__(self, seed=7):
        self.rng = np.random.default_rng(seed)

    def noise(self, d):
        return self.rng.uniform(-1, 1, int(d * SR))

    # ------------------------------------------------------------------ voices
    VOWELS = {'a': (750, 1200, 2600), 'e': (450, 1850, 2550), 'i': (300, 2250, 2950),
              'o': (480, 880, 2500), 'u': (330, 800, 2300), 'y': (380, 1500, 2400)}

    def syllable(self, f0, vowel, d, shake=0.0):
        """One sung/spoken syllable: a glottal pulse (harmonics of f0) shaped by vowel formants."""
        t = secs(d)
        n = len(t)
        contour = f0 * (1.06 - 0.12 * t / d) * (1 + 0.012 * np.sin(2 * math.pi * 5.5 * t))
        if shake:
            contour *= 1 + shake * 0.06 * np.sin(2 * math.pi * 9 * t + self.rng.uniform(0, 6))
        phase = 2 * math.pi * np.cumsum(contour) / SR
        F = self.VOWELS[vowel]
        out = np.zeros(n)
        for k in range(1, int(3800 / f0)):
            fk = k * f0
            amp = sum(math.exp(-((fk - fm) / (90 + 0.06 * fm)) ** 2) * g
                      for fm, g in zip(F, (1.0, 0.6, 0.25)))
            amp = amp + 0.02 / k
            out += amp * np.sin(k * phase)
        env = np.minimum(1, t / 0.025) * np.minimum(1, (d - t) / 0.06)
        cons = filt(self.noise(0.035), 1800, 6000) * decay(int(0.035 * SR), 0.012) * 0.25   # consonant
        return seq(cons, out * np.clip(env, 0, 1))

    def babble(self, f0, n_syll, shake=0.0, gap=0.05):
        parts = []
        for i in range(n_syll):
            v = self.rng.choice(list(self.VOWELS))
            d = self.rng.uniform(0.09, 0.18)
            parts.append(self.syllable(f0 * self.rng.uniform(0.93, 1.08), v, d, shake))
            parts.append(silence(gap * self.rng.uniform(0.4, 1.6)))
        return seq(*parts)

    def intercom(self, x, drive=2.2):
        """Booth intercom: narrow band, slightly overdriven, with a faint hiss."""
        x = filt(x, 320, 3200)
        x = np.tanh(norm(x, 1.0) * drive) / np.tanh(drive)
        x = x + filt(self.rng.uniform(-1, 1, len(x)), 2000, 6000) * 0.015
        return norm(x, 0.42)

    # ------------------------------------------------------------------ effects
    def next_call(self, f0):
        """Inspector on the intercom: click, 'NEX-T!', click."""
        click = filt(self.noise(0.012), 800, 5000) * decay(int(0.012 * SR), 0.003)
        ne = self.syllable(f0, 'e', 0.20)
        st = filt(self.noise(0.11), 3500, 9000) * np.minimum(1, secs(0.11) / 0.02) * 0.35
        tt = filt(self.noise(0.02), 1500, 6000) * decay(int(0.02 * SR), 0.005) * 0.6
        voice = seq(silence(0.05), ne, st, silence(0.025), tt, silence(0.05))
        return norm(seq(click * 0.8, self.intercom(voice) * 0.9, click * 0.5), 0.8)

    def steps(self, n=4, gap=0.24):
        parts = [(0.25 + i * gap * self.rng.uniform(0.9, 1.1),
                  filt(self.noise(0.09), 80, 900) * decay(int(0.09 * SR), 0.025)
                  + thump(110, 60, 0.09, 0.03) * 0.6, 0.5 + 0.12 * i) for i in range(n)]
        return norm(mix(*parts), 0.5)

    def shutter(self, down):
        """Lever clunk, then the steel shutter rattling along its rails."""
        lever = ping([310, 790, 1340], 0.12, 0.05) * 0.5 + filt(self.noise(0.12), 200, 3000) * decay(
            int(0.12 * SR), 0.02)
        parts = [(0, lever, 0.7)]
        dur = 0.45
        rumble = filt(self.noise(dur), 40, 260) * np.sin(math.pi * secs(dur) / dur) * 0.9
        parts.append((0.08, rumble, 0.8))
        k, t = 0, 0.08
        while t < 0.08 + dur:
            slat = mix((0, filt(self.noise(0.025), 1500, 7000) * decay(int(0.025 * SR), 0.006), 1),
                       (0, ping([1150 + 90 * (k % 3), 2870, 4300], 0.05, 0.02), 0.4))
            parts.append((t, slat, 0.35 * self.rng.uniform(0.6, 1.0)))
            t += 0.032 if down else 0.036
            k += 1
        end = over(thump(90, 50, 0.3, 0.09), ping([180, 470, 920], 0.4, 0.12) * 0.6)
        parts.append((0.08 + dur, end, 0.9 if down else 0.35))
        return norm(mix(*parts), 0.75)

    def stamp(self, kind):
        """Spring creak, then the rubber stamp hitting paper on the wooden desk."""
        creak = filt(self.noise(0.06), 2500, 6000) * decay(int(0.06 * SR), 0.02) * 0.15
        base = 70 if kind == 'approve' else 62
        hit = over(thump(base * 2.2, base, 0.25, 0.06),
                   filt(self.noise(0.05), 150, 1600) * decay(int(0.05 * SR), 0.01) * 0.9,
                   ping([420, 760], 0.15, 0.04) * 0.25)
        return norm(mix((0, creak, 1), (0.05, hit, 1)), 0.85)

    def paper(self, up):
        d = 0.14 if up else 0.1
        t = secs(d)
        env = np.sin(math.pi * t / d) ** (1.5 if up else 0.6)
        s = filt(self.noise(d), 1200 if up else 500, 7000 if up else 4500) * env
        if not up:
            s = mix((0, s, 1), (0.02, thump(160, 90, 0.06, 0.015), 0.25))
        return norm(s, 0.35 if up else 0.4)

    def page(self):
        d = 0.22
        t = secs(d)
        crisp = filt(self.noise(d), 2000, 9000) * np.exp(-((t - 0.08) / 0.05) ** 2)
        return norm(crisp + filt(self.noise(d), 600, 2500) * np.exp(-((t - 0.1) / 0.06) ** 2) * 0.5, 0.35)

    def citation(self):
        """Dot-matrix printer chattering out a citation slip, then the tear."""
        d = 1.1
        t = secs(d)
        gate = (np.sin(2 * math.pi * 38 * t) > 0.1).astype(float)
        gate *= (np.sin(2 * math.pi * 3.1 * t) > -0.6)
        buzz = np.sign(np.sin(2 * math.pi * 1450 * t)) * 0.3 + np.sign(np.sin(2 * math.pi * 2170 * t)) * 0.2
        head = filt(buzz * gate, 600, 5000)
        feed = filt(self.noise(d), 100, 600) * 0.3
        tear_d = 0.28
        crackle = (self.rng.random(int(tear_d * SR)) < 0.08) * self.rng.uniform(-1, 1, int(tear_d * SR))
        tear = filt(crackle + self.noise(tear_d) * 0.3, 900, 7000) * np.linspace(1, 0.2, int(tear_d * SR))
        beep = np.sin(2 * math.pi * 880 * secs(0.08)) * decay(int(0.08 * SR), 0.05)
        return norm(mix((0, beep, 0.35), (0.12, head + feed, 1), (0.12 + d + 0.05, tear, 0.9)), 0.6)

    def detain(self):
        """Holding-cell buzzer and the bolt of a heavy door."""
        t = secs(0.7)
        buzz = filt(np.sign(np.sin(2 * math.pi * 116 * t)) + 0.5 * np.sign(np.sin(2 * math.pi * 233 * t)),
                    None, 1800) * np.minimum(1, (0.7 - t) / 0.05)
        bolt = over(ping([210, 530, 1170, 1900], 0.6, 0.15),
                    filt(self.noise(0.1), 300, 3000) * decay(int(0.1 * SR), 0.02) * 1.5)
        return norm(mix((0, buzz, 0.5), (0.75, bolt, 1)), 0.8)

    def alarm(self):
        """Air-raid style siren, three rises and falls."""
        d = 3.6
        t = secs(d)
        f = 520 + 380 * (0.5 - 0.5 * np.cos(2 * math.pi * t / 1.2))
        ph = 2 * math.pi * np.cumsum(f) / SR
        s = np.sin(ph) + np.sin(3 * ph) / 3 + np.sin(5 * ph) / 6
        env = np.minimum(1, t / 0.2) * np.minimum(1, (d - t) / 0.4)
        return norm(filt(s, 200, 3000) * env, 0.35)

    def gunshot(self):
        """A rifle shot from the guard post, a few hundred metres away."""
        crack = filt(self.noise(0.05), 800, 6000) * decay(int(0.05 * SR), 0.008)
        body = filt(self.noise(0.35), 60, 700) * decay(int(0.35 * SR), 0.08)
        s = mix((0, crack, 0.6), (0.004, body, 1), (0.004, thump(120, 50, 0.3, 0.08), 0.6))
        s = filt(s, None, 3000)
        return norm(mix((0, s, 1), (0.22, filt(s, None, 1200), 0.3), (0.5, filt(s, None, 800), 0.12)), 0.6)

    def explosion(self):
        d = 3.2
        t = secs(d)
        body = filt(self.noise(d), 20, 380) * np.exp(-t / 0.7) * np.minimum(1, t / 0.004)
        crack = filt(self.noise(0.3), 500, 5000) * decay(int(0.3 * SR), 0.05)
        f = 28 + 40 * np.exp(-t / 0.15)
        sub = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t / 0.9)
        sparse = (self.rng.random(len(t)) < 0.0015 * np.exp(-t / 1.2)) * self.rng.uniform(-1, 1, len(t))
        debris = filt(sparse, 300, 3500) * (t > 0.35)
        s = mix((0, body, 1.4), (0, crack, 0.8), (0, sub, 1.2), (0, debris, 2.0))
        return norm(np.tanh(norm(s, 1.0) * 2.0), 0.95)

    def glass(self):
        parts = [(0, filt(self.noise(0.08), 2000, 9000) * decay(int(0.08 * SR), 0.02), 0.8)]
        for _ in range(26):
            f = self.rng.uniform(2500, 7500)
            parts.append((self.rng.uniform(0, 0.6) ** 1.6, ping([f, f * 1.47, f * 2.13], 0.25, 0.06),
                          self.rng.uniform(0.1, 0.35)))
        return norm(mix(*parts), 0.6)

    def stone(self, hits_metal):
        if hits_metal:
            return norm(over(ping([380, 1010, 1690, 2440, 3270], 1.2, 0.4), thump(200, 90, 0.2, 0.04)), 0.7)
        knock = thump(260, 120, 0.15, 0.03)
        crack = filt(self.noise(0.2), 1500, 8000) * decay(int(0.2 * SR), 0.04)
        return norm(mix((0, knock, 1), (0.01, crack, 0.8), (0.03, self.glass(), 0.6)), 0.7)

    def coins(self):
        parts = []
        for i in range(5):
            f = self.rng.uniform(2600, 4200)
            parts.append((0.06 * i + self.rng.uniform(0, 0.03), ping([f, f * 2.7, f * 4.1], 0.2, 0.05), 0.5))
        parts.append((0, self.paper(False), 0.8))
        return norm(mix(*parts), 0.45)

    def bell(self):
        """End-of-shift bell from the border post: two strikes."""
        b = ping([520, 520 * 2.0, 520 * 2.76, 520 * 5.4, 520 * 0.5], 3.0, 1.4, [1, 0.5, 0.45, 0.2, 0.35])
        return norm(mix((0, b, 1), (0.9, b, 0.8)), 0.5)

    def click(self):
        return norm(filt(self.noise(0.02), 1000, 6000) * decay(int(0.02 * SR), 0.004)
                    + np.sin(2 * math.pi * 1800 * secs(0.02)) * decay(int(0.02 * SR), 0.006) * 0.4, 0.3)

    def blip(self, up):
        """Inspect mode: a soft two-note blip (up = on, down = off)."""
        a, b = (660, 990) if up else (990, 660)
        n = seq(np.sin(2 * math.pi * a * secs(0.05)), np.sin(2 * math.pi * b * secs(0.07)))
        return norm(n * np.minimum(1, (len(n) - np.arange(len(n))) / (0.03 * SR)), 0.2)

    def computer(self):
        """The Ministry Computer reading papers: a drive chatter of square-wave chirps."""
        parts = []
        for f in self.rng.choice([440, 523, 660, 784, 880, 1046], 10):
            t = secs(0.045)
            parts.append(0.6 * np.sign(np.sin(2 * math.pi * f * t)) * decay(len(t), 0.03, 0.002))
            parts.append(np.zeros(int(0.025 * SR)))
        return norm(filt(seq(*parts), None, 3000), 0.18)

    def verdict(self, bad):
        """Comparing two fields: a low double thud for a match, a buzzing sting for a discrepancy."""
        if bad:
            t = secs(0.35)
            s = filt(np.sign(np.sin(2 * math.pi * 185 * t)) + np.sign(np.sin(2 * math.pi * 196 * t)), None, 2400)
            return norm(s * decay(len(t), 0.15, 0.005), 0.4)
        return norm(mix((0, thump(300, 220, 0.12, 0.04), 1), (0.09, thump(400, 300, 0.15, 0.05), 1)), 0.3)

    def ambience(self, d=24.0):
        """Outside the booth: a cold wind, no voices. Loops seamlessly."""
        n = int(d * SR)
        t = np.arange(n) / SR
        s = filt(self.noise(d), 60, 500) * (0.6 + 0.4 * np.sin(2 * math.pi * t / d * 3))
        fade = int(0.5 * SR)                         # crossfade the ends for a clean loop
        s[:fade] = s[:fade] * np.linspace(0, 1, fade) + s[-fade:] * np.linspace(1, 0, fade)
        return norm(s[:n - fade], 0.3)

    def crowd_shout(self):
        parts = []
        for i in range(7):
            parts.append((self.rng.uniform(0, 0.4), self.babble(self.rng.uniform(140, 260), 3, shake=0.5,
                                                                  gap=0.02), self.rng.uniform(0.5, 1)))
        return norm(filt(mix(*parts), 200, 2200), 0.5)


# ===================================================================== music
def instrument(kind, m, beats, spb, vel=1.0):
    """One note: brass, strings, bass, reed (accordion), pluck."""
    f = midi(m)
    d = beats * spb
    rel = {'brass': 0.12, 'strings': 0.35, 'bass': 0.1, 'reed': 0.15, 'pluck': 0.6}[kind]
    t = secs(d + rel)
    n = len(t)
    held = np.clip(1 - (t - d) / rel, 0, 1)
    vib = 1 + 0.004 * np.sin(2 * math.pi * 5.2 * t) * np.minimum(1, t / 0.4)
    if kind == 'reed':                                # two reeds a few cents apart: accordion
        ph1 = 2 * math.pi * f * 1.0025 * t
        ph2 = 2 * math.pi * f * 0.9975 * t
        out = sum((np.sin(k * ph1) + np.sin(k * ph2)) * (1 / k ** 0.9) for k in range(1, 9))
        env = np.minimum(1, t / 0.06) * held * (0.9 + 0.1 * np.sin(2 * math.pi * 0.7 * t))
        return out * env * vel * 0.12
    ph = 2 * math.pi * f * np.cumsum(vib) / SR
    if kind == 'brass':
        att = np.minimum(1, t / 0.05)
        bright = 1.5 + 5 * att * (0.75 + 0.25 * np.exp(-t / 0.3))
        out = sum(np.sin(k * ph) / k * np.exp(-k / bright) for k in range(1, 14))
        return out * att * held * vel * 0.5
    if kind == 'strings':
        att = np.minimum(1, t / 0.25)
        out = sum(np.sin(k * ph) / k for k in range(1, 7))
        return out * att * held * vel * 0.18
    if kind == 'bass':
        out = np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph)
        return out * np.minimum(1, t / 0.01) * np.exp(-t / 0.6) * held * vel * 0.6
    # pluck: a soft guitar-like decay
    out = sum(np.sin(k * ph) / k ** 1.4 * np.exp(-t * k * 1.1) for k in range(1, 7))
    return out * np.minimum(1, t / 0.004) * np.exp(-t / 0.5) * vel * 0.4


QUAL = {'m': (0, 3, 7), 'M': (0, 4, 7), '7': (0, 4, 7, 10)}


def render_song(song, syn):
    """Render a loop: melody, chords, bass and drums onto one buffer (tails wrap to the start)."""
    bpm, meter = song['bpm'], song['meter']
    spb = 60 / bpm
    total_beats = sum(b for _, b in song['melody'])
    n = int(total_beats * spb * SR)
    out = np.zeros(n)

    def put(at_beats, a, g=1.0):
        i = int(at_beats * spb * SR) % n
        end = i + len(a)
        if end <= n:
            out[i:end] += a * g
        else:
            out[i:] += a[:n - i] * g
            out[:end - n] += a[n - i:] * g

    lead = song['lead']
    b = 0.0
    for m, beats in song['melody']:
        if m is not None:
            put(b, instrument(lead, m, beats * 0.92, spb, 1.0))
            if song.get('double'):
                put(b, instrument(lead, m - 12, beats * 0.92, spb, 0.45))
        b += beats
    b = 0.0
    for root, q, beats in song['chords']:
        notes = [root + i for i in QUAL[q]]
        if meter == 4:                                   # march: bass on 1 and 3, chord stabs on 2 and 4
            for k in range(int(beats)):
                if k % 2 == 0:
                    put(b + k, instrument('bass', root - 24 + (7 if k % 4 == 2 else 0), 0.9, spb))
                    put(b + k, syn.kick(), 0.55)
                else:
                    for nn in notes:
                        put(b + k, instrument('brass', nn - 12, 0.45, spb, 0.28))
                    put(b + k, syn.snare(), 0.32)
            put(b, sum(instrument('strings', nn, beats, spb) for nn in notes), 0.8)
        else:                                            # waltz: bass on 1, soft chords on 2 and 3
            for k in range(int(beats)):
                if k % 3 == 0:
                    put(b + k, instrument('bass', root - 24, 0.9, spb, 0.8))
                else:
                    for nn in notes:
                        put(b + k, instrument('pluck', nn - 12, 0.8, spb, 0.5))
        b += beats
    if meter == 4:                                       # snare roll at the end of every 4 bars
        for bar in range(3, int(total_beats / 4), 4):
            for k in range(8):
                put(bar * 4 + 2 + k * 0.25, syn.snare(), 0.10 + 0.03 * k)
    # a small room: a few echoes, wrapped so the loop stays seamless
    wet = np.zeros(n)
    for ms, g in ((31, 0.22), (47, 0.18), (73, 0.14), (109, 0.11), (157, 0.08), (211, 0.06)):
        wet += np.roll(out, int(ms / 1000 * SR)) * g
    out = filt(out + wet, 40, 7000)
    if song.get('crackle'):                              # an old radio / record player
        cr = (syn.rng.random(n) < 0.0004) * syn.rng.uniform(-1, 1, n)
        out = norm(out, 0.9) + filt(cr, 800, 6000) * 0.25 + filt(syn.noise(n / SR), 1000, 5000) * 0.008
    return norm(out, 0.55)


# D minor march. Original melody, written for this game.
D4, E4, F4, G4, A4, Bb4, C5, D5, Cs4, C4 = 62, 64, 65, 67, 69, 70, 72, 74, 61, 60
ANTHEM = dict(bpm=100, meter=4, lead='brass', double=True, melody=[
    (D4, 1), (A4, 1), (A4, 1.5), (G4, .5), (F4, 1), (E4, .5), (F4, .5), (D4, 2),
    (Bb4, 1), (A4, 1), (G4, 1), (F4, 1), (E4, 1.5), (F4, .5), (E4, 2),
    (D4, 1), (A4, 1), (A4, 1.5), (G4, .5), (F4, 1), (G4, .5), (A4, .5), (D5, 2),
    (C5, 1), (Bb4, 1), (A4, 1), (G4, 1), (A4, 3), (None, 1),
    (F4, 1), (F4, .5), (G4, .5), (A4, 2), (Bb4, 1), (A4, .5), (G4, .5), (A4, 2),
    (D5, 1), (C5, 1), (Bb4, 1), (G4, 1), (A4, 2), (E4, 2),
    (D4, 1), (A4, 1), (A4, 1.5), (G4, .5), (F4, 1), (E4, 1), (D4, 1), (Cs4, 1),
    (D4, 1), (F4, 1), (E4, 1), (Cs4, 1), (D4, 3), (None, 1)],
    chords=[(62, 'm', 4), (62, 'm', 4), (67, 'm', 4), (69, 'M', 4),
            (62, 'm', 4), (62, 'm', 4), (67, 'm', 4), (69, 'M', 4),
            (65, 'M', 4), (67, 'm', 4), (70, 'M', 4), (69, 'M', 4),
            (62, 'm', 4), (69, 'M', 4), (62, 'm', 2), (69, '7', 2), (62, 'm', 4)])

# A minor waltz on a tired accordion. Original melody, written for this game.
Gs4, B4, E5, F5 = 68, 71, 76, 77
WALTZ = dict(bpm=84, meter=3, lead='reed', crackle=True, melody=[
    (E5, 2), (D5, 1), (C5, 2), (B4, 1), (A4, 2), (C5, 1), (E4, 3),
    (F4, 1), (A4, 1), (C5, 1), (B4, 2), (A4, 1), (Gs4, 2), (A4, 1), (B4, 3),
    (E5, 2), (D5, 1), (C5, 2), (B4, 1), (A4, 1), (C5, 1), (E5, 1), (F5, 3),
    (E5, 1), (D5, 1), (C5, 1), (B4, 2), (Gs4, 1), (A4, 3), (None, 3)],
    chords=[(69, 'm', 3), (67, 'M', 3), (65, 'M', 3), (64, 'M', 3),
            (62, 'm', 3), (64, 'M', 3), (64, 'M', 3), (64, '7', 3),
            (69, 'm', 3), (67, 'M', 3), (69, 'm', 3), (62, 'm', 3),
            (69, 'm', 3), (64, 'M', 3), (69, 'm', 3), (69, 'm', 3)])


def _drums(syn):
    def kick():
        return thump(120, 48, 0.3, 0.09)

    def snare():
        if not hasattr(syn, '_snare'):
            syn._snare = over(filt(syn.noise(0.18), 1200, 8000) * decay(int(0.18 * SR), 0.045),
                              thump(220, 180, 0.1, 0.03) * 0.4)
        return syn._snare
    syn.kick, syn.snare = kick, snare


# ===================================================================== playback
class Audio:
    """Owns the mixer. Call update(state) every frame; play(name) for effects."""

    def __init__(self, enabled=True):
        global SR
        self.ok = False
        self.mode = 0
        self.sounds = {}
        self.arrays = {}               # built by the worker; turned into Sounds on the main thread
        self.lock = threading.Lock()
        self.want_music = None
        self.now_music = None
        self.amb_level = 0.0
        self.music_ch = self.amb_ch = None
        self.errors = []
        self.volume = 0.1              # master volume 0..1 (the slider)
        if not enabled:
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(44100, -16, 2, 512)
            freq, _, ch = pygame.mixer.get_init()
            pygame.mixer.set_num_channels(24)
            pygame.mixer.set_reserved(2)
        except Exception:              # no audio device: play silently
            return
        SR, self.channels, self.ok = freq, ch, True
        self.music_ch, self.amb_ch = pygame.mixer.Channel(0), pygame.mixer.Channel(1)
        self.worker = threading.Thread(target=self._build, daemon=True)
        self.worker.start()

    # -------------------------------------------------------------- building
    def _put(self, name, arr):
        if not (name.startswith('m_') or name == 'ambience'):     # no clicks at either end
            k = min(len(arr) // 4, int(0.004 * SR))
            arr[:k] *= np.linspace(0, 1, k)
            k = min(len(arr) // 4, int(0.02 * SR))
            arr[-k:] *= np.linspace(1, 0, k)
        with self.lock:
            self.arrays[name] = arr

    def _build(self):
        s = Synth()
        _drums(s)
        jobs = [('next0', lambda: s.next_call(118)), ('next1', lambda: s.next_call(126)),
                ('next2', lambda: s.next_call(112)), ('steps', s.steps),
                ('shutter_down', lambda: s.shutter(True)), ('shutter_up', lambda: s.shutter(False)),
                ('stamp_approve', lambda: s.stamp('approve')), ('stamp_deny', lambda: s.stamp('deny')),
                ('paper_up', lambda: s.paper(True)), ('paper_down', lambda: s.paper(False)),
                ('page', s.page), ('click', s.click), ('blip_on', lambda: s.blip(True)),
                ('blip_off', lambda: s.blip(False)), ('match', lambda: s.verdict(False)),
                ('mismatch', lambda: s.verdict(True)), ('citation', s.citation), ('detain', s.detain),
                ('computer', s.computer), ('coins', s.coins), ('alarm', s.alarm), ('shot', s.gunshot), ('boom', s.explosion),
                ('glass', s.glass), ('stone_glass', lambda: s.stone(False)),
                ('stone_metal', lambda: s.stone(True)), ('bell', s.bell), ('crowd', s.crowd_shout)]
        for i in range(5):              # voices: a few takes each so lines don't all sound alike
            jobs += [(f'voice_m{i}', lambda: s.intercom(s.babble(112, int(s.rng.integers(3, 6))))),
                     (f'voice_f{i}', lambda: s.intercom(s.babble(205, int(s.rng.integers(3, 6))))),
                     (f'voice_nm{i}', lambda: s.intercom(s.babble(130, 4, shake=1.0, gap=0.1))),
                     (f'voice_nf{i}', lambda: s.intercom(s.babble(230, 4, shake=1.0, gap=0.1)))]
        for i in range(3):
            jobs += [(f'voice_guard{i}', lambda: s.intercom(s.babble(88, 3, gap=0.03), 3.0)),
                     (f'voice_chief{i}', lambda: s.intercom(s.babble(98, 5)))]
        jobs += [('ambience', s.ambience), ('m_anthem', lambda: render_song(ANTHEM, s)),
                 ('m_waltz', lambda: render_song(WALTZ, s))]
        for name, fn in jobs:
            try:
                self._put(name, fn())
            except Exception as exc:        # one broken sound must not silence the rest
                self.errors.append(f'{name}: {exc!r}')

    def _to_sound(self, arr):
        a = np.clip(arr, -1, 1)
        a = (a * 32000).astype(np.int16)
        if self.channels == 2:
            a = np.ascontiguousarray(np.column_stack([a, a]))
        return pygame.sndarray.make_sound(a)

    def ready(self, name):
        return name in self.sounds

    def wait_ready(self, timeout=60.0):
        """Tests/tools: block until everything is built."""
        if self.ok:
            self.worker.join(timeout)
            self._collect(99)

    def _collect(self, limit=3):
        with self.lock:
            items = list(self.arrays.items())[:limit]
            for k, _ in items:
                del self.arrays[k]
        for k, a in items:
            self.sounds[k] = self._to_sound(a)

    # -------------------------------------------------------------- playing
    def play(self, name, vol=1.0):
        if not self.ok or self.mode == 2:
            return
        if name.startswith('voice_') or name == 'next':
            takes = [k for k in self.sounds if k.startswith(name if name != 'next' else 'next')
                     and k[len(name):].isdigit()]
            if not takes:
                return
            name = takes[int(pygame.time.get_ticks()) % len(takes)]
        snd = self.sounds.get(name)
        if snd is not None:
            ch = snd.play()
            if ch is not None:
                ch.set_volume(vol * self.volume)

    def cycle_mode(self):
        self.mode = (self.mode + 1) % len(MODES)
        if self.ok and self.mode == 2:
            pygame.mixer.stop()
        return MODES[self.mode]

    def update(self, music=None, ambience=0.0):
        """music: 'anthem' / 'waltz' / None; ambience: 0..1 loudness of the line outside."""
        if not self.ok:
            return
        self._collect()
        want = None if self.mode >= 1 else music
        if want != self.now_music:
            key = 'm_' + want if want else None
            if want is None or key in self.sounds:
                self.music_ch.fadeout(700)
                if want:
                    self.music_ch.play(self.sounds[key], loops=-1, fade_ms=900)
                self.now_music = want
        if self.now_music:
            self.music_ch.set_volume(0.55 * self.volume)
        amb = 0.0 if self.mode == 2 else ambience
        if 'ambience' in self.sounds:
            if amb > 0 and not self.amb_ch.get_busy():
                self.amb_ch.play(self.sounds['ambience'], loops=-1, fade_ms=1200)
            self.amb_level += (amb - self.amb_level) * 0.05
            self.amb_ch.set_volume(self.amb_level * self.volume)
            if amb == 0 and self.amb_level < 0.01 and self.amb_ch.get_busy():
                self.amb_ch.stop()
