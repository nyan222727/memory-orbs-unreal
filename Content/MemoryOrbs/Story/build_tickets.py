"""Render the two ending tickets after real ones, at their real proportions.

Run with the system Python (needs Pillow), not inside UE:
    python build_tickets.py
Writes C:/Users/Public/MemoryOrbsSrc/T_Ticket_Train.png and T_Ticket_Plane.png
(a neutral folder, so no personal path ends up in the .uasset import data).
Then reimport them in UE (import_story_assets.import_tickets).

Train: a Taiwan Railway 4th-generation (2019-) ticket, 54 x 85 mm, portrait, white card with a
pale orange repeating roundel, black thermal print, fields as on the real ticket.
Plane: an IATA ATB boarding pass, 203 x 82.5 mm, white thermal card, coloured band at the top,
perforated passenger stub on the right, PDF417-style 2D barcode.
Both textures are 2048 x 1024; the meshes are scaled to the real sizes (story_hand.TICKET_SIZE),
so the stretch cancels out.
The story bits stay: Taipei to 多良, sea side, no fixed date; Taiwan to Japan, one way,
window seat, open date, passenger name left blank (the player has forgotten it).
"""
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path('C:/Users/Public/MemoryOrbsSrc')
CJK = 'C:/Windows/Fonts/msjh.ttc'
CJK_BOLD = 'C:/Windows/Fonts/msjhbd.ttc'
LATIN = 'C:/Windows/Fonts/arial.ttf'
LATIN_BOLD = 'C:/Windows/Fonts/arialbd.ttf'
MONO = 'C:/Windows/Fonts/consola.ttf'
PX = 24  # pixels per millimetre while drawing
TEX = (2048, 1024)

INK = (28, 26, 26)


def face(path, mm):
    return ImageFont.truetype(path, round(mm * PX))


def mm(v):
    return round(v * PX)


def text(d, xy, s, path, size, fill=INK, anchor='la'):
    d.text((mm(xy[0]), mm(xy[1])), s, font=face(path, size), fill=fill, anchor=anchor)


# --------------------------------------------------------------------------- train ticket
def roundel(d, cx, cy, r, color):
    """A generic railway roundel for the background pattern (not the operator's mark)."""
    w = max(2, round(r * .09))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=w)
    r2 = r * .62
    d.ellipse((cx - r2, cy - r2, cx + r2, cy + r2), outline=color, width=w)
    for i in range(8):
        import math
        a = i * math.pi / 4
        d.line((cx + math.cos(a) * r2, cy + math.sin(a) * r2,
                cx + math.cos(a) * r * .92, cy + math.sin(a) * r * .92), fill=color, width=w)
    d.ellipse((cx - r * .18, cy - r * .18, cx + r * .18, cy + r * .18), fill=color)


def train():
    W, H = 54., 85.
    img = Image.new('RGB', (mm(W), mm(H)), (250, 248, 243))
    d = ImageDraw.Draw(img)
    pattern = (250, 226, 196)
    step = 9.
    for row in range(-1, int(H / step) + 2):
        for col in range(-1, int(W / step) + 2):
            x = col * step + (step / 2 if row % 2 else 0) + 2
            y = row * step + 3
            roundel(d, mm(x), mm(y), mm(3.1), pattern)

    left, right = 4.5, W - 4.5
    text(d, (W / 2, 3.2), '臺灣鐵路', CJK_BOLD, 4.1, anchor='ma')
    text(d, (left, 8.6), '不限日期', CJK, 4.2)
    text(d, (right, 8.6), '1次', CJK, 4.2, anchor='ra')
    text(d, (left, 14.2), '全票', CJK, 3.6)
    text(d, (right, 14.0), '莒光', CJK, 3.6, anchor='ra')
    text(d, (right, 18.6), 'CHU-KUANG EXP', LATIN, 2.0, anchor='ra')

    cx = 17.
    text(d, (cx, 21.5), '台北', CJK_BOLD, 8.6, anchor='ma')
    text(d, (cx, 32.0), 'TAIPEI', LATIN, 2.6, anchor='ma')
    d.polygon([(mm(cx - 2.2), mm(36.2)), (mm(cx + 2.2), mm(36.2)), (mm(cx), mm(39.6))], fill=INK)
    text(d, (cx + 3.4, 36.0), '順行', CJK, 2.8)
    text(d, (cx, 41.5), '多良', CJK_BOLD, 8.6, anchor='ma')
    text(d, (cx, 52.0), 'DUOLIANG', LATIN, 2.6, anchor='ma')
    text(d, (left, 56.0), '經 花蓮 台東  靠海側', CJK, 2.9)

    text(d, (right, 23.0), '--:--開', CJK, 3.4, anchor='ra')
    text(d, (right, 27.4), 'DEPARTURE', LATIN, 1.9, anchor='ra')
    text(d, (right, 32.0), '4車23號', CJK, 3.4, anchor='ra')
    text(d, (right, 36.4), 'CAR.4 SEAT.23', LATIN, 1.9, anchor='ra')
    text(d, (right, 41.0), '--:--到', CJK, 3.4, anchor='ra')
    text(d, (right, 45.4), 'ARRIVAL', LATIN, 1.9, anchor='ra')

    text(d, (right, 61.0), 'NT$667', LATIN, 3.8, anchor='ra')
    text(d, (right, 66.4), '不限日期 不限車次', CJK, 2.9, anchor='ra')
    text(d, (left, 70.6), 'A0000000000-0000', MONO, 3.0)
    rng = random.Random(16)
    x = left
    while x < right - .4:
        w = rng.choice((.25, .25, .5, .75))
        d.rectangle((mm(x), mm(75.0), mm(x + w) - 1, mm(78.2)), fill=INK)
        x += w + rng.choice((.25, .5))
    text(d, (left, 79.2), '0000-0000-0000  --:--', MONO, 2.5)
    return img


