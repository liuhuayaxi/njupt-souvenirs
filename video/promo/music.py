"""the sound track: python music.py OUT.wav [--parts DIR]

The music is in score.py, played by recorded instruments. Here are the sounds that belong to the pictures, and the mix. What can be a recording is one
(tape, paper: sounds.py); the rest is quiet and short: air when the camera covers ground, small knocks when something is set down. Nothing beeps.
"""

import sys, os, numpy as np
from scipy.signal import butter, sosfilt
from scipy.io import wavfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plan import *
import sounds, score

E0, G0, L0, P0, S0, K0, J0 = (AT[q] for q in "EGLPSKJ")
from scipy.ndimage import minimum_filter1d, uniform_filter1d

SR = 48000
N = TOTAL * SR // 30
rng = np.random.default_rng(7)
assert score.BARS * score.BAR * SR >= N
fx = np.zeros((N + SR * 4, 2))
fr = lambda f: f / 30.0
bf = lambda f: B0 + f  # bf: frame of shot B -> film frame


def add(x, t, g=1.0, pan=0.0):
    i = int(round(t * SR))
    x = (
        x[:, None] * np.array([[np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]]) * 1.2
        if x.ndim == 1
        else x
    )
    n = min(len(x), len(fx) - i)
    if n > 0:
        fx[i : i + n] += x[:n] * g


def flt(x, kind, f, o=2):
    return sosfilt(butter(o, np.array(f) / (SR / 2), kind, output="sos"), x, axis=0)


T = lambda d: np.arange(int(d * SR)) / SR


def air(
    a, b, g, f0=220, f1=1500, pk=0.5
):  # film frames a..b: air moving past, soft and dark, with its own small gusts
    n = int(fr(b - a) * SR)
    x = rng.normal(size=(n, 2))
    out = np.zeros((n, 2))
    B = 4800
    w = np.hanning(B)
    for i in range(0, n - B, B // 2):
        f = f0 * (f1 / f0) ** (i / n)
        out[i : i + B] += flt(x[i : i + B], "band", [f * 0.55, min(f * 1.7, 16000)], 1) * w[:, None]
    u = np.linspace(0, 1, n)
    gust = np.interp(u, np.linspace(0, 1, 12), rng.uniform(0.65, 1.0, 12))
    add(out * (np.where(u < pk, (u / pk) ** 2.2, ((1 - u) / (1 - pk)) ** 1.6) * gust)[:, None], fr(a), g)


def breeze(a, b, g):
    n = int(fr(b - a) * SR)
    e = np.interp(np.arange(n), np.linspace(0, n, 9), rng.uniform(0.5, 1.0, 9))
    add(
        flt(rng.normal(size=(n, 2)), "band", [180, 1100], 1)
        * (e * np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (0.5 * SR)))[:, None],
        fr(a),
        g,
    )


def tick(t, g, f=190, pan=0.0):  # something small seats itself
    u = T(0.12)
    add(
        (
            np.sin(2 * np.pi * f * u) * np.exp(-u * 42)
            + 0.45 * flt(rng.normal(size=len(u)), "band", [1200, 4200]) * np.exp(-u * 130)
        )
        * g,
        t,
        1.0,
        pan,
    )


def knock(t, g, f, pan, dec=30.0):  # a board set down in its slot: wood, not metal
    u = T(0.45)
    add(
        (
            np.sin(2 * np.pi * f * u) * np.exp(-u * dec)
            + 0.5 * np.sin(2 * np.pi * f * 2.76 * u) * np.exp(-u * dec * 1.8)
            + 0.5 * flt(rng.normal(size=len(u)), "band", [700, 4500]) * np.exp(-u * 140)
        )
        * g,
        t,
        1.0,
        pan,
    )


# ---- outside: a breeze where the real place is on the screen
breeze(0, 200, 0.16)
air(60, 150, 0.26, 200, 1500, 0.62)
for nm, cl, b, n, _ in STOPS:
    breeze(bf(b), bf(b + n) + 8, 0.20)
    air(bf(b), bf(b + 22), 0.16, 400, 1700, 0.45)
    air(bf(b + n - BACK - 3), bf(b + n + 6), 0.16, 1500, 400, 0.45)
