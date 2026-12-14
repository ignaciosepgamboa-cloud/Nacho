"""Audio para los shorts: efectos de sonido sintetizados + música procedural + mezcla.

Todo se genera con numpy (no hace falta internet ni bancos de sonido). Si el usuario
deja archivos propios, tienen prioridad:
    assets/sfx/<nombre>.wav|mp3     -> reemplaza al efecto sintetizado de ese nombre
    assets/music/<archivo>          -> se usa con "music": {"file": "assets/music/archivo.mp3"}

Uso:
    python3 audio.py mix --cues sfx_cues.json --spec guion.json --out audio.wav
    python3 audio.py demo --out carpeta      # exporta todos los efectos y estilos de música para escucharlos
"""
import argparse
import json
import math
import os
import subprocess
import sys
import wave

import numpy as np

SR = 44100
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, "..", "assets"))


# --------------------------------------------------------------------------- utilidades

def t_arr(d):
    return np.arange(int(SR * d)) / SR


def env_adsr(n, a=0.005, d=0.05, s=0.6, r=0.1):
    a_n, d_n, r_n = int(a * SR), int(d * SR), int(r * SR)
    s_n = max(n - a_n - d_n - r_n, 0)
    e = np.concatenate([np.linspace(0, 1, a_n, False), np.linspace(1, s, d_n, False),
                        np.full(s_n, s), np.linspace(s, 0, r_n)])
    return np.pad(e, (0, max(0, n - len(e))))[:n]


def exp_decay(n, k):
    return np.exp(-np.arange(n) / SR * k)


def sweep(f0, f1, d, shape="exp", wave_="sine"):
    t = t_arr(d)
    if shape == "exp":
        f = f0 * (f1 / f0) ** (t / d)
    else:
        f = f0 + (f1 - f0) * t / d
    ph = 2 * np.pi * np.cumsum(f) / SR
    if wave_ == "square":
        return np.sign(np.sin(ph)) * 0.6
    if wave_ == "tri":
        return 2 / np.pi * np.arcsin(np.sin(ph))
    if wave_ == "saw":
        return 2 * ((ph / (2 * np.pi)) % 1) - 1
    return np.sin(ph)


