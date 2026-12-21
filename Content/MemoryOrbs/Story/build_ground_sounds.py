"""Synthesised ground sounds (placeholders until open recordings replace them).

Run with the system Python (numpy):  python build_ground_sounds.py
Writes Sources/S_Grass_1..4.wav (thick, crunchy grass steps) and Sources/S_Bush_1..3.wav
(leaves and twigs brushing past), and copies them to C:/Users/Public/MemoryOrbsSrc/Story
for importing into /Game/MemoryOrbs/Story/Sounds.
"""
import runpy
import shutil
import numpy as np

lib = runpy.run_path(str(__import__('pathlib').Path(__file__).with_name('build_story_assets.py')), run_name='lib')
RATE, OUT, write_wav, one_pole, highpass = lib['RATE'], lib['OUT'], lib['write_wav'], lib['one_pole'], lib['highpass']
NEUTRAL = 'C:/Users/Public/MemoryOrbsSrc/Story/'


def crackles(n, rng, rate_per_s, length_s, decay, cutoff):
    """Many tiny clicks: blades or leaves snapping."""
    x = np.zeros(n)
    k = rng.poisson(rate_per_s * length_s)
    for at in rng.uniform(0, length_s * .9, k):
        i = int(at * RATE); m = int(.006 * RATE)
        if i + m < n:
            x[i:i + m] += rng.normal(0, 1, m) * np.exp(-np.arange(m) / (decay * RATE)) * rng.uniform(.3, 1.)
    return highpass(x, cutoff)


def grass_step(seed):
    rng = np.random.default_rng(100 + seed)
    n = int(.42 * RATE); t = np.arange(n) / RATE
    # Body: dense, low-mid rustle that swells and dies as the foot presses down.
    env = (1 - np.exp(-t * 60)) * np.exp(-t * 9)
    body = one_pole(highpass(rng.normal(0, 1, n), 250), 2200) * env * 1.4
    crunch = crackles(n, rng, 170, .3, .0012, 1500) * np.exp(-t * 7) * .55
    thud = np.sin(2 * np.pi * 80 * t) * np.exp(-t * 30) * .35
    x = body + crunch + thud
    return x / np.abs(x).max() * .65


def bush(seed):
    rng = np.random.default_rng(200 + seed)
    n = int(1.1 * RATE); t = np.arange(n) / RATE
    # Two or three waves of leaves sweeping past the body.
    env = np.zeros(n)
    for c in sorted(rng.uniform(.12, .75, rng.integers(2, 4))):
        env += np.exp(-((t - c) / rng.uniform(.08, .16)) ** 2) * rng.uniform(.6, 1.)
    env *= np.minimum(1, t / .05) * np.minimum(1, (t[-1] - t) / .15)
    leaves = one_pole(highpass(rng.normal(0, 1, n), 700), 5000) * env
    twigs = crackles(n, rng, 60, 1., .0008, 2500) * env * .7
    x = leaves + twigs
    return x / np.abs(x).max() * .6


if __name__ == '__main__':
    for i in range(1, 5):
        p = OUT / f'S_Grass_{i}.wav'; write_wav(p, grass_step(i)); shutil.copy2(p, NEUTRAL + p.name)
    for i in range(1, 4):
        p = OUT / f'S_Bush_{i}.wav'; write_wav(p, bush(i)); shutil.copy2(p, NEUTRAL + p.name)
    print('ok')
