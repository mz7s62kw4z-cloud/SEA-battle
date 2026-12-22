"""Синтез звуковых эффектов игры (без чужих записей): 4 вида × 3 варианта.

    pip install numpy scipy
    python tools/make_sounds.py

Результат: assets/sounds/{cannon,hit,sink,fort}_{1,2,3}.wav (моно, 22 050 Гц, 16 бит).
"""
import os
import wave

import numpy as np
from scipy import signal

SR = 22050
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sounds")


# ------------------------------------------------------------------ базовые блоки
def T(dur):
    return np.arange(int(dur * SR)) / SR


def noise(n, rng):
    return rng.standard_normal(n)


def lp(x, fc, order=2):
    return signal.sosfilt(signal.butter(order, min(fc, SR * 0.45), "low", fs=SR, output="sos"), x)


def hp(x, fc, order=2):
    return signal.sosfilt(signal.butter(order, fc, "high", fs=SR, output="sos"), x)


def bp(x, f1, f2, order=2):
    f2 = min(f2, SR * 0.45)
    return signal.sosfilt(signal.butter(order, [f1, f2], "band", fs=SR, output="sos"), x)


def reso(x, f, q):
    b, a = signal.iirpeak(f, q, fs=SR)
    return signal.lfilter(b, a, x)


def env(t, tau, attack=0.002):
    e = np.exp(-t / tau)
    if attack > 0:
        e *= np.clip(t / attack, 0, 1)
    return e


def sweep_sine(t, f0, f1, tau):
    """Синус с частотой, плавно уходящей от f0 к f1."""
    f = f1 + (f0 - f1) * np.exp(-t / tau)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def place(buf, x, at):
    i = int(at * SR)
    if i >= len(buf):
        return
    n = min(len(x), len(buf) - i)
    buf[i:i + n] += x[:n]


def reverb(x, rt60, wet, rng, tone=3000):
    n = int(rt60 * SR)
    t = np.arange(n) / SR
    ir = lp(noise(n, rng), tone) * np.exp(-6.9 * t / rt60)
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
    y = signal.fftconvolve(x, ir)[: len(x) + n]
    out = np.zeros(len(y))
    out[: len(x)] += x * (1 - wet)
    out += y * wet * 0.6
    return out


def finish(x, peak=0.9, fade=0.05, drive=1.3):
    x = np.tanh(drive * x / (np.max(np.abs(x)) + 1e-9))
    nf = int(fade * SR)
    if nf and len(x) > nf:
        x[-nf:] *= np.linspace(1, 0, nf)
    x = x / (np.max(np.abs(x)) + 1e-9) * peak
    # обрезать тишину в конце
    idx = np.where(np.abs(x) > 0.004)[0]
    if len(idx):
        x = x[: idx[-1] + int(0.05 * SR)]
    return x


def save(name, x):
    os.makedirs(OUT, exist_ok=True)
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


# ------------------------------------------------------------------ детали
def crackle(rng, dur, count, f1=1500, f2=7000, tau=0.15, amp=1.0, spread=None):
    """Щепки/треск: много коротких щелчков, гуще в начале."""
    buf = np.zeros(int(dur * SR))
    for _ in range(count):
        at = rng.exponential(tau) if spread is None else rng.uniform(*spread)
        if at >= dur:
            continue
        L = rng.uniform(0.003, 0.016)
        tt = T(L)
        c = bp(noise(len(tt), rng), f1 * rng.uniform(0.7, 1.2), f2 * rng.uniform(0.8, 1.1)) * env(tt, L / 3, 0.0005)
        place(buf, c * amp * rng.uniform(0.3, 1.0) * np.exp(-at / (dur * 0.6)), at)
    return buf


def thud(rng, f0=110, f1=60, tau=0.09, dur=0.5):
    t = T(dur)
    return sweep_sine(t, f0, f1, 0.05) * env(t, tau) + 0.5 * lp(noise(len(t), rng), 300) * env(t, tau * 0.7)