def lowpass(x, cutoff):
    # filtro de 1 polo (suficiente para suavizar ruidos)
    a = math.exp(-2 * math.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    # vectorizado por bloques con lfilter manual sería mejor; esto es rápido para clips cortos
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def lp_fast(x, cutoff):
    """Lowpass aproximado vía FFT (rápido para señales largas)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / np.sqrt(1 + (f / cutoff) ** 4)
    return np.fft.irfft(X, len(x))


def hp_fast(x, cutoff):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / np.sqrt(1 + (cutoff / np.maximum(f, 1)) ** 4)
    return np.fft.irfft(X, len(x))


def noise(d, seed=0):
    return np.random.default_rng(seed).uniform(-1, 1, int(SR * d))


def norm(x, peak=0.9):
    m = np.max(np.abs(x)) or 1
    return x / m * peak


def concat(*xs):
    return np.concatenate(xs)


def addmix(a, b, gb=1.0):
    """Suma dos señales de distinto largo."""
    n = max(len(a), len(b))
    out = np.zeros(n)
    out[:len(a)] += a
    out[:len(b)] += b * gb
    return out


def sil(d):
    return np.zeros(int(SR * d))


# --------------------------------------------------------------------------- efectos

def sfx_pop():
    d = 0.09
    t = t_arr(d)
    x = sweep(900, 220, d) * exp_decay(len(t), 45)
    x += noise(d, 1) * exp_decay(len(t), 120) * 0.3
    return norm(x)


def sfx_boing():
    d = 0.55
    t = t_arr(d)
    f = 180 + 260 * (1 - np.exp(-t * 8)) + 35 * np.sin(2 * np.pi * 18 * t) * np.exp(-t * 3)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * exp_decay(len(t), 6)
    x += 0.3 * np.sin(2 * 2 * np.pi * np.cumsum(f) / SR) * exp_decay(len(t), 9)
    return norm(x)


def sfx_hop():
    return norm(sweep(300, 700, 0.12, wave_="tri") * env_adsr(int(0.12 * SR), 0.005, 0.05, 0.5, 0.05)) * 0.8


def sfx_thud():
    d = 0.25
    t = t_arr(d)
    x = np.sin(2 * np.pi * np.cumsum(110 * np.exp(-t * 6) + 45) / SR) * exp_decay(len(t), 18)
    x += lp_fast(noise(d, 2), 400) * exp_decay(len(t), 40) * 2
    return norm(x)


def sfx_bonk():
    d = 0.3
    t = t_arr(d)
    x = np.sin(2 * np.pi * 520 * t) * exp_decay(len(t), 16)
    x += 0.6 * np.sin(2 * np.pi * 1310 * t) * exp_decay(len(t), 25)
    return norm(addmix(x, sfx_thud(), 0.5))


def sfx_whoosh():
    d = 0.45
    t = t_arr(d)
    n = noise(d, 3)
    e = np.sin(np.pi * t / d) ** 2
    x = lp_fast(n, 2500) * e + 0.3 * hp_fast(n, 3000) * e * 0.4
    return norm(x) * 0.9


def sfx_whoosh_hit():
    w = sfx_whoosh()
    h = sfx_thud()
    out = np.zeros(len(w) + len(h) // 2)
    out[:len(w)] += w * 0.7
    out[int(len(w) * 0.8):int(len(w) * 0.8) + len(h)] += h[:len(out) - int(len(w) * 0.8)]
    return norm(out)


def sfx_ding():
    d = 1.2
    t = t_arr(d)
    f = 1318.5
    x = sum(a * np.sin(2 * np.pi * f * m * t) * exp_decay(len(t), k)
            for a, m, k in ((1, 1, 3), (0.5, 2.76, 6), (0.25, 5.4, 9)))
    return norm(x)


def sfx_huh():  # "¿eh?" pregunta ascendente
    d = 0.35
    x = sweep(260, 520, d, wave_="tri") * env_adsr(int(d * SR), 0.01, 0.05, 0.8, 0.12)
    return norm(x) * 0.8


def sfx_blip(seed=None):
    rng = np.random.default_rng(seed)
    f = rng.choice([392, 440, 494, 523, 587, 659])
    d = 0.07
    x = np.sign(np.sin(2 * np.pi * f * t_arr(d))) * env_adsr(int(d * SR), 0.003, 0.02, 0.5, 0.03)
    return lp_fast(x, 3500) * 0.6


def sfx_squeak():
    d = 0.18
    t = t_arr(d)
    f = 900 + 500 * np.sin(np.pi * t / d)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_adsr(len(t), 0.01, 0.05, 0.7, 0.06)
    return norm(x) * 0.7


def sfx_click():
    d = 0.06
    x = noise(d, 9) * exp_decay(int(d * SR), 150) + np.sin(2 * np.pi * 2200 * t_arr(d)) * exp_decay(int(d * SR), 90)
    return norm(x)


def sfx_slide_up():
    return norm(sweep(300, 1400, 0.5, wave_="sine") * env_adsr(int(0.5 * SR), 0.02, 0.1, 0.8, 0.1)) * 0.7


def sfx_slide_down():
    return norm(sweep(1400, 250, 0.6) * env_adsr(int(0.6 * SR), 0.02, 0.1, 0.8, 0.1)) * 0.7


def sfx_whistle_down():  # caída de dibujo animado
    d = 0.8
    t = t_arr(d)
    f = 2000 * (0.25 ** (t / d)) * (1 + 0.01 * np.sin(2 * np.pi * 6 * t))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_adsr(len(t), 0.05, 0.1, 0.8, 0.1)
    return norm(x) * 0.5


def sfx_rumble():
    d = 1.0
    x = lp_fast(noise(d, 5), 150) * env_adsr(int(d * SR), 0.05, 0.2, 0.7, 0.4)
    return norm(x)


def sfx_sparkle():
    out = np.zeros(int(0.9 * SR))
    for i, f in enumerate([1568, 2093, 2637, 3136, 2637, 3520]):
        st = int(i * 0.07 * SR)
        s = np.sin(2 * np.pi * f * t_arr(0.4)) * exp_decay(int(0.4 * SR), 10)
        out[st:st + len(s)] += s[:len(out) - st]
    return norm(out) * 0.6


def sfx_confetti():
    x = sfx_pop()
    out = np.zeros(int(1.0 * SR))
    out[:len(x)] += x
    rng = np.random.default_rng(4)
    for _ in range(18):
        st = int(rng.uniform(0.05, 0.7) * SR)
        c = sfx_click() * rng.uniform(0.1, 0.3)
        out[st:st + len(c)] += c
    s = sfx_sparkle() * 0.5
    out[:len(s)] += s
    return norm(out)


def sfx_rimshot():  # ba-dum-tss
    out = np.zeros(int(1.3 * SR))

    def drum(f, d, k):
        t = t_arr(d)
        return np.sin(2 * np.pi * np.cumsum(f * np.exp(-t * 10) + f * 0.5) / SR) * exp_decay(len(t), k)

    def snare(d):
        return (hp_fast(noise(d, 7), 1500) * 0.7 + np.sin(2 * np.pi * 190 * t_arr(d)) * 0.4) * exp_decay(int(d * SR), 22)

    cym = hp_fast(noise(1.0, 8), 6000) * exp_decay(int(1.0 * SR), 4)
    for st, x in ((0.0, snare(0.2)), (0.18, drum(160, 0.25, 14)), (0.36, addmix(cym * 0.9, drum(70, 0.3, 10)))):
        i = int(st * SR)
        out[i:i + len(x)] += x[:len(out) - i]
    return norm(out)


def sfx_sad_trombone():
    notes = [(293.7, 0.35), (277.2, 0.35), (261.6, 0.35), (246.9, 1.1)]
    parts = []
    for i, (f, d) in enumerate(notes):
        t = t_arr(d)
        vib = 1 + (0.02 * np.sin(2 * np.pi * 5 * t) if i == 3 else 0)
        ph = 2 * np.pi * np.cumsum(f * vib) / SR
        x = sum((1 / k) * np.sin(k * ph) for k in range(1, 8))
        parts.append(lp_fast(x, 1500) * env_adsr(len(t), 0.03, 0.05, 0.8, 0.1))
    return norm(concat(*parts))


def sfx_alarm():
    out = []
    for i in range(4):
        out.append(sweep(700, 1100, 0.25, "lin", "square"))
        out.append(sweep(1100, 700, 0.25, "lin", "square"))
    x = concat(*out)
    return norm(lp_fast(x, 3000)) * 0.6


def sfx_splat():
    d = 0.35
    x = lp_fast(noise(d, 11), 1200) * exp_decay(int(d * SR), 12)
    x += sweep(200, 60, d) * exp_decay(int(d * SR), 15)
    return norm(x)


def sfx_coin():
    a = np.sin(2 * np.pi * 988 * t_arr(0.08))
    b = np.sin(2 * np.pi * 1319 * t_arr(0.45)) * exp_decay(int(0.45 * SR), 7)
    return norm(np.sign(concat(a, b)) * 0.4 + concat(a, b) * 0.6) * 0.7


def sfx_drumroll():
    d = 2.0
    out = np.zeros(int(d * SR))
    t = 0.0
    while t < d - 0.1:
        x = hp_fast(noise(0.08, int(t * 1000)), 800) * exp_decay(int(0.08 * SR), 40) * (0.4 + 0.6 * t / d)
        i = int(t * SR)
        out[i:i + len(x)] += x[:len(out) - i]
        t += 0.045
    return norm(out) * 0.8


def sfx_record_scratch():
    d = 0.4
    t = t_arr(d)
    f = 600 + 500 * np.sin(2 * np.pi * 5 * t)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3 + hp_fast(noise(d, 12), 1200) * 0.7
    return norm(x * env_adsr(len(t), 0.005, 0.1, 0.7, 0.1))


def sfx_honk():
    d = 0.4
    t = t_arr(d)
    ph = 2 * np.pi * 330 * t
    x = sum(np.sin(k * ph) / k for k in range(1, 12))
    return norm(lp_fast(x, 2000) * env_adsr(len(t), 0.01, 0.05, 0.9, 0.05))


def sfx_tick():
    return sfx_click() * 0.5


def sfx_explosion():
    d = 1.4
    x = lp_fast(noise(d, 13), 600) * exp_decay(int(d * SR), 3.5)
    x += sweep(90, 30, d) * exp_decay(int(d * SR), 4)
    return norm(x)


def sfx_magic():
    return norm(addmix(sfx_sparkle(), sfx_slide_up(), 0.3))


def sfx_gulp():
    d = 0.25
    x = sweep(500, 150, d, wave_="sine") * env_adsr(int(d * SR), 0.01, 0.05, 0.6, 0.1)
    return norm(x)


def sfx_clunk():  # pieza metálica que encaja
    d = 0.35
    t = t_arr(d)
    x = np.sin(2 * np.pi * np.cumsum(140 * np.exp(-t * 8) + 60) / SR) * exp_decay(len(t), 16)
    for f, a, k in ((870, 0.35, 30), (1630, 0.25, 40), (2410, 0.15, 55)):
        x += a * np.sin(2 * np.pi * f * t) * exp_decay(len(t), k)
    x += hp_fast(noise(d, 31), 2000) * exp_decay(len(t), 70) * 0.5
    return norm(x)


def sfx_ratchet():  # llave de impacto "brrrt"
    d = 0.6
    out = np.zeros(int(d * SR))
    tt = 0.0
    k = 0
    while tt < d - 0.03:
        c = hp_fast(noise(0.02, 40 + k), 1500) * exp_decay(int(0.02 * SR), 200)
        c += np.sin(2 * np.pi * 3100 * t_arr(0.02)) * exp_decay(int(0.02 * SR), 150) * 0.5
        i = int(tt * SR)
        out[i:i + len(c)] += c[:len(out) - i]
        tt += 0.028
        k += 1
    return norm(out * env_adsr(len(out), 0.01, 0.05, 0.9, 0.08)) * 0.8


def sfx_spray():  # pintura en aerosol
    d = 1.2
    x = hp_fast(noise(d, 33), 3500) * env_adsr(int(d * SR), 0.05, 0.1, 0.85, 0.25)
    return norm(lp_fast(x, 9000)) * 0.6


def sfx_engine_rev():  # V12: arranque + acelerón
    d = 2.6
    t = t_arr(d)
    rpm = 1200 + 6300 * np.clip((t - 0.5) / 1.4, 0, 1) ** 1.6 * (1 - 0.25 * np.clip((t - 2.0) / 0.6, 0, 1))
    f = rpm / 60 * 6  # 12 cilindros, 4 tiempos -> 6 explosiones por vuelta
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sin(k * ph + 0.3 * k) / k ** 0.9 for k in range(1, 14))
    x = lp_fast(x, 3200) + 0.15 * lp_fast(noise(d, 34), 1500)
    x *= (0.4 + 0.6 * np.clip((t - 0.3) / 1.0, 0, 1)) * env_adsr(len(t), 0.05, 0.1, 1.0, 0.4)
    start = sfx_ratchet()[: int(0.4 * SR)] * 0.4
    x[: len(start)] += start
    return norm(np.tanh(x * 1.8))


SFX = {k[4:]: v for k, v in globals().items() if k.startswith("sfx_") and callable(v)}


def load_audio_file(path):
    """Decodifica cualquier audio a mono float32 44.1 kHz usando ffmpeg."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def get_sfx(name, seed=None):
    for ext in ("wav", "mp3", "ogg", "flac"):
        p = os.path.join(ASSETS, "sfx", f"{name}.{ext}")
        if os.path.exists(p):
            return load_audio_file(p)
    if name not in SFX:
        print(f"[audio] efecto desconocido '{name}', uso 'pop'", file=sys.stderr)
        name = "pop"
    if name == "blip":
        return sfx_blip(seed)
    return SFX[name]()


# --------------------------------------------------------------------------- música

NOTE = {n: i for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}


def midi_f(m):
    return 440 * 2 ** ((m - 69) / 12)


MOODS = {
    #           bpm, escala, progresión (grados), instrumento, batería, swing
    "happy": dict(bpm=118, key="C", minor=False, prog=[0, 4, 5, 3], lead="marimba", drums="pop", bass="pluck"),
    "silly": dict(bpm=132, key="F", minor=False, prog=[0, 4, 0, 4], lead="pizz", drums="oompah", bass="tuba"),
    "sneaky": dict(bpm=100, key="D", minor=True, prog=[0, 0, 3, 4], lead="pizz", drums="sneak", bass="pizz_bass"),
    "chill": dict(bpm=82, key="A", minor=False, prog=[3, 4, 2, 5], lead="ep", drums="lofi", bass="sine"),
    "epic": dict(bpm=140, key="E", minor=True, prog=[0, 5, 2, 6], lead="saw", drums="epic", bass="saw"),
    "mystery": dict(bpm=90, key="B", minor=True, prog=[0, 5, 3, 4], lead="bell", drums="none", bass="sine"),
    "hypnotic": dict(bpm=110, key="G", minor=False, prog=[0, 3, 0, 3], lead="bell", drums="lofi", bass="sine"),
}


def scale(key, minor):
    root = 60 + NOTE[key]
    steps = [0, 2, 3, 5, 7, 8, 10] if minor else [0, 2, 4, 5, 7, 9, 11]
    return root, steps


def instrument(kind, f, d, vel=1.0):
    n = int(d * SR)
    t = np.arange(n) / SR
    if kind == "marimba":
        x = np.sin(2 * np.pi * f * t) * np.exp(-t * 7) + 0.25 * np.sin(2 * np.pi * f * 3.93 * t) * np.exp(-t * 20)
    elif kind == "pizz":
        x = sum(np.sin(2 * np.pi * f * k * t) / k ** 1.3 for k in range(1, 7)) * np.exp(-t * 14)
    elif kind == "bell":
        x = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2.4 * t) * np.exp(-t * 4)) * np.exp(-t * 3)
    elif kind == "ep":  # piano eléctrico suave
        mod = np.sin(2 * np.pi * f * t) * 1.2 * np.exp(-t * 4)
        x = np.sin(2 * np.pi * f * t + mod) * np.exp(-t * 2.5)
    elif kind == "saw":
        x = lp_fast(sum(np.sin(2 * np.pi * f * k * t) / k for k in range(1, 10)), 2200) * env_adsr(n, 0.01, 0.1, 0.6, 0.1)
    elif kind == "pluck":
        x = sum(np.sin(2 * np.pi * f * k * t) / k ** 2 for k in range(1, 5)) * np.exp(-t * 9)
    elif kind == "tuba":
        x = lp_fast(sum(np.sin(2 * np.pi * f * k * t) / k for k in range(1, 8)), 600) * env_adsr(n, 0.02, 0.05, 0.7, 0.05)
    elif kind == "pizz_bass":
        x = sum(np.sin(2 * np.pi * f * k * t) / k ** 1.5 for k in range(1, 5)) * np.exp(-t * 10)
    else:  # sine
        x = np.sin(2 * np.pi * f * t) * env_adsr(n, 0.01, 0.1, 0.8, 0.08)
    fade = min(n, int(0.01 * SR))
    if fade:
        x[-fade:] *= np.linspace(1, 0, fade)
    return x * vel