breeze(G0 + REAL0, G0 + REAL0 + REALN, 0.18)
air(G0 + REAL0, G0 + REAL0 + 22, 0.16, 400, 1700, 0.45)
air(G0 + REAL0 + REALN - 22, G0 + REAL0 + REALN + 6, 0.16, 1500, 400, 0.45)
# ---- the board: parts seat themselves on their pads behind the wave, and sink again at the end
s0 = 120
air(s0 + 92, s0 + 192, 0.30, 240, 2200, 0.85)
for k in range(46):
    q = k / 46
    tick(
        fr(s0 + 104) + 2.3 * q + 0.03 * rng.random(),
        0.085 * (1 - 0.5 * q),
        150 + 110 * rng.random(),
        0.8 * np.sin(k * 1.9),
    )
for a, b, g in ((276, 340, 0.20), (536, 606, 0.18), (LIFTOFF + 4, LIFTOFF + 110, 0.30)):
    air(bf(a), bf(b), g, 240, 1500)
for k in range(40):
    q = k / 40
    tick(fr(bf(LIFTOFF + 82)) + 2.0 * q, 0.045, 220 - 80 * q, 0.8 * np.sin(k * 2.3))
for i in range(4):
    air(E0 + 60 * i, E0 + 60 * i + 20, 0.26, 420, 2100, 0.5)  # the board turns over
# ---- totem and crystal
air(G0 + MOVE0, G0 + MOVE0 + 76, 0.20, 200, 1200, 0.6)
air(G0 + SWING[0] - 4, G0 + SWING[0] + 36, 0.14, 180, 800)
air(G0 + SWING[1] - 36, G0 + SWING[1] + 4, 0.14, 800, 180)
air(G0 + 174, G0 + REAL0 - 6, 0.26, 220, 1500, 0.65)
air(G0 + REAL0 + 68, G0 + GEND, 0.18, 220, 1300)
air(L0 + SPIN[0], L0 + SPIN[0] + 150, 0.13, 220, 1000)
air(L0 + WAVE[0] - 14, L0 + WAVE[1] + 12, 0.22, 400, 3200, 0.7)
# ---- the stands
for i, (a, f, pn) in enumerate(((LAND[0], 210, -0.5), (LAND[1], 300, 0.0), (LAND[2], 250, 0.5))):
    t = fr(P0 + a)
    knock(t, 0.34, f, pn)
    knock(t + 7 / 30, 0.10, f * 1.04, pn)
knock(fr(P0 + CLICK), 0.26, 430, -0.45, 42.0)
knock(fr(P0 + CLICK) + 0.045, 0.18, 660, -0.4, 60.0)
air(P0 + TURN[0], P0 + TURN[1], 0.12, 220, 900)
air(P0 + TOLIB[0], P0 + TOLIB[1] + 20, 0.22, 260, 2400, 0.78)
# ---- stickers: real tape, real paper (sounds.py). The picture follows the recording: peel.json is its loudness, integrated
rec = {k: sounds.load(k, SR) for k in ("page", "pages", "paper", "crumple")}


