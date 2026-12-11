"""
Создаёт музыку и звуки для рекламного ролика (своя музыка — без проблем с авторскими правами).
120 BPM, ля минор. Все удары совпадают со склейками в promo.html.
Запуск:  py promo/music.py   ->  promo/music.wav
"""
import array
import math
import random
import wave
from pathlib import Path

SR = 44100
DUR = 30.0
N = int(SR * DUR)
BEAT = 0.5  # 120 BPM
buf = array.array("d", bytes(8 * N))
random.seed(3)
TAU = 2 * math.pi


def add(t0, samples, gain=1.0):
    i0 = int(t0 * SR)
    for j, s in enumerate(samples):
        k = i0 + j
        if 0 <= k < N:
            buf[k] += s * gain


# ---------- Инструменты ----------

def make_kick():
    out, ph = [], 0.0
    for i in range(int(0.45 * SR)):
        t = i / SR
        ph += TAU * (44 + 120 * math.exp(-t * 30)) / SR
        out.append(math.sin(ph) * math.exp(-t * 6.5) * min(1, t / 0.002))
    return out


def make_noise(dur, decay, hp=True, lp=1.0):
    out, prev, low = [], 0.0, 0.0
    for i in range(int(dur * SR)):
        x = random.uniform(-1, 1)
        y = x - prev if hp else x
        prev = x
        low += (y - low) * lp
        out.append(low * math.exp(-i / SR * decay))
    return out


def make_bass(f, dur=0.23):
    out = []
    for i in range(int(dur * SR)):
        t = i / SR
        env = min(1, t / 0.004) * math.exp(-t * 7)
        s = sum(math.sin(TAU * f * h * t) / h for h in (1, 2, 3, 4))
        out.append(s * env * 0.6)
    return out


def make_pluck(f, dur=0.6):
    """Карплус-Стронг — звук щипка струны"""
    period = max(2, int(SR / f))
    ring = [random.uniform(-1, 1) for _ in range(period)]
    out = []
    for i in range(int(dur * SR)):
        a = ring[i % period]
        b = ring[(i + 1) % period]
        ring[i % period] = 0.497 * (a + b)
        out.append(a * math.exp(-i / SR * 3.5))
    return out


def make_pad(freqs, dur):
    out = []
    for i in range(int(dur * SR)):
        t = i / SR
        env = min(1, t / 0.4) * min(1, (dur - t) / 0.4)
        s = 0.0
        for f in freqs:
            s += math.sin(TAU * f * t) + 0.5 * math.sin(TAU * f * 1.006 * t) + 0.25 * math.sin(TAU * f * 2.003 * t)
        out.append(s * env / len(freqs))
    return out


def make_whoosh(dur=0.9):
    out, low = [], 0.0
    for i in range(int(dur * SR)):
        p = i / (dur * SR)
        amp = math.sin(math.pi * p) ** 2
        low += (random.uniform(-1, 1) - low) * (0.02 + 0.35 * p)
        out.append(low * amp * 3)
    return out


def make_riser(dur):
    out, ph = [], 0.0
    for i in range(int(dur * SR)):
        p = i / (dur * SR)
        ph += TAU * (180 + 1400 * p * p) / SR
        out.append((random.uniform(-1, 1) * 0.5 + math.sin(ph) * 0.5) * p ** 2)
    return out


def make_impact():
    out, ph = [], 0.0
    for i in range(int(1.6 * SR)):
        t = i / SR
        ph += TAU * (38 + 70 * math.exp(-t * 12)) / SR
        out.append(math.sin(ph) * math.exp(-t * 2.5) + random.uniform(-1, 1) * 0.5 * math.exp(-t * 9))
    return out


def make_tone(freqs, dur, decay):
    return [sum(math.sin(TAU * f * i / SR) for f in freqs) / len(freqs) * math.exp(-i / SR * decay) * min(1, i / 60)
            for i in range(int(dur * SR))]


def make_pop():
    out, ph = [], 0.0
    for i in range(int(0.09 * SR)):
        t = i / SR
        ph += TAU * (380 + 900 * t / 0.09) / SR
        out.append(math.sin(ph) * math.exp(-t * 40))
    return out


def make_scribble(dur=0.4):
    out, low = [], 0.0
    for i in range(int(dur * SR)):
        t = i / SR
        low += (random.uniform(-1, 1) - low) * 0.25
        out.append(low * (0.5 + 0.5 * math.sin(TAU * 11 * t)) * min(1, t / 0.03) * min(1, (dur - t) / 0.05))
    return out