def drum_hit(kind):
    if kind == "kick":
        d = 0.3
        t = t_arr(d)
        return np.sin(2 * np.pi * np.cumsum(50 + 120 * np.exp(-t * 30)) / SR) * exp_decay(len(t), 9)
    if kind == "snare":
        d = 0.2
        return (hp_fast(noise(d, 21), 1800) * 0.6 + np.sin(2 * np.pi * 185 * t_arr(d)) * 0.4) * exp_decay(int(d * SR), 20)
    if kind == "hat":
        d = 0.05
        return hp_fast(noise(d, 22), 7000) * exp_decay(int(d * SR), 60) * 0.5
    if kind == "snap":
        d = 0.08
        return hp_fast(noise(d, 23), 2500) * exp_decay(int(d * SR), 60) * 0.8
    return np.zeros(10)


DRUMS = {  # 8 corcheas por compás: lista de (paso, golpe, vol)
    "pop": [(0, "kick", 1), (2, "snare", .7), (4, "kick", 1), (6, "snare", .7)] + [(i, "hat", .5) for i in range(8)],
    "oompah": [(0, "kick", 1), (2, "snare", .5), (4, "kick", .9), (6, "snare", .5)],
    "sneak": [(0, "kick", .7), (3, "snap", .6), (4, "kick", .5), (7, "snap", .6)],
    "lofi": [(0, "kick", .8), (3, "kick", .5), (4, "snare", .5)] + [(i, "hat", .3) for i in range(0, 8, 2)],
    "epic": [(0, "kick", 1), (1, "kick", .6), (2, "snare", .9), (4, "kick", 1), (5, "kick", .6), (6, "snare", .9)]
            + [(i, "hat", .4) for i in range(8)],
    "none": [],
}