# --------------------------------------------------------------------------- boarding pass
BLUE = (22, 63, 135)


def pdf417(d, x0, y0, w, h, seed):
    """A PDF417-looking block: start/stop bars and random module rows (not encoded data)."""
    rng = random.Random(seed)
    cols, rows = 68, 18
    cw, rh = w / cols, h / rows
    for r in range(rows):
        for c in range(cols):
            edge = c < 4 or c >= cols - 5
            on = (c % 2 == 0 or c == 1) if edge else rng.random() < .5
            if on:
                d.rectangle((mm(x0 + c * cw), mm(y0 + r * rh),
                             mm(x0 + (c + 1) * cw) - 1, mm(y0 + (r + 1) * rh) - 1), fill=INK)


def field(d, x, y, label, value, size=4.2, path=LATIN_BOLD, label_size=1.9):
    text(d, (x, y), label, CJK, label_size, fill=(90, 90, 96))
    text(d, (x, y + 2.6), value, path, size)


def plane():
    W, H = 203.2, 82.5
    stub = W - 56.
    img = Image.new('RGB', (mm(W), mm(H)), (252, 252, 250))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, mm(W), mm(13.)), fill=BLUE)
    text(d, (7., 3.3), '登機證', CJK_BOLD, 5.2, fill=(255, 255, 255))
    text(d, (28., 4.2), 'BOARDING PASS', LATIN_BOLD, 4.4, fill=(255, 255, 255))
    text(d, (stub - 6., 4.6), 'ECONOMY CLASS  經濟艙', CJK, 3.2, fill=(255, 255, 255), anchor='ra')
    text(d, (stub + 5., 4.2), 'BOARDING PASS', LATIN_BOLD, 3.4, fill=(255, 255, 255))
    # perforation between the pass and the stub
    for y in range(0, int(H) + 1, 2):
        d.ellipse((mm(stub) - 5, mm(y + .5) - 5, mm(stub) + 5, mm(y + .5) + 5), fill=(205, 205, 205))

    x1, x2, x3, x4 = 7., 47., 82., 112.
    field(d, x1, 17., 'NAME OF PASSENGER  旅客姓名', '______ / ______', 4.4)
    field(d, x1, 30., 'FROM  出發', 'TAIPEI  TPE', 4.8)
    text(d, (x1, 38.8), '台灣 台北', CJK, 3.4)
    text(d, (x2 - 4., 33.), '→', LATIN_BOLD, 6.)
    field(d, x2 + 4., 30., 'TO  目的地', 'TOKYO  NRT', 4.8)
    text(d, (x2 + 4., 38.8), '日本 東京', CJK, 3.4)
    field(d, x3 + 14., 17., 'FLIGHT  班機', 'MO 0016')
    field(d, x3 + 14., 30., 'DATE  日期', 'OPEN')
    field(d, x1, 46., 'BOARDING TIME  登機時間', '--:--')
    field(d, x2 + 4., 46., 'GATE  登機門', '--')
    field(d, x3 + 14., 46., 'SEAT  座位', '34A')
    text(d, (x3 + 14., 55.6), '靠窗 WINDOW', CJK, 2.8)
    field(d, x1, 60., 'TICKET  機票', 'ONE WAY  單程', 3.6, CJK)
    field(d, x2 + 4., 60., 'SEQ', '016', 3.6)
    pdf417(d, x1, 70., 76., 9., 8)
    text(d, (stub - 6., 73.), 'GATE CLOSES 20 MIN BEFORE DEPARTURE', LATIN, 1.9,
         fill=(90, 90, 96), anchor='ra')
    text(d, (stub - 6., 76.4), '登機門於起飛前20分鐘關閉', CJK, 2.2, fill=(90, 90, 96), anchor='ra')

    s = stub + 5.
    field(d, s, 17., 'NAME  姓名', '______ / ______', 3.4)
    field(d, s, 28., 'FROM', 'TPE', 4.4)
    field(d, s + 22., 28., 'TO', 'NRT', 4.4)
    field(d, s, 39., 'FLIGHT', 'MO 0016', 3.4)
    field(d, s + 22., 39., 'DATE', 'OPEN', 3.4)
    field(d, s, 50., 'SEAT', '34A', 3.6)
    field(d, s + 22., 50., 'SEQ', '016', 3.6)
    pdf417(d, s, 66., 44., 10., 9)
    return img


def save(img, name, rotate=False):
    if rotate:
        # Portrait ticket on a landscape mesh: its top goes to u = 0, the mesh's free +X end
        # (the hand pinches the -X end, where the old ticket's barcode was).
        img = img.transpose(Image.Transpose.ROTATE_90)
    img.resize(TEX, Image.Resampling.LANCZOS).save(OUT / name)
    print('wrote', OUT / name)


if __name__ == '__main__':
    save(train(), 'T_Ticket_Train.png', rotate=True)
    save(plane(), 'T_Ticket_Plane.png')
    # Upright previews to check the layout by eye.
    train().resize((540, 850)).save(Path(__file__).parent / 'Sources' / 'preview_ticket_train.png')
    plane().resize((1016, 412)).save(Path(__file__).parent / 'Sources' / 'preview_ticket_plane.png')
