"""Render the story overlays and synthesize the story sounds.

Run with the system Python (needs numpy and Pillow), not inside UE:
    python build_story_assets.py
Writes Sources/*.png, Sources/*.wav and Sources/layout.json next to this file.
Then run import_story_assets.py inside UE to bring them into /Game/MemoryOrbs/Story.
Edit story_text.json to change subtitles or credits.
"""
import json
import math
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).parent
OUT = HERE / 'Sources'
FONT = 'C:/Windows/Fonts/msjh.ttc'
FONT_BOLD = 'C:/Windows/Fonts/msjhbd.ttc'
RATE = 44100

BOX_W, BOX_H = 1600, 260
PAD_X = 70
TEXT_SIZE = 50
MAX_TEXT_W = BOX_W - 2 * PAD_X


def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT, size)


def wrap(text, face, width):
    lines, current = [], ''
    for ch in text:
        if face.getlength(current + ch) > width and current:
            # Keep closing punctuation on the line it ends.
            if ch in '，。！？、…）」':
                current += ch
                lines.append(current)
                current = ''
                continue
            lines.append(current)
            current = ch
        else:
            current += ch
    if current:
        lines.append(current)
    return lines


def subtitle_box():
    """Shared dialog frame: dark translucent panel, soft border, readable on any scene."""
    img = Image.new('RGBA', (BOX_W, BOX_H), (0, 0, 0, 0))
    shadow = Image.new('RGBA', (BOX_W, BOX_H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((14, 18, BOX_W - 14, BOX_H - 10), 26, fill=(0, 0, 0, 120))
    img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(10)))
    panel = Image.new('RGBA', (BOX_W, BOX_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(panel)
    d.rounded_rectangle((10, 10, BOX_W - 10, BOX_H - 14), 24, fill=(10, 13, 24, 205),
                        outline=(235, 225, 200, 150), width=3)
    d.rounded_rectangle((20, 20, BOX_W - 20, BOX_H - 24), 18, outline=(235, 225, 200, 55), width=1)
    return Image.alpha_composite(img, panel)


def subtitle_text(text):
    """Centred film-style subtitle, no panel: a soft dark halo plus a thin outline
    keeps it readable on bright and dark scenes alike."""
    face = font(TEXT_SIZE)
    lines = wrap(text, face, MAX_TEXT_W)
    img = Image.new('RGBA', (BOX_W, BOX_H), (0, 0, 0, 0))
    gap = 18
    total = len(lines) * TEXT_SIZE + (len(lines) - 1) * gap
    top = (BOX_H - 4 - total) / 2
    spans, placed = [], []
    for i, line in enumerate(lines):
        y = top + i * (TEXT_SIZE + gap)
        w = face.getlength(line)
        x = (BOX_W - w) / 2
        placed.append((x, y, line))
        spans.append({'u0': (x - 6) / BOX_W, 'u1': (x + w + 6) / BOX_W,
                      'v0': (y - 8) / BOX_H, 'v1': (y + TEXT_SIZE + 10) / BOX_H, 'chars': len(line)})
    # Wide soft halo, then a tighter one, then the outlined text.
    for stroke, blur, alpha in ((10, 12, 150), (4, 3, 210)):
        halo = Image.new('RGBA', (BOX_W, BOX_H), (0, 0, 0, 0))
        hd = ImageDraw.Draw(halo)
        for x, y, line in placed:
            hd.text((x, y - 6), line, font=face, fill=(0, 0, 0, alpha), stroke_width=stroke, stroke_fill=(0, 0, 0, alpha))
        img = Image.alpha_composite(img, halo.filter(ImageFilter.GaussianBlur(blur)))
    d = ImageDraw.Draw(img)
    for x, y, line in placed:
        d.text((x, y - 6), line, font=face, fill=(252, 248, 238, 255), stroke_width=2, stroke_fill=(20, 18, 16, 235))
    return img, spans


HINT_SIZE = 34


def hint_text(text):
    """Quiet control hint: smaller, greyer and with a thin halo, so it reads as a note, not a line."""
    face = font(HINT_SIZE)
    img = Image.new('RGBA', (BOX_W, BOX_H), (0, 0, 0, 0))
    w = face.getlength(text)
    x, y = (BOX_W - w) / 2, (BOX_H - HINT_SIZE) / 2 - 6
    halo = Image.new('RGBA', (BOX_W, BOX_H), (0, 0, 0, 0))
    ImageDraw.Draw(halo).text((x, y), text, font=face, fill=(0, 0, 0, 120), stroke_width=6, stroke_fill=(0, 0, 0, 120))
    img = Image.alpha_composite(img, halo.filter(ImageFilter.GaussianBlur(7)))
    ImageDraw.Draw(img).text((x, y), text, font=face, fill=(205, 200, 188, 215), stroke_width=1, stroke_fill=(20, 18, 16, 160))
    return img


def credits(entries):
    w, h = 1600, 2000
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    styles = {'title': (font(96, True), (250, 244, 230, 255), 150),
              'role': (font(44), (200, 190, 165, 255), 80),
              'name': (font(66, True), (250, 244, 230, 255), 110),
              'small': (font(36), (170, 165, 155, 255), 70),
              'gap': (None, None, 70)}
    y = 120
    for kind, text in entries:
        face, color, step = styles[kind]
        if face:
            tw = face.getlength(text)
            d.text(((w - tw) / 2, y), text, font=face, fill=color)
        y += step
    return img.crop((0, 0, w, min(h, y + 120)))


def write_wav(path, samples):
    samples = np.clip(samples, -1., 1.)
    data = (samples * 32767).astype('<i2').tobytes()
    with wave.open(str(path), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(data)


def one_pole(x, cutoff):
    a = math.exp(-2 * math.pi * cutoff / RATE)
    y = np.empty_like(x)
    acc = 0.
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def bandpass(x, freqs, q):
    """Resonant band-pass whose centre follows freqs (one value per sample)."""
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.
    for i, v in enumerate(x):
        w0 = 2 * math.pi * freqs[i] / RATE
        alpha = math.sin(w0) / (2 * q)
        b0, a0, a1, a2 = alpha, 1 + alpha, -2 * math.cos(w0), 1 - alpha
        out = (b0 * v - b0 * x2 - a1 * y1 - a2 * y2) / a0
        x2, x1, y2, y1 = x1, v, y1, out
        y[i] = out
    return y


def highpass(x, cutoff):
    return x - one_pole(x, cutoff)


def hit(n, t, rng, seed, strength):
    """One contact of a rubber-soled shoe on brick: a muffled low thud plus a short, dull
    scrape of contact noise. No tonal ringing (that made it sound like tapping a can), and
    the noise is short and low-passed (long bright noise is what made it sound like sand)."""
    pitch = (95 + 7 * seed) * (1 + .6 * np.exp(-t * 60))       # thud drops in pitch as it lands
    phase = 2 * math.pi * np.cumsum(pitch) / RATE
    thud = np.sin(phase) * np.exp(-t * 38)
    contact = one_pole(one_pole(rng.normal(0, 1, n), 900), 1300) * np.exp(-t * 75) * 3.2
    grit = highpass(rng.normal(0, 1, n), 1500) * np.exp(-t * 160) * .06
    return strength * (thud * .4 + contact + grit)


def footstep(seed):
    """A step on the courtyard's brick paving: heel, then a softer toe, a faint scuff and a
    few early reflections off the surrounding walls."""
    rng = np.random.default_rng(seed)
    n = int(.32 * RATE)
    t = np.arange(n) / RATE
    s = hit(n, t, rng, seed, 1.)
    toe_at = int((.07 + .012 * seed) * RATE)
    s[toe_at:] += hit(n - toe_at, t[:n - toe_at], rng, seed + 4, .5)
    scuff = bandpass(rng.normal(0, 1, n), np.full(n, 3200.), 1.4)
    s += scuff * np.exp(-((t - .03) ** 2) / .0002) * .02
    out = s.copy()
    for delay, gain in ((.013, .14), (.027, .09), (.046, .05), (.071, .03)):
        k = int(delay * RATE)
        out[k:] += s[:n - k] * gain
    return out / np.abs(out).max() * .7


def sparkle():
    rng = np.random.default_rng(7)
    n = int(2.4 * RATE)
    t = np.arange(n) / RATE
    s = np.zeros(n)
    notes = [1046.5, 1174.7, 1318.5, 1568., 1760., 2093., 2349.3, 2637., 3136.]
    for k in range(14):
        start = int((.04 + k * .075 + rng.uniform(0, .03)) * RATE)
        f = notes[rng.integers(len(notes))]
        tt = t[:n - start]
        tone = (np.sin(2 * math.pi * f * tt) + .35 * np.sin(2 * math.pi * f * 2.76 * tt)
                + .12 * np.sin(2 * math.pi * f * 5.4 * tt)) * np.exp(-tt * (3.2 + k * .15))
        s[start:] += tone * (1. - k / 20.)
    air = rng.normal(0, 1, n)
    air = air - one_pole(air, 5000)
    s += air * np.exp(-((t - .5) ** 2) / .12) * .08
    return s / np.abs(s).max() * .55


def whoosh():
    rng = np.random.default_rng(3)
    n = int(2.6 * RATE)
    t = np.arange(n) / RATE
    sweep = 250 + 2600 * np.sin(np.pi * np.clip(t / 1.9, 0, 1)) ** 2
    body = bandpass(rng.normal(0, 1, n), sweep, 2.2)
    swell = np.sin(np.pi * np.clip(t / 2.3, 0, 1)) ** 1.6
    low = np.sin(2 * math.pi * 55 * t + 6 * np.sin(2 * math.pi * .7 * t)) * swell * .35
    shimmer = sum(np.sin(2 * math.pi * f * t) for f in (1568., 2093., 2637., 3136.)) / 4
    shimmer *= np.clip((t - .9) / .6, 0, 1) * np.exp(-np.clip(t - 1.5, 0, None) * 2.5) * .18
    s = body * swell * 1.4 + low + shimmer
    return s / np.abs(s).max() * .6


def main():
    OUT.mkdir(exist_ok=True)
    text = json.loads((HERE / 'story_text.json').read_text(encoding='utf-8'))
    layout = {'box': [BOX_W, BOX_H], 'lines': {}}
    subtitle_box().save(OUT / 'T_SubBox.png')
    for key, line in text['lines'].items():
        img, spans = subtitle_text(line)
        img.save(OUT / f'T_Sub_{key}.png')
        layout['lines'][key] = {'text': line, 'spans': spans}
    for key, line in text.get('hints', {}).items():
        hint_text(line).save(OUT / f'T_Hint_{key}.png')
    img = credits(text['credits'])
    img.save(OUT / 'T_Credits.png')
    layout['credits'] = list(img.size)
    Image.new('RGBA', (4, 4), (0, 0, 0, 0)).save(OUT / 'T_Clear.png')
    # The E prompt keeps orb_study's key art, drawn on the camera by story_extras.
    Image.open(HERE.parent / 'haohao' / 'Sources' / 'Diary' / 'Key_E.png').convert('RGBA').save(OUT / 'T_Key_E.png')
    Image.new('RGBA', (4, 4), (0, 0, 0, 255)).save(OUT / 'T_Black.png')
    (OUT / 'layout.json').write_text(json.dumps(layout, ensure_ascii=False, indent=1), encoding='utf-8')
    for i in range(4):
        write_wav(OUT / f'S_Step_{i + 1}.wav', footstep(i + 1))
    write_wav(OUT / 'S_Sparkle.wav', sparkle())
    write_wav(OUT / 'S_Whoosh.wav', whoosh())
    print('done', sorted(p.name for p in OUT.iterdir()))


if __name__ == '__main__':
    main()