def make_music(mood="happy", duration=12.0, seed=1, bpm=None):
    m = dict(MOODS.get(mood, MOODS["happy"]))
    bpm = bpm or m["bpm"]
    beat = 60 / bpm
    eighth = beat / 2
    bar = beat * 4
    root, steps = scale(m["key"], m["minor"])
    rng = np.random.default_rng(seed)
    total = int((duration + 1) * SR)
    mix = np.zeros(total)

    def add(x, at, vol):
        i = int(at * SR)
        if i >= total:
            return
        j = min(total, i + len(x))
        mix[i:j] += x[:j - i] * vol

    def deg(d, octave=0):
        o, s = divmod(d, 7)
        return root + steps[s] + 12 * (o + octave)

    # melodía: motivo de 1 compás generado y repetido con variación
    motif = []
    pos = 0
    rhythm_opts = [[1, 1, 2, 1, 1, 2], [2, 1, 1, 2, 2], [1, 1, 1, 1, 2, 2], [3, 1, 2, 2]]
    rhythm = rhythm_opts[rng.integers(len(rhythm_opts))]
    for r in rhythm:
        motif.append((pos, r, int(rng.choice([0, 2, 4, 2, 4, 7]))))
        pos += r
    nbars = int(math.ceil(duration / bar)) + 1
    for b in range(nbars):
        chord = m["prog"][b % len(m["prog"])]
        t0 = b * bar
        # bajo
        bass_kind = m["bass"]
        if m["drums"] == "oompah":
            for k in range(4):
                n = deg(chord + (0 if k % 2 == 0 else 4), -2)
                add(instrument(bass_kind, midi_f(n), beat * 0.6), t0 + k * beat, 0.5)
        else:
            for k in range(0, 8, 2 if bass_kind != "sine" else 4):
                n = deg(chord + (4 if (k == 6 and bass_kind != "sine") else 0), -2)
                add(instrument(bass_kind, midi_f(n), eighth * (2 if bass_kind != "sine" else 4) * 0.95), t0 + k * eighth, 0.5)
        # acordes suaves
        if m["lead"] in ("ep", "bell", "marimba"):
            for d in (0, 2, 4):
                add(instrument("ep" if m["lead"] != "bell" else "bell", midi_f(deg(chord + d, -1)), bar * 0.9), t0, 0.12)
        # melodía (silencio en el primer compás de cada 4 para respirar)
        if b % 4 != 3:
            for p, r, dgr in motif:
                n = deg(chord + dgr + (rng.integers(-1, 2) if b % 2 else 0), 0)
                add(instrument(m["lead"], midi_f(n), eighth * r * 0.95), t0 + p * eighth, 0.32)
        # batería
        for step, hit, vol in DRUMS[m["drums"]]:
            add(drum_hit(hit), t0 + step * eighth, vol * 0.45)
    mix = mix[:int(duration * SR)]
    fade = int(0.6 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)
    mix[:int(0.03 * SR)] *= np.linspace(0, 1, int(0.03 * SR))
    # normaliza por sonoridad (RMS ~ -16 dBFS) para que todos los estilos suenen parejo
    rms = np.sqrt(np.mean(mix ** 2)) or 1
    mix = np.tanh(mix * (10 ** (-16 / 20) / rms) * 1.2) / 1.2
    return mix


