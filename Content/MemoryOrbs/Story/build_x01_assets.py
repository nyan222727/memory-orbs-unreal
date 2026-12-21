"""Assets for haohao's X01 (rm -rf) in our style, and preview sounds for the memories that had none.

Run with the system Python (numpy, scipy, Pillow):  python build_x01_assets.py
Then in UE run import_x01_assets() from story_extras' folder:
    runpy.run_path('.../Story/build_x01_assets.py', run_name='ue')['import_x01_assets']()

Writes to Story/Sources:
  T_Sub_x01_1..3.png (+ layout.json entries)  X01 lines as our subtitles (texts in story_text.json)
  T_Key_Enter.png                              Enter keycap in the style of Key_E.png
  S_X01_Static.wav                             digital static that swells while files are deleted
  Memory/S_Mem_<id>.wav                        one memorable sound per letter (12 orbs had none)
and copies them to C:/Users/Public/MemoryOrbsSrc/Story (neutral import path, the repo is public).
"""
import json
import runpy
import shutil
from pathlib import Path

HERE = Path(__file__).parent
NEUTRAL = Path('C:/Users/Public/MemoryOrbsSrc/Story')
CHANGED = []
MEMORY_IDS = ('Y01', 'P02', 'Y06', 'Y07', 'Y10', 'Y12', 'Y13', 'Y14', 'Y15', 'B17', 'P19', 'B20')


# --- pictures --------------------------------------------------------------------------
def build_pictures(lib):
    from PIL import Image, ImageDraw
    out = lib['OUT']
    text = json.loads((HERE / 'story_text.json').read_text(encoding='utf-8'))
    layout_path = out / 'layout.json'
    layout = json.loads(layout_path.read_text(encoding='utf-8'))
    for key, line in text['lines'].items():
        old = layout['lines'].get(key, {}).get('text')
        if key.startswith('x01_') or old != line:  # new X01 lines, and lines whose text changed
            CHANGED.append(key)
            img, spans = lib['subtitle_text'](line)
            img.save(out / f'T_Sub_{key}.png')
            layout['lines'][key] = {'text': line, 'spans': spans}
    layout_path.write_text(json.dumps(layout, ensure_ascii=False, indent=1), encoding='utf-8')

    # Enter keycap: same navy face, cream inset border and bold cream letters as Key_E.png.
    w, h = 352, 128
    img = Image.new('RGBA', (w, h), (39, 44, 54, 255))
    d = ImageDraw.Draw(img)
    d.rectangle((5, 5, w - 6, h - 6), outline=(242, 229, 201, 255), width=3)
    face = lib['font'](60, True)
    label = 'Enter'
    tw = face.getlength(label)
    box = d.textbbox((0, 0), label, font=face)
    d.text(((w - tw) / 2, (h - (box[3] + box[1])) / 2), label, font=face, fill=(242, 229, 201, 255))
    img.save(out / 'T_Key_Enter.png')