def creak(rng, dur, f_lo=35, f_hi=90, res=(420, 760), q=9, amp=1.0):
    """Скрип дерева: «прилипание-проскальзывание» — серия импульсов с плавающей частотой через резонаторы."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    knots = rng.uniform(f_lo, f_hi, int(dur * 3) + 2)
    f = np.interp(t, np.linspace(0, dur, len(knots)), knots)
    phase = np.cumsum(f) / SR
    pulses = np.zeros(n)
    pulses[np.where(np.diff(np.floor(phase)) > 0)[0]] = 1.0
    y = sum(reso(pulses, r * rng.uniform(0.9, 1.1), q) for r in res)
    gate = np.interp(t, np.linspace(0, dur, 7), rng.uniform(0.2, 1.0, 7))
    return y * gate * amp


def bubbles(rng, dur, count, f_lo=250, f_hi=900, start=0.0, amp=1.0, grow=True):
    buf = np.zeros(int(dur * SR))
    for _ in range(count):
        u = rng.uniform(0, 1)
        at = start + (dur - start) * (u ** (0.6 if grow else 1.6))
        L = rng.uniform(0.02, 0.07)
        tt = T(L)
        f0 = rng.uniform(f_lo, f_hi)
        ph = 2 * np.pi * np.cumsum(f0 * (1 + 2.5 * tt / L)) / SR
        b = np.sin(ph) * np.sin(np.pi * tt / L) ** 2
        place(buf, b * amp * rng.uniform(0.3, 1.0), at)
    return buf


def gurgle(rng, dur, start=0.0, amp=1.0, fc=600):
    n = int(dur * SR)
    t = np.arange(n) / SR
    g = lp(noise(n, rng), fc)
    am = lp(np.abs(noise(n, rng)), 6, 1)
    am = am / (np.max(am) + 1e-9)
    shape = np.clip((t - start) / 0.4, 0, 1) * np.exp(-np.clip(t - start, 0, None) / (dur * 0.7))
    return g * am * shape * amp


def stones(rng, dur, count, tau=0.8, f_lo=300, f_hi=2600, amp=1.0, start=0.0):
    buf = np.zeros(int(dur * SR))
    for _ in range(count):
        at = start + rng.exponential(tau)
        if at >= dur:
            continue
        L = rng.uniform(0.008, 0.05)
        tt = T(L)
        fc = rng.uniform(f_lo, f_hi)
        s = bp(noise(len(tt), rng), fc * 0.6, fc * 1.6) * env(tt, L / 3, 0.001)
        s += 0.6 * sweep_sine(tt, fc * 0.25, fc * 0.18, 0.01) * env(tt, L / 4)
        place(buf, s * amp * rng.uniform(0.25, 1.0), at)
    return buf


def rumble(rng, dur, fc=180, attack=0.15, tau=1.2, amp=1.0):
    t = T(dur)
    return lp(noise(len(t), rng), fc, 4) * np.clip(t / attack, 0, 1) * np.exp(-t / tau) * amp


# ------------------------------------------------------------------ выстрелы
def cannon(v):
    rng = np.random.default_rng(100 + v)
    if v == 1:     # тяжёлое корабельное орудие
        t = T(2.4)
        n = len(t)
        x = 0.6 * hp(noise(n, rng), 1800) * env(t, 0.007, 0.0003)
        x += 1.0 * lp(noise(n, rng), 2200) * env(t, 0.06)
        x += 0.9 * lp(noise(n, rng), 350) * env(t, 0.4, 0.01)
        x += 1.1 * sweep_sine(t, 75, 32, 0.12) * env(t, 0.3)
        x = reverb(x, 1.8, 0.35, rng, 1800)
    elif v == 2:   # сухой резкий хлопок лёгкой пушки
        t = T(1.2)
        n = len(t)
        x = 1.0 * hp(noise(n, rng), 1500) * env(t, 0.012, 0.0002)
        x += 0.9 * lp(noise(n, rng), 4200) * env(t, 0.035)
        x += 0.5 * lp(noise(n, rng), 600) * env(t, 0.15)
        x += 0.6 * sweep_sine(t, 110, 55, 0.05) * env(t, 0.12)
        x = reverb(x, 0.8, 0.25, rng, 4000)
    else:          # далёкий раскатистый выстрел с эхом
        t = T(3.2)
        n = len(t)
        shot = 0.8 * lp(noise(n, rng), 1200) * env(t, 0.08, 0.004)
        shot += 0.9 * lp(noise(n, rng), 260) * env(t, 0.5, 0.02)
        shot += 0.9 * sweep_sine(t, 60, 30, 0.2) * env(t, 0.4)
        x = shot.copy()
        for d, g, fc in ((0.38, 0.45, 700), (0.92, 0.25, 450), (1.6, 0.12, 300)):
            place(x, lp(shot, fc) * g, d)
        x = reverb(x, 2.6, 0.45, rng, 1200)
    return finish(x, drive=1.6)


# ------------------------------------------------------------------ попадания
def hit(v):
    rng = np.random.default_rng(200 + v)
    if v == 1:     # треск дерева
        dur = 1.0
        x = np.zeros(int(dur * SR))
        place(x, 1.0 * thud(rng, 120, 70, 0.08), 0)
        place(x, 0.9 * hp(noise(int(0.05 * SR), rng), 900) * env(T(0.05), 0.012, 0.0003), 0)
        x += 0.8 * crackle(rng, dur, 45, 1500, 7000, 0.12)
        x = reverb(x, 0.6, 0.25, rng, 4000)
    elif v == 2:   # глухой удар ядра в борт
        dur = 1.0
        t = T(dur)
        x = 1.0 * thud(rng, 95, 55, 0.12, dur)
        for f, tau, g in ((145, 0.16, 0.7), (262, 0.1, 0.5), (415, 0.07, 0.35), (660, 0.04, 0.25)):
            x += g * np.sin(2 * np.pi * f * t) * env(t, tau)
        x += 0.3 * crackle(rng, dur, 12, 1200, 4000, 0.06)
        x = reverb(x, 0.7, 0.2, rng, 2500)
    else:          # удар с разлетающимися щепками и всплесками
        dur = 1.6
        x = np.zeros(int(dur * SR))
        place(x, 0.9 * thud(rng, 130, 70, 0.07), 0)
        place(x, 1.0 * hp(noise(int(0.04 * SR), rng), 1200) * env(T(0.04), 0.01, 0.0003), 0)
        x += 0.7 * crackle(rng, dur, 35, 2000, 8000, 0.08)
        for _ in range(9):   # обломки падают в воду
            at = rng.uniform(0.25, 1.2)
            L = rng.uniform(0.05, 0.12)
            place(x, 0.35 * bp(noise(int(L * SR), rng), 400, 2200) * env(T(L), L / 3, 0.003), at)
        x = reverb(x, 0.7, 0.25, rng, 3500)
    return finish(x, drive=1.4)


# ------------------------------------------------------------------ потопление
def sink(v):
    rng = np.random.default_rng(300 + v)
    if v == 1:     # скрип и треск корпуса, корабль уходит под воду
        dur = 4.0
        x = 0.55 * creak(rng, dur, 30, 80, (380, 650, 900), 10)
        for at in sorted(rng.uniform(0.0, 2.2, 5)):
            c = np.zeros(int(0.5 * SR))
            place(c, 0.6 * thud(rng, 90, 50, 0.06), 0)
            c += crackle(rng, 0.5, 18, 1200, 6000, 0.05)
            place(x, c * rng.uniform(0.5, 1.0), at)
        x += 0.5 * gurgle(rng, dur, 1.0, fc=500)
        x += 0.45 * bubbles(rng, dur, 70, start=1.2)
        x *= np.clip((dur - T(dur)) / 1.2, 0, 1) ** 0.7
        x = reverb(x, 1.0, 0.3, rng, 3000)
    elif v == 2:   # разлом корпуса, тяжёлый стон и всплеск
        dur = 4.0
        x = np.zeros(int(dur * SR))
        big = np.zeros(int(1.0 * SR))
        place(big, 1.0 * thud(rng, 80, 40, 0.15, 1.0), 0)
        big += 0.9 * crackle(rng, 1.0, 60, 900, 6000, 0.2)
        place(x, big, 0)
        x += 0.7 * creak(rng, dur, 18, 45, (150, 260, 420), 12)
        L = 1.2
        place(x, 0.7 * bp(noise(int(L * SR), rng), 250, 3000) * env(T(L), 0.35, 0.05), 0.8)
        x += 0.3 * bubbles(rng, dur, 40, 200, 700, start=1.5)
        x *= np.clip((dur - T(dur)) / 1.5, 0, 1) ** 0.6
        x = reverb(x, 1.3, 0.3, rng, 2500)
    else:          # корабль медленно погружается: бульканье и пузыри
        dur = 4.5
        x = 0.35 * creak(rng, dur, 25, 60, (300, 520), 8)
        x += 0.9 * gurgle(rng, dur, 0.2, fc=700)
        x += 0.8 * bubbles(rng, dur, 140, 200, 1100, start=0.3)
        L = 0.8
        place(x, 0.4 * bp(noise(int(L * SR), rng), 300, 2500) * env(T(L), 0.25, 0.03), 0.0)
        x *= np.clip((dur - T(dur)) / 2.0, 0, 1) ** 0.8
        x = reverb(x, 0.9, 0.25, rng, 2500)
    return finish(x, drive=1.3)


# ------------------------------------------------------------------ разрушение форта
def fort(v):
    rng = np.random.default_rng(400 + v)
    if v == 1:     # обвал каменных стен
        dur = 4.0
        x = np.zeros(int(dur * SR))
        place(x, 0.9 * lp(noise(int(0.6 * SR), rng), 1500) * env(T(0.6), 0.12, 0.003), 0)
        place(x, 0.9 * thud(rng, 60, 35, 0.3, 1.0), 0)
        x += 1.0 * rumble(rng, dur, 160, 0.2, 1.3)
        x += 0.9 * stones(rng, dur, 220, 0.9)
        x += 0.12 * hp(noise(len(x), rng), 3000) * np.exp(-T(dur) / 1.5)   # пыль
        x = reverb(x, 1.6, 0.35, rng, 2500)
    elif v == 2:   # взрыв порохового погреба и обломки
        dur = 4.5
        x = np.zeros(int(dur * SR))
        t = T(2.0)
        boom = 1.0 * lp(noise(len(t), rng), 1800) * env(t, 0.12, 0.002)
        boom += 1.1 * lp(noise(len(t), rng), 220, 4) * env(t, 0.7, 0.03)
        boom += 1.2 * sweep_sine(t, 55, 22, 0.25) * env(t, 0.6)
        place(x, boom, 0)
        x += 0.7 * stones(rng, dur, 160, 1.0, start=0.25)
        x += 0.5 * rumble(rng, dur, 120, 0.5, 1.6)
        x = reverb(x, 2.2, 0.4, rng, 1800)
    else:          # долгий грохот катящихся камней
        dur = 5.0
        x = 1.0 * rumble(rng, dur, 200, 0.6, 2.2)
        buf = np.zeros(len(x))
        at = 0.0
        while at < dur - 0.3:   # группы ударов — камни катятся и подпрыгивают
            k = rng.integers(3, 9)
            gap = rng.uniform(0.04, 0.12)
            for i in range(k):
                place(buf, stones(rng, 0.2, 1, 0.001, 300, 1800, 1.0), at + i * gap * rng.uniform(0.7, 1.3))
            at += rng.exponential(0.35)
        x += 0.8 * buf * np.exp(-T(dur) / 2.5)
        place(x, 0.7 * thud(rng, 70, 40, 0.25, 0.8), 0)
        x = reverb(x, 1.8, 0.4, rng, 2200)
    return finish(x, drive=1.5)


GENERATORS = {"cannon": cannon, "hit": hit, "sink": sink, "fort": fort}


def main():
    for name, gen in GENERATORS.items():
        for v in (1, 2, 3):
            x = gen(v)
            save(f"{name}_{v}", x)
            print(f"{name}_{v}.wav  {len(x) / SR:.1f} с")


if __name__ == "__main__":
    main()