# --------------------------------------------------------------------------- mezcla

def write_wav(path, x):
    x = np.clip(x, -1, 1)
    st = np.stack([x, x], axis=1)  # estéreo
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


def mix(cues, spec, out):
    dur = spec.get("duration", 12)
    n = int(dur * SR)
    track = np.zeros(n)
    music = spec.get("music", {"mood": "happy"})
    if music:
        if music.get("file"):
            p = music["file"]
            if not os.path.isabs(p):
                cand = [os.path.join(ASSETS, "..", p), os.path.join(ASSETS, p), p]
                p = next((c for c in cand if os.path.exists(c)), p)
            mu = load_audio_file(p)[int(music.get("start", 0) * SR):]
            if len(mu) < n:
                mu = np.tile(mu, n // max(len(mu), 1) + 1)
            mu = norm(mu[:n], 0.9)
            fade = int(0.8 * SR)
            mu[-fade:] *= np.linspace(1, 0, fade)
        else:
            mu = make_music(music.get("mood", "happy"), dur, spec.get("seed", 1), music.get("bpm"))
        mvol = music.get("volume", 0.25)
        # ducking: baja la música cuando suena un efecto fuerte
        duck = np.ones(n)
        for c in cues:
            if c.get("vol", 0.8) >= 0.6:
                i = int(c["t"] * SR)
                w = int(0.35 * SR)
                duck[i:i + w] = np.minimum(duck[i:i + w], np.linspace(0.55, 1, len(duck[i:i + w])))
        # la música baja más mientras habla el narrador
        for vc in spec.get("_voice_clips", []):
            i, j = int(vc["t"] * SR), int((vc["t"] + vc["dur"]) * SR)
            r = int(0.15 * SR)
            lvl = music.get("duck_voice", 0.35)
            seg = np.full(max(0, min(n, j + r) - max(0, i - r)), lvl)
            if len(seg) > 2 * r:
                seg[:r] = np.linspace(1, lvl, r)
                seg[-r:] = np.linspace(lvl, 1, r)
            a0 = max(0, i - r)
            duck[a0:a0 + len(seg)] = np.minimum(duck[a0:a0 + len(seg)], seg)
        track[:len(mu)] += mu[:n] * mvol * duck[:len(mu)]
    # efectos (con un poco de dedupe: misma cue en <60 ms se ignora)
    last = {}
    for k, c in enumerate(cues):
        if c["t"] - last.get(c["name"], -1) < 0.06:
            continue
        last[c["name"]] = c["t"]
        x = get_sfx(c["name"], seed=k)
        i = int(c["t"] * SR)
        if i >= n:
            continue
        j = min(n, i + len(x))
        track[i:j] += x[:j - i] * c.get("vol", 0.8) * spec.get("sfx_volume", 0.7)
    # voces (narrador / diálogos)
    for vc in spec.get("_voice_clips", []):
        x = load_audio_file(vc["path"])
        i = int(vc["t"] * SR)
        if i >= n:
            continue
        j = min(n, i + len(x))
        track[i:j] += x[:j - i] * vc.get("vol", 1.0) * 0.9
    # limitador suave
    track = np.tanh(track * 1.1) / np.tanh(1.1)
    write_wav(out, norm(track, 0.95) if np.max(np.abs(track)) > 0.95 else track)
    return out


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("mix")
    m.add_argument("--cues", required=True)
    m.add_argument("--spec", required=True)
    m.add_argument("--out", required=True)
    d = sub.add_parser("demo")
    d.add_argument("--out", required=True)
    args = ap.parse_args()
    if args.cmd == "mix":
        with open(args.cues) as f:
            cues = json.load(f)
        with open(args.spec, encoding="utf-8") as f:
            spec = json.load(f)
        mix(cues, spec, args.out)
        print(f"[audio] {args.out}")
    else:
        os.makedirs(args.out, exist_ok=True)
        for name in sorted(SFX):
            write_wav(os.path.join(args.out, f"sfx_{name}.wav"), get_sfx(name, 1) * 0.8)
        for mood in MOODS:
            write_wav(os.path.join(args.out, f"music_{mood}.wav"), make_music(mood, 12) * 0.8)
        print(f"[audio] demo en {args.out}: efectos {sorted(SFX)} y músicas {list(MOODS)}")


if __name__ == "__main__":
    main()