# --- sounds ----------------------------------------------------------------------------
def build_sounds(lib):
    import numpy as np
    from scipy.signal import fftconvolve

    R = lib['RATE']
    one_pole, highpass, write_wav = lib['one_pole'], lib['highpass'], lib['write_wav']

    def T(seconds):
        return np.arange(int(seconds * R)) / R

    def place(buf, at, x, gain=1.):
        i = int(at * R)
        j = min(len(buf), i + len(x))
        if j > i:
            buf[i:j] += x[:j - i] * gain

    def env_ad(n, attack, decay):
        t = np.arange(n) / R
        return np.minimum(1., t / max(attack, 1e-4)) * np.exp(-t / decay)

    def room(x, seconds, wet, seed=1, bright=4000):
        rng = np.random.default_rng(seed)
        n = int(seconds * R)
        ir = one_pole(rng.normal(0, 1, n), bright) * np.exp(-np.arange(n) / (seconds * R / 5.))
        ir /= np.sqrt((ir ** 2).sum())
        y = fftconvolve(x, ir)[:len(x)]
        return x * (1 - wet) + y * wet

    def bandnoise(n, lo, hi, rng):
        return one_pole(highpass(rng.normal(0, 1, n), lo), hi)

    def norm(x, peak=.7, tail=1.2):
        x = x / max(1e-9, np.abs(x).max()) * peak
        f = int(.02 * R)
        x[:f] *= np.linspace(0, 1, f)
        x[-f:] *= np.linspace(1, 0, f)
        return np.concatenate([x, np.zeros(int(tail * R))])  # quiet gap before a loop repeats

    def sine(f, t, phase=0.):
        return np.sin(2 * np.pi * f * t + phase)

    def click(rng, length=.012, lo=1500, hi=9000, decay=.0025):
        n = int(length * R)
        return bandnoise(n, lo, hi, rng) * np.exp(-np.arange(n) / (decay * R))

    def pluck(f, seconds, bright=.6, decay=.6):
        t = T(seconds)
        x = sum(sine(f * k, t) * bright ** (k - 1) / k for k in range(1, 7))
        return x * env_ad(len(t), .004, decay)

    sounds = {}

    # Y01 睡著後的兩萬人: the notification pings of a live stream speeding up,
    # then a bright chime when the count reaches twenty thousand.
    rng = np.random.default_rng(1)
    buf = np.zeros(int(5.2 * R))
    at = .15
    gap = .55
    for i in range(11):
        t = T(.35)
        ping = (sine(1175, t) * .7 + sine(1760, t) * .3) * env_ad(len(t), .003, .09)
        ping2 = sine(1568, t) * env_ad(len(t), .003, .12)
        place(buf, at, ping, .55)
        place(buf, at + .07, ping2, .45)
        at += gap
        gap = max(.16, gap * .8)
    for k, f in enumerate((1047, 1319, 1568, 2093)):
        place(buf, at + .15 + k * .09, pluck(f, 1.6, .45, .55), .6)
    sounds['Y01'] = norm(room(buf, .6, .25, 1))

    # P02 還沒準備好的演出: a nervous violin tuning its A and E strings behind a murmuring hall.
    rng = np.random.default_rng(2)
    n = int(5.5 * R); t = np.arange(n) / R
    murmur = bandnoise(n, 250, 1400, rng) * (0.6 + .4 * one_pole(np.abs(rng.normal(0, 1, n)), 3)) * .25
    def bowed(f, start, length, vib=5.5):
        tt = T(length)
        ph = 2 * np.pi * f * tt + .015 * f / vib * np.sin(2 * np.pi * vib * tt) * np.minimum(1, tt / .8)
        x = sum(np.sin(k * ph) * (.85 ** k) / k for k in range(1, 12))
        bow = bandnoise(len(tt), 2000, 7000, rng) * .08
        e = np.minimum(1, tt / .18) * np.minimum(1, (length - tt) / .25) * (1 + .15 * np.sin(2 * np.pi * 1.3 * tt))
        out = np.zeros(n)
        place(out, start, (x + bow) * e)
        return out
    violin = bowed(440, .3, 1.6) + bowed(440, 2.1, 1.4) + bowed(659.3, 2.1, 1.4) * .8 + bowed(436, 3.8, 1.2) * .9
    sounds['P02'] = norm(room(violin * .8 + murmur, 1.2, .35, 2))

    # Y06 第一次成為喜歡的角色: scissors trimming a wig fringe, hair falling.
    rng = np.random.default_rng(6)
    buf = np.zeros(int(4.8 * R))
    for at in (.2, .55, .85, 1.4, 1.7, 2.3, 2.62, 3.3):
        blade = click(rng, .03, 2500, 9000, .004)
        ring = sine(3100 + rng.uniform(-200, 200), T(.06)) * env_ad(int(.06 * R), .001, .012) * .5
        place(buf, at, blade + np.pad(ring, (0, max(0, len(blade) - len(ring))))[:len(blade)], .9)
        place(buf, at + .055, click(rng, .02, 1800, 6000, .003), .6)
        place(buf, at + .08, bandnoise(int(.25 * R), 3000, 9000, rng) * env_ad(int(.25 * R), .02, .06), .12)
    sounds['Y06'] = norm(room(buf, .4, .15, 6))

    # Y07 畫不出來的那張臉: a pencil sketching strokes over paper, again and again.
    rng = np.random.default_rng(7)
    buf = np.zeros(int(5. * R))
    at = .15
    while at < 4.5:
        length = rng.uniform(.12, .45)
        n = int(length * R); tt = np.arange(n) / R
        speed = np.sin(np.pi * tt / length) ** .7
        grain = bandnoise(n, 1800, 7000, rng) * (1 + .6 * (rng.random(n) < .02))
        place(buf, at, grain * speed * rng.uniform(.5, 1.))
        at += length + rng.uniform(.03, .2)
    sounds['Y07'] = norm(room(buf, .3, .1, 7))

    # Y10 第三個留言: three comment notifications, one after another.
    rng = np.random.default_rng(10)
    buf = np.zeros(int(4.6 * R))
    for k, at in enumerate((.3, 1.6, 2.9)):
        tt = T(.25)
        f = 900 * np.exp(-tt * 6) + 520
        pop = np.sin(2 * np.pi * np.cumsum(f) / R) * env_ad(len(tt), .002, .05)
        place(buf, at, pop, .8)
        place(buf, at + .09, sine(1320 + 110 * k, T(.4)) * env_ad(int(.4 * R), .003, .1), .45)
    sounds['Y10'] = norm(room(buf, .5, .2, 10))

    # Y12 凌晨三點的教室: fluorescent tubes humming, a wall clock ticking, a keyboard now and then.
    rng = np.random.default_rng(12)
    n = int(5. * R); t = np.arange(n) / R
    hum = (sine(120, t) * .5 + sine(240, t) * .25 + sine(360, t) * .12) * (1 + .1 * np.sign(sine(120, t)))
    hum = hum * .18 + bandnoise(n, 3000, 9000, rng) * .015
    buf = hum.copy()
    for s in np.arange(.25, 5., 1.):
        place(buf, s, click(rng, .015, 1500, 7000, .002), 1.)
        place(buf, s + .5, click(rng, .012, 1000, 4000, .002), .55)
    for at in rng.uniform(1.2, 4.5, 7):
        place(buf, at, click(rng, .02, 500, 3500, .004), .35)
    sounds['Y12'] = norm(room(buf, .9, .3, 12))

    # Y13 第一次擁有自己的房間: a quiet room, the fridge compressor clicks on and hums.
    rng = np.random.default_rng(13)
    n = int(5.5 * R); t = np.arange(n) / R
    on = np.clip((t - .6) / .8, 0, 1)
    wob = 1 + .04 * np.sin(2 * np.pi * .7 * t)
    fridge = (sine(50 * wob, t) * .5 + sine(100, t) * .35 + sine(150, t) * .15 + sine(300, t) * .05) * on
    rattle = bandnoise(n, 400, 1500, rng) * on * (.03 + .03 * (np.sin(2 * np.pi * 13 * t) > .95))
    buf = fridge * .5 + rattle + bandnoise(n, 100, 800, rng) * .01
    place(buf, .55, click(rng, .03, 200, 2500, .006), .6)
    sounds['Y13'] = norm(room(buf, .6, .2, 13), .6)

    # Y14 鏡頭另一側的人: a camera shutter, a few shots in a row.
    rng = np.random.default_rng(14)
    buf = np.zeros(int(4.2 * R))
    for at in (.3, 1.0, 1.35, 2.4, 2.7):
        place(buf, at, click(rng, .02, 800, 8000, .003), 1.)
        place(buf, at + .006, sine(180, T(.04)) * env_ad(int(.04 * R), .001, .01), .5)
        place(buf, at + .075, click(rng, .025, 600, 6000, .004), .8)
    sounds['Y14'] = norm(room(buf, .5, .2, 14))

    # Y15 那盞紙做的燈: the big light switched off, a paper lamp glowing, paper crinkling softly.
    rng = np.random.default_rng(15)
    n = int(5.5 * R); t = np.arange(n) / R
    buf = np.zeros(n)
    place(buf, .3, click(rng, .025, 600, 5000, .004), 1.)
    place(buf, .34, click(rng, .02, 400, 3000, .004), .5)
    glow = np.clip((t - 1.2) / 1.2, 0, 1)
    warm = (sine(220, t) * .4 + sine(329.6, t) * .3 + sine(440, t) * .2) * glow * .12 * (1 + .1 * np.sin(2 * np.pi * .3 * t))
    crinkle = np.zeros(n)
    for at in rng.uniform(1.4, 5., 18):
        place(crinkle, at, click(rng, .01, 2500, 8000, .002), rng.uniform(.1, .3))
    buf += warm + crinkle
    sounds['Y15'] = norm(room(buf, 1.4, .4, 15))

    # B17 幾秒鐘的差距: a few keystrokes and Enter, a moment of waiting,
    # then a finished, polished song bursts out of the speakers.
    rng = np.random.default_rng(17)
    n = int(6. * R); t = np.arange(n) / R
    buf = np.zeros(n)
    for at in (.15, .28, .37, .5, .58, .72, .8):
        place(buf, at, click(rng, .02, 800, 5000, .003), .7)
    place(buf, 1.05, click(rng, .03, 400, 4000, .005), 1.)
    start = 2.2
    chords = ((261.6, 329.6, 392.0), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (196.0, 246.9, 293.7))
    for i, chord in enumerate(chords):
        tt = T(.85)
        pad = sum(np.sin(2 * np.pi * f * tt) + .3 * np.sin(4 * np.pi * f * tt) for f in chord)
        place(buf, start + i * .8, pad * np.minimum(1, tt / .03) * np.exp(-tt / 1.2) * .25)
        place(buf, start + i * .8, sine(chord[0] / 2, tt) * np.exp(-tt / .5) * .35)
    for k in range(16):
        tt = T(.2)
        if k % 2 == 0:
            place(buf, start + k * .2, sine(60 * np.exp(-tt * 8) + 45, tt) * np.exp(-tt * 18), .7)
        place(buf, start + k * .2 + .1, bandnoise(len(tt), 6000, 12000, rng) * np.exp(-tt * 40), .18)
    sounds['B17'] = norm(room(buf, .7, .15, 17))

    # P19 兩個自己: clicking the layer's eye icon on and off, the original face, the ideal one.
    rng = np.random.default_rng(19)
    buf = np.zeros(int(4.8 * R))
    for k, at in enumerate(np.arange(.3, 4.4, .55)):
        place(buf, at, click(rng, .01, 2000, 9000, .0015), 1.)
        place(buf, at + .035, click(rng, .01, 1500, 7000, .0015), .7)
        f = 880 if k % 2 == 0 else 660
        place(buf, at + .04, sine(f, T(.12)) * env_ad(int(.12 * R), .002, .03), .25)
    sounds['P19'] = norm(room(buf, .3, .1, 19))

    # B20 未完成的資料夾: a folder opens, and an eight-bar tune starts... and just stops.
    rng = np.random.default_rng(20)
    buf = np.zeros(int(5. * R))
    place(buf, .1, bandnoise(int(.35 * R), 1500, 6000, rng) * env_ad(int(.35 * R), .05, .1), .4)
    melody = (523.3, 659.3, 784.0, 659.3, 698.5, 880.0, 784.0)
    for i, f in enumerate(melody):
        place(buf, .6 + i * .38, pluck(f, 1.2, .35, .45), .7)
    sounds['B20'] = norm(room(buf, .8, .3, 20))

    mem = lib['OUT'] / 'Memory'
    mem.mkdir(exist_ok=True)
    for key, x in sounds.items():
        write_wav(mem / f'S_Mem_{key}.wav', x)

    # X01: digital static swelling while files are deleted (looped; its volume follows the deletion).
    rng = np.random.default_rng(101)
    n = int(4. * R); t = np.arange(n) / R
    hold = np.repeat(rng.normal(0, 1, n // 8 + 1), 8)[:n]  # sample-and-hold: crushed, digital
    static = highpass(rng.normal(0, 1, n), 1200) * .5 + one_pole(hold, 6000) * .5
    buzz = np.sign(sine(50, t)) * .08 + sine(1000, t) * .02
    bursts = np.zeros(n)
    for at in rng.uniform(0, 3.8, 14):
        length = rng.uniform(.02, .12)
        m = int(length * R)
        seg = np.sign(sine(rng.uniform(300, 3000), T(length))) * .5
        place(bursts, at, seg * env_ad(m, .001, length))
    x = static * (1 + .4 * np.sin(2 * np.pi * 11 * t) ** 2) + buzz + bursts
    f = int(.25 * R)  # crossfade the ends so the loop has no seam
    x[:f] = x[:f] * np.linspace(0, 1, f) + x[-f:] * np.linspace(1, 0, f)
    x = x[:-f]
    write_wav(lib['OUT'] / 'S_X01_Static.wav', x / np.abs(x).max() * .6)


def outputs(out):
    files = [out / 'T_Key_Enter.png', out / 'S_X01_Static.wav']
    keys = json.loads((HERE / 'story_text.json').read_text(encoding='utf-8'))['lines']
    layout = json.loads((out / 'layout.json').read_text(encoding='utf-8'))['lines']
    # x01 lines, plus any line edited by hand since (their file is newer than T_Sub_start).
    files += [out / f'T_Sub_{k}.png' for k in keys if k.startswith('x01_') or k in CHANGED or k == 'first_e']
    files += [out / 'Memory' / f'S_Mem_{k}.wav' for k in MEMORY_IDS]
    return files


def main():
    lib = runpy.run_path(str(HERE / 'build_story_assets.py'), run_name='lib')
    build_pictures(lib)
    build_sounds(lib)
    NEUTRAL.mkdir(parents=True, exist_ok=True)
    for path in outputs(lib['OUT']):
        shutil.copy2(path, NEUTRAL / path.name)
    print('ok', [p.name for p in outputs(lib['OUT'])])


def import_x01_assets():
    """Run inside UE: import only these files (from the neutral folder) and set them up."""
    import unreal as ue
    out = HERE / 'Sources'
    tasks = []
    for path in outputs(out):
        task = ue.AssetImportTask()
        task.set_editor_property('filename', str(NEUTRAL / path.name))
        dest = '/Game/MemoryOrbs/Story/' + ('Textures' if path.suffix == '.png' else
                                            'Sounds/Memory' if path.parent.name == 'Memory' else 'Sounds')
        task.set_editor_property('destination_path', dest)
        task.set_editor_property('replace_existing', True)
        task.set_editor_property('automated', True)
        task.set_editor_property('save', False)
        tasks.append(task)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    names = []
    for task in tasks:
        for obj_path in task.get_editor_property('imported_object_paths'):
            asset = ue.load_asset(obj_path)
            if isinstance(asset, ue.Texture2D):
                asset.set_editor_property('compression_settings', ue.TextureCompressionSettings.TC_EDITOR_ICON)
                asset.set_editor_property('mip_gen_settings', ue.TextureMipGenSettings.TMGS_NO_MIPMAPS)
                asset.set_editor_property('lod_group', ue.TextureGroup.TEXTUREGROUP_UI)
                asset.set_editor_property('srgb', True)
            elif isinstance(asset, ue.SoundWave):
                # Memory sounds loop while their orb's preview or scene lasts, like the
                # StarterContent ambiences the other orbs use.
                asset.set_editor_property('looping', True)
            ue.EditorAssetLibrary.save_loaded_asset(asset)
            names.append(asset.get_name())
    # The deletion static must stay audible while X01's sound mix silences Master,
    # so it gets a class of its own outside the Master tree.
    path = '/Game/MemoryOrbs/Story/Sounds/SC_X01_Static'
    if not ue.EditorAssetLibrary.does_asset_exist(path):
        ue.AssetToolsHelpers.get_asset_tools().create_asset(
            'SC_X01_Static', '/Game/MemoryOrbs/Story/Sounds', ue.SoundClass, ue.SoundClassFactory())
    sc = ue.load_asset(path)
    static = ue.load_asset('/Game/MemoryOrbs/Story/Sounds/S_X01_Static')
    static.set_editor_property('sound_class_object', sc)
    ue.EditorAssetLibrary.save_loaded_asset(sc)
    ue.EditorAssetLibrary.save_loaded_asset(static)
    return names


SCREEN_CODE = r'''
// Our subtitles and key prompt, drawn after X01's post-processes (which black out the scene,
// so camera planes cannot show there), plus glitch and static for the deletion and the door.
float2 uv = GetViewportUV(Parameters);
float2 res = View.ViewSizeAndInvSize.xy;
float3 c = Scene.rgb;
// CRT (reboot screens): an old LCD seen up close. Every pixel of the bitmap font is one screen
// cell of 3 x 3 real pixels holding three vertical sub-pixels side by side: red | green | blue
// (like a phone display under a magnifier). From a distance a lit cell reads as white; up close
// it is RGB. Cells are counted in real screen pixels, so the stripes stay red-green-blue at any
// window size; the bottom row of each cell is darker (the gap between pixel rows). Each cell
// gets a slightly different brightness. Unlit cells stay black.
float crt = saturate(CRT);
if (crt > .001) {
    float2 sp = floor(uv * res);
    float2 ci = floor(sp / 3.);
    float3 v = SceneTextureLookup(ViewportUVToBufferUV((ci * 3. + 1.5) / res), 14, false).rgb;
    float2 sub = sp - ci * 3.;
    float3 mask = sub.x < .5 ? float3(1., .06, .04) : (sub.x < 1.5 ? float3(.05, 1., .06) : float3(.05, .07, 1.));
    float row = sub.y > 1.5 ? .35 : 1.;
    float rnd = frac(sin(dot(ci, float2(12.9898, 78.233))) * 43758.5453);
    float flick = frac(sin(dot(ci, float2(39.3468, 11.135)) + floor(Time * 20.)) * 24634.6345);
    float bright = .8 + .2 * rnd + .05 * (flick - .5);
    float3 dots = saturate(v * mask * row * bright * 2.2) + v * .04;
    float2 q = uv - .5;
    dots *= saturate(1. - dot(q, q) * .7);                       // darker corners of the tube
    c = lerp(c, dots, crt);
}
float g = saturate(Glitch);
if (g > .001) {
    float tq = floor(Time * 24.);
    float band = floor(uv.y * 36.);
    float h = frac(sin(band * 12.9898 + tq * 78.233) * 43758.5453);
    float shift = h > 1. - .45 * g ? (frac(h * 91.7) - .5) * .12 * g : 0.;
    float2 u = uv + float2(shift, 0.);
    float sp = .008 * g;
    c.r = SceneTextureLookup(ViewportUVToBufferUV(u + float2(sp, 0.)), 14, false).r;
    c.g = SceneTextureLookup(ViewportUVToBufferUV(u), 14, false).g;
    c.b = SceneTextureLookup(ViewportUVToBufferUV(u - float2(sp, 0.)), 14, false).b;
    float2 blk = floor(uv * float2(24., 14.));
    float hb = frac(sin(dot(blk, float2(27.1, 61.7)) + tq * 3.7) * 43758.5453);
    if (hb > 1. - .12 * g) c = frac(hb * 13.) > .5 ? float3(0., 0., 0.) : c * 1.6;
}
float amt = saturate(Static + .5 * g);
if (amt > .001) {
    float n = frac(sin(dot(floor(uv * res / 2.), float2(12.9898, 78.233)) + frac(Time * 7.13) * 61.) * 43758.5453);
    float scan = .82 + .18 * sin(uv.y * res.y * 1.4 + Time * 30.);
    c = lerp(c, float3(n, n, n), amt * .35) * lerp(1., scan, amt);
}
// Subtitle: same reveal as M_StoryOverlay. Rect: centre SR.xy, width SR.z, height SH (viewport UV).
if (SOp > .001) {
    float2 l = (uv - SR.xy) / float2(SR.z, SH) + .5;
    if (l.x > 0. && l.x < 1. && l.y > 0. && l.y < 1.) {
        float4 t = Texture2DSampleLevel(ST, STSampler, l, 0);
        float r1 = saturate(SRev / max(SF1, 1e-3));
        float r2 = saturate((SRev - SF1) / max(1. - SF1, 1e-3));
        float x1 = lerp(SL1.x, SL1.y, r1);
        float x2 = lerp(SL2.x, SL2.y, r2);
        float m = l.y < SL1.z ? 1. - smoothstep(x1 - .006, x1 + .006, l.x)
                : (SL2.y > 0. ? 1. - smoothstep(x2 - .006, x2 + .006, l.x) : 0.);
        // M_StoryOverlay is drawn before tonemapping, so its white reaches the screen as a soft
        // grey; this pass is after tonemapping, so apply a filmic curve (ACES fit) to match.
        // .27 calibrated on screen: our normal subtitle shows about (167, 169, 168).
        float3 x = max(t.rgb, 0.) * .27;
        float3 tm = saturate((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14));
        c = lerp(c, pow(tm, 1. / 2.2), saturate(t.a * m * SOp));
    }
}
if (KOp > .001) {
    float2 l = (uv - KR.xy) / float2(KR.z, KH) + .5;
    if (l.x > 0. && l.x < 1. && l.y > 0. && l.y < 1.) {
        float4 t = Texture2DSampleLevel(KT, KTSampler, l, 0);
        float3 x = max(t.rgb, 0.) * .27;
        float3 tm = saturate((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14));
        c = lerp(c, pow(tm, 1. / 2.2), saturate(t.a * KOp));
    }
}
return c;
'''


def build_screen_material():
    """Run inside UE: M_StoryScreen, an after-tonemapping post-process drawn after X01's."""
    import unreal as ue
    L = ue.MaterialEditingLibrary
    folder, name = '/Game/MemoryOrbs/Story', 'M_StoryScreen'
    path = folder + '/' + name
    if ue.EditorAssetLibrary.does_asset_exist(path):
        m = ue.load_asset(path)
        L.delete_all_material_expressions(m)
    else:
        m = ue.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, ue.Material, ue.MaterialFactoryNew())
    m.set_editor_property('material_domain', ue.MaterialDomain.MD_POST_PROCESS)
    m.set_editor_property('blendable_location', ue.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)
    m.set_editor_property('blendable_priority', 1000)  # after M_Landmine_Void / M_X01_After (100)
    clear = ue.load_asset('/Game/MemoryOrbs/Story/Textures/T_Clear')
    entries = [('Scene', 'scene'), ('ST', 'tex'), ('KT', 'tex'),
               ('SR', 'vec'), ('SL1', 'vec'), ('SL2', 'vec'), ('KR', 'vec'),
               ('SF1', 'scalar'), ('SH', 'scalar'), ('KH', 'scalar'), ('CRT', 'scalar'), ('SRev', 'scalar'), ('SOp', 'scalar'), ('KOp', 'scalar'),
               ('Glitch', 'scalar'), ('Static', 'scalar'), ('Time', 'scalar')]
    node = L.create_material_expression(m, ue.MaterialExpressionCustom, -350, 0)
    pins = []
    sources = {}
    for i, (pname, kind) in enumerate(entries):
        pin = ue.CustomInput()
        pin.set_editor_property('input_name', pname)
        pins.append(pin)
        if kind == 'scene':
            src = L.create_material_expression(m, ue.MaterialExpressionSceneTexture, -750, i * 120 - 800)
            src.set_editor_property('scene_texture_id', ue.SceneTextureId.PPI_POST_PROCESS_INPUT0)
        else:
            cls = {'tex': ue.MaterialExpressionTextureObjectParameter,
                   'vec': ue.MaterialExpressionVectorParameter,
                   'scalar': ue.MaterialExpressionScalarParameter}[kind]
            src = L.create_material_expression(m, cls, -750, i * 120 - 800)
            src.set_editor_property('parameter_name', pname)
            if kind == 'tex':
                src.set_editor_property('texture', clear)
        sources[pname] = src
    node.set_editor_property('inputs', pins)
    node.set_editor_property('output_type', ue.CustomMaterialOutputType.CMOT_FLOAT3)
    node.set_editor_property('code', SCREEN_CODE)
    for pname, src in sources.items():
        if not L.connect_material_expressions(src, '', node, pname):
            raise RuntimeError(pname)
    if not L.connect_material_property(node, '', ue.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError('emissive')
    L.recompile_material(m)
    ue.EditorAssetLibrary.save_loaded_asset(m)
    return m


if __name__ == '__main__':
    main()