KICK = make_kick()
CLAP = make_noise(0.22, 16, lp=0.35)
HAT = make_noise(0.05, 80)
OPEN_HAT = make_noise(0.18, 22)
WHOOSH = make_whoosh()
IMPACT = make_impact()
POP = make_pop()
CLICK = make_noise(0.03, 160, lp=0.5)
TICK = make_tone([2100], 0.03, 120)
DING = make_tone([1318.5, 1975.5], 0.9, 5)
COIN = make_tone([1568, 2093], 0.25, 14)
STAMP = [k * 0.8 + n for k, n in zip(KICK, make_noise(0.45, 14, hp=False, lp=0.2))]
SCRIBBLE = make_scribble()

# Аккорды по тактам (такт = 2 секунды): Am, F, C, G
CHORDS = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
ROOTS = [55.0, 43.65, 65.41, 49.0]


def bar(t):
    return int(t // 2) % 4


# ---------- Аранжировка ----------

# Подложка (пэд) на всё время
for b in range(15):
    add(b * 2.0, make_pad(CHORDS[b % 4], 2.0), 0.055 if b > 1 else 0.07)

# 0–3.5: «тетрадка» — тиканье часов, карандаш, штампы, нарастание
for i in range(7):
    add(i * BEAT, TICK, 0.35)
for t in (0.45, 0.95, 1.45, 1.95, 2.3):
    add(t, SCRIBBLE, 0.14)
add(2.4, STAMP, 0.55)
add(2.8, STAMP, 0.55)
add(2.1, make_riser(1.35), 0.22)

# Переходы
for t in (3.4, 6.75, 14.2, 19.2, 24.2):
    add(t, WHOOSH, 0.45)
add(4.4, IMPACT, 0.9)
add(14.5, IMPACT, 0.45)
add(24.5, IMPACT, 0.8)
add(13.6, make_riser(0.9), 0.15)
add(23.6, make_riser(0.9), 0.18)

# Ритм
hits = 0
t = 4.5
while t < 29.0 - 1e-6:
    pos = round(t / BEAT)  # номер доли
    in_break = 14.0 <= t < 14.5 or 24.0 <= t < 24.5
    if not in_break:
        add(t, KICK, 0.85)
        if t >= 7.0 and pos % 2 == 1:
            add(t, CLAP, 0.32)
        if t >= 7.0:
            add(t + BEAT / 2, OPEN_HAT if pos % 4 == 3 else HAT, 0.14)
        if t >= 19.5:
            add(t + BEAT / 4, HAT, 0.07)
            add(t + 3 * BEAT / 4, HAT, 0.07)
    # Бас восьмыми
    if t >= 7.0 and not in_break:
        root = ROOTS[bar(t)]
        add(t, make_bass(root), 0.3)
        add(t + BEAT / 2, make_bass(root * 2), 0.22)
    # Арпеджио щипком
    chord = CHORDS[bar(t)]
    for k in range(2):
        note = chord[(pos * 2 + k) % 3] * (2 if (pos + k) % 4 == 3 else 1)
        add(t + k * BEAT / 2, make_pluck(note), 0.2)
    t += BEAT

# Финал
add(29.0, IMPACT, 0.7)
add(29.0, make_pad(CHORDS[0], 1.0), 0.08)

# Звуки к картинке
add(8.6, CLICK, 0.6)
add(8.6, POP, 0.25)
add(9.6, CLICK, 0.6)
add(9.6, POP, 0.25)
add(9.9, DING, 0.35)
add(10.0, COIN, 0.3)
for i in range(10):  # счётчик выручки
    add(15.0 + i * 0.1, COIN, 0.12)
for t in (16.0, 16.8, 17.1, 17.4, 19.8, 20.2, 20.6, 21.0, 25.6, 26.2):
    add(t, POP, 0.3)
add(18.3, STAMP, 0.4)
add(24.7, STAMP, 0.35)
add(25.0, STAMP, 0.35)

# ---------- Сведение ----------
peak = 0.0
for i in range(N):
    fade = min(1.0, i / (0.02 * SR), (N - i) / (0.8 * SR))
    v = math.tanh(buf[i] * 1.2) * fade
    buf[i] = v
    peak = max(peak, abs(v))

out = Path(__file__).parent / "music.wav"
with wave.open(str(out), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    data = array.array("h", (int(v / peak * 0.92 * 32767) for v in buf))
    w.writeframes(data.tobytes())
print("Готово:", out)
