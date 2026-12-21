"""Cut the left and right footsteps from the downloaded recording.

Run with the system Python (needs numpy):
    python cut_footsteps.py Sources/Footsteps/xm3262.wav Sources
Source: Sources/Footsteps/xm3262.wav (open footstep recording found online, mono in effect,
11 steps about 0.68 s apart). Left = step at 1.80 s, right = step at 2.56 s; each cut starts
12 ms before the attack, lasts 0.36 s, with a 3 ms fade in and a 90 ms fade out.
"""
import sys, wave, numpy as np
src, out_dir = sys.argv[1], sys.argv[2]
with wave.open(src) as w:
    rate = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, 2) / 32768.
mono = x.mean(1)
def cut(t, peak_to):
    a = int((t - .08) * rate)
    seg = mono[a:a + int(.5 * rate)]
    env = np.abs(seg)
    thr = env.max() * .08
    start = max(0, int(np.argmax(env > thr)) - int(.012 * rate))   # 12 ms before the attack
    seg = seg[start:start + int(.36 * rate)].copy()
    fi, fo = int(.003 * rate), int(.09 * rate)
    seg[:fi] *= np.linspace(0, 1, fi)
    seg[-fo:] *= np.linspace(1, 0, fo) ** 2
    seg -= seg.mean()
    return seg / np.abs(seg).max() * peak_to, (a + start) / rate
def write(path, s):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((np.clip(s, -1, 1) * 32767).astype('<i2').tobytes())
for name, t, peak in (('S_Step_L', 1.80, .7), ('S_Step_R', 2.56, .6)):
    s, at = cut(t, peak)
    write(f'{out_dir}/{name}.wav', s)
    print(name, 'from %.3fs' % at, 'len %.2fs' % (len(s) / rate))