def slot(
    name, a, d, fi=0.004, fo=0.05, rate=1.0
):  # a slice of a recording, d seconds long, played at another speed if asked
    x = rec[name][int(a * SR) : int((a + d * rate) * SR)]
    n = int(len(x) / rate)
    g = np.arange(n) * rate
    x = np.stack([np.interp(g, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)
    e = np.minimum(1, np.minimum(np.arange(n) / (fi * SR), (n - np.arange(n)) / (fo * SR)))
    return x * e[:, None] / (np.abs(x).max() + 1e-9)


air(S0, S0 + 66, 0.18, 1600, 320, 0.3)
air(S0 + 82, S0 + 148, 0.20, 240, 1500, 0.55)
x = sounds.peel_take(SR)
g = np.linspace(0, len(x) - 1, int(fr(PEEL1 - PEEL0) * SR))
x = np.stack([np.interp(g, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)
x = flt(x, "high", 170, 1)
x = x - 0.45 * flt(x, "high", 7500, 1)
x /= np.percentile(np.abs(x), 99.8)
u = np.linspace(0, 1, len(x))[:, None]
add(np.clip(x, -1.15, 1.15) * (0.62 + 0.38 * u), fr(S0 + PEEL0), 0.42)
add(
    flt(slot("page", 0.35, 1.15, 0.02, 0.5, 1.12), "low", 6500, 1), fr(S0 + PEEL1) + 0.02, 0.30
)  # it comes free and flaps as it turns over
n_ = int((BURST - SHAKE0) / 30 * SR)
t = np.arange(n_) / SR
u = t / t[-1]
grow = u**1.7
loud = np.convolve(
    np.abs(rec["paper"]).mean(1), np.ones(SR // 10) / (SR // 10), "same"
)  # the rest start to tremble: handled paper, rattled faster and louder
for k in range(7):
    y = np.zeros((n_, 2))
    at_ = 0
    while at_ < n_ - 600:
        a = int(rng.integers(0, len(loud) - SR))
        m_ = int(rng.uniform(0.09, 0.26) * SR)
        m_ = min(m_, n_ - at_)
        (loud[a + m_ // 2] > 0.012) and y.__setitem__(
            slice(at_, at_ + m_),
            rec["paper"][a : a + m_]
            / (np.abs(rec["paper"][a : a + m_]).max() + 1e-6)
            * np.sin(np.pi * np.linspace(0, 1, m_))[:, None] ** 0.5,
        )
        at_ += int(m_ * 0.8) if loud[min(a + m_ // 2, len(loud) - 1)] > 0.012 else 0
    d_ = 0.02 + 0.09 * k / 6
    ring = sum(
        a**2
        * np.where(t > (w - SHAKE0) / 30 + d_, 1, 0)
        * np.exp(-np.maximum(0, t - (w - SHAKE0) / 30 - d_) * (6.5 - 0.4 * k))
        for w, a in WAVES
    )
    hz = TREM[0] + (TREM[1] - TREM[0]) * u
    add(
        y
        * (
            ring * 0.6
            + (0.030 + 0.075 * u**1.5)
            * np.clip((t - d_) / 0.12, 0, 1)
            * (0.25 + 0.75 * np.maximum(0, np.sin(2 * np.pi * np.cumsum(hz) / SR + 0.25 * k)) ** 1.5)
        )[:, None],
        fr(S0 + SHAKE0),
        0.55,
    )
for w, a in WAVES:  # every ring: the sheet jolts, the paper cracks after it
    q = fr(S0 + w)
    u = T(0.40)
    add(np.sin(2 * np.pi * (58 * u + 2.2 * (1 - np.exp(-20 * u)))) * np.exp(-u * 11), q, 0.26 * a)
    add(slot("page", 0.42 + 0.13 * a, 0.42, 0.003, 0.22, 1.25), q, 0.24 * a)
b_ = fr(S0 + BURST)
u = T(0.5)
add(
    np.tanh(flt(rng.normal(size=(len(u), 2)), "band", [90, 1400], 1) * np.exp(-u * 14)[:, None] * 2.0),
    b_,
    0.20,
)
add(slot("crumple", 0.30, 0.55, 0.002, 0.2, 1.05), b_ - 0.01, 0.70)
add(slot("page", 0.40, 1.2, 0.004, 0.6, 1.25), b_ + 0.02, 0.62)
add(slot("page", 0.55, 1.0, 0.004, 0.6, 1.5), b_ + 0.05, 0.50)
for k in range(16):
    add(
        slot("page", rng.uniform(0.1, 1.0), rng.uniform(0.18, 0.34), 0.03, 0.14, rng.uniform(1.1, 1.9)),
        b_ + rng.uniform(0.05, 0.95) ** 1.3,
        0.18,
    )  # leaves in the air
air(S0 + RETURN - 32, S0 + RETURN + 8, 0.34, 300, 3000, 0.9)  # everything flies back
pk = np.abs(rec["pages"]).mean(1)
pk = np.convolve(pk, np.ones(480) / 480, "same")
on_ = [i / SR for i in range(SR // 2, len(pk) - SR, SR // 4) if pk[i : i + SR // 4].max() > 0.10]
for k in range(24):
    a = on_[int(rng.integers(len(on_)))]
    i = int(a * SR)
    i += int(np.argmax(pk[i : i + SR // 4]))
    add(
        slot("pages", max(0, i / SR - 0.012), 0.10, 0.002, 0.06, rng.uniform(0.95, 1.35)),
        fr(S0 + RETURN + RSTEP * k) - 0.012,
        0.26,
    )  # each one slapped back onto the paper
u = T(0.35)
add(
    np.sin(2 * np.pi * (62 * u + 2 * (1 - np.exp(-22 * u)))) * np.exp(-u * 13),
    fr(S0 + RETURN + RSTEP * 23),
    0.30,
)
air(S0 + S_LEN - 70, S0 + S_LEN + 6, 0.24, 240, 1900, 0.9)  # the last one home; and in, onto the crest
# ---- medal, family, end
air(K0 + 100, K0 + 176, 0.16, 260, 1500, 0.5)
air(J0 + 92, J0 + 176, 0.16, 240, 1300, 0.5)
for f, g, q, pn in (
    (112, 0.20, 230, 0.1),
    (116, 0.17, 250, -0.5),
    (116, 0.17, 280, 0.5),
    (122, 0.15, 265, -0.7),
    (122, 0.15, 235, 0.7),
    (134, 0.20, 150, 0.5),
    (138, 0.22, 125, 0.0),
    (142, 0.20, 140, -0.5),
):
    knock(fr(J0 + f), g, q, pn)  # each thing takes its place
air(J0 + 280, J0 + 384, 0.34, 240, 1700, 0.6)
air(TITLE - 50, TITLE + 6, 0.16, 300, 2200, 0.9)
# ---- mix: the band steps back a little while the real place is on the screen, and leaves the peel alone
d = (
    sys.argv[sys.argv.index("--parts") + 1]
    if "--parts" in sys.argv
    else os.path.join(os.environ.get("PROMO_BUILD", "."), "parts")
)
R = score.play(d)
band = sum(R.values()).astype(np.float64)
band = np.r_[band, np.zeros((max(0, len(fx) - len(band)), 2))][: len(fx)]
duck = np.ones(len(fx))


def step(a, b, g, ra=0.5, rb=0.8):
    i = [int(max(0, v) * SR) for v in (a, a + ra, b - rb, b)]
    w = np.ones(len(duck))
    w[i[0] : i[1]] = 1 + (g - 1) * np.sin(np.linspace(0, np.pi / 2, i[1] - i[0])) ** 2
    w[i[1] : i[2]] = g
    w[i[2] : i[3]] = g + (1 - g) * np.sin(np.linspace(0, np.pi / 2, i[3] - i[2])) ** 2
    duck[:] *= w


for nm, cl, b, n, _ in STOPS:
    step(fr(bf(b + sum(PACE.get(cl, (IN, HOLD))[:2]))), fr(bf(b + n)), 0.80)
step(fr(S0 + PEEL0 - 14), fr(S0 + PEEL1 + 10), 0.75)
FXG = float(os.environ.get("FXG", ".62"))
mix = band * duck[:, None] * 0.90 + fx * FXG
mix += score.hall(fx * FXG * 0.20, seed=5, rt=1.6) * 0.5
mix = mix[:N]
mix = flt(mix, "high", 28)
mix = mix + 0.42 * flt(mix, "high", 4200, 1)
fo = int(1.6 * SR)
mix[-fo:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, fo)))[:, None]


def lufs(x):  # BS.1770 K-weighting, gated
    from scipy.signal import lfilter

    a = lfilter(
        [1.53512485958697, -2.69169618940638, 1.19839281085285],
        [1, -1.69065929318241, 0.73248077421585],
        x,
        axis=0,
    )
    a = lfilter([1, -2, 1], [1, -1.99004745483398, 0.99007225036621], a, axis=0)
    w = int(0.4 * SR)
    h = w // 4
    p = np.array([(a[i : i + w] ** 2).mean(0).sum() for i in range(0, len(a) - w, h)])
    l = -0.691 + 10 * np.log10(p + 1e-12)
    g = p[l > -70]
    r = -0.691 + 10 * np.log10(g.mean()) - 10
    return -0.691 + 10 * np.log10(p[l > r].mean())


def limit(x, c=0.86):
    pk = np.abs(x).max(1)
    g = np.minimum(1, c / np.maximum(pk, 1e-9))
    w = int(0.006 * SR)
    g = uniform_filter1d(minimum_filter1d(g, 2 * w + 1), w)
    return x * g[:, None], 20 * np.log10(g.min())


for _ in range(3):
    mix, red = limit(mix * 10 ** ((-15.0 - lufs(mix)) / 20))
print(
    "LUFS %.1f  peak %.2f dBFS  strongest limiting %.1f dB"
    % (lufs(mix), 20 * np.log10(np.abs(mix).max()), red)
)
bar_samples = int(score.BAR * SR)
for name, track in (("mix", mix), ("fx", fx * FXG), ("band", band)):
    levels = []
    for start in range(0, N, bar_samples):
        bar = track[start : min(start + bar_samples, N)]
        db = 20 * np.log10(np.sqrt((bar**2).mean()) + 1e-9)
        levels.append(f"{db:.0f}")
    print(f"bar  {name:4}", " ".join(levels))
wavfile.write(
    sys.argv[1], SR, (np.clip(mix + rng.uniform(-1, 1, mix.shape) / 65536, -1, 1) * 32767).astype(np.int16)
)
