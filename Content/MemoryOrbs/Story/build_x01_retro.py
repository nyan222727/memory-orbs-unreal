"""Old-system versions of haohao's X01 reboot screens (boot log and Ly login): the same text at
the same places as haohao/Scripts/render_x01_reboot.ps1, in the DOS "Terminal" raster font
(Windows vgaoem.fon, 8 x 12 pixels per character).

Every font pixel is one cell of a 640 x 360 grid (3 x 3 screen pixels at 1080p); the image is
drawn on that grid and enlarged with hard edges. M_StoryScreen then shows each lit cell as a
red | green | blue sub-pixel triple (M_StoryScreen), so the letters are made of RGB dots.

Ly's top bar is shortened to the first three keys: the full line does not fit at this size.
The password asterisks keep haohao's positions (x = 850 + 22 k): M_X01_After reveals them there.

Run with the system Python (Pillow):  python build_x01_retro.py
Then in UE:  runpy.run_path(.../build_x01_retro.py, run_name='ue')['import_retro']()
"""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / 'Sources'
PUBLIC = Path('C:/Users/Public/MemoryOrbsSrc/Story')
FONT = 'C:/Windows/Fonts/vgaoem.fon'
CELL = 3  # screen pixels per font pixel (at 1920 x 1080)

BOOT = [
    ('OK', 'Started Hostname Service.'),
    ('OK', 'Finished User Runtime Directory /run/user/1000.'),
    ('INFO', 'Starting Local File Systems...'),
    ('OK', 'Mounted /dev/campus0 on /campus.'),
    ('INFO', 'Starting 3DGS Point Cloud Loader...'),
    ('OK', 'Mounted /campus/chuming-hall (3DGS).'),
    ('OK', 'Reached target Local File Systems.'),
    ('INFO', 'Starting Sky & Weather Daemon...'),
    ('OK', 'Started Ultra Dynamic Sky Service.'),
    ('OK', 'Started Weather Atmosphere Controller.'),
    ('INFO', 'Starting Ambient Audio Mixer...'),
    ('OK', 'Started Audio Device Pipeline.'),
    ('INFO', 'Starting Network Manager Script Dispatcher Service...'),
    ('OK', 'Started Network Manager Script Dispatcher Service.'),
    ('OK', 'Started Network Manager.'),
    ('OK', 'Reached target Network.'),
    ('INFO', 'Starting Memory Index Recovery...'),
    ('INFO', 'Scanning /var/lib/memory-orbs/index.json...'),
    ('OK', 'Verified 20 Memory Orb Descriptors.'),
    ('INFO', 'Starting Memory Receiver Daemon...'),
    ('OK', 'Started Memory Receiver Daemon.'),
    ('OK', 'Restored /campus/orbs/B08 (plane).'),
    ('OK', 'Restored /campus/orbs/Y16 (train).'),
    ('OK', 'Restored 20 Memory Orbs.'),
    ('INFO', 'Starting Permit User Sessions...'),
    ('OK', 'Finished Permit User Sessions.'),
    ('OK', 'Started Getty on tty1.'),
    ('OK', 'Reached target Login Prompts.'),
    ('OK', 'Started User Manager for UID 1000.'),
    ('OK', 'Reached target Graphical Interface.'),
    ('OK', 'Started TUI display manager.'),
    ('OK', 'Started Ly Display Manager (i3).'),
]
WHITE, DIM, GREEN = (236, 236, 236), (198, 198, 198), (42, 226, 86)


class Canvas:
    """Positions in screen pixels (haohao's layout); drawing on the coarse font grid."""
    def __init__(self, w, h):
        from PIL import Image
        if str(HERE) not in sys.path:
            sys.path.insert(0, str(HERE))
        from fon_font import read_fon
        self.Image = Image
        self.w, self.h = w, h
        self.img = Image.new('RGB', (w // CELL, h // CELL), (0, 0, 0))
        self.px = self.img.load()
        self.font = read_fon(FONT)[0]

    def text(self, x, y, s, fill):
        gx, gy = round(x / CELL), round(y / CELL)
        for ch in s:
            rows = self.font['glyphs'].get(ch) or self.font['glyphs']['?']
            for j, row in enumerate(rows):
                for i, bit in enumerate(row):
                    if bit and 0 <= gx + i < self.img.width and 0 <= gy + j < self.img.height:
                        self.px[gx + i, gy + j] = fill
            gx += len(rows[0])

    def star(self, cx, cy, fill):
        """The font's '*' is wider than haohao's 22 px asterisk pitch; a compact one fits."""
        rows = ['..#..', '#.#.#', '.###.', '#.#.#', '..#..']
        gx, gy = round(cx / CELL) - 2, round(cy / CELL) - 2
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch == '#':
                    self.px[gx + i, gy + j] = fill

    def width(self, s):
        return len(s) * self.font['width'] * CELL

    def rect(self, x, y, w, h, fill):
        from PIL import ImageDraw
        g = CELL
        ImageDraw.Draw(self.img).rectangle(
            (round(x / g), round(y / g), round((x + w) / g), round((y + h) / g)), outline=fill, width=1)

    def save(self, path):
        self.img.resize((self.w, self.h), self.Image.NEAREST).save(path)


def boot_log():
    c = Canvas(1920, 45 * 48)
    for i, (kind, msg) in enumerate(BOOT):
        y = 15 + i * 45
        if kind == 'OK':
            c.text(48, y, '[', WHITE)
            c.text(84, y, 'OK', GREEN)
            c.text(144, y, ']', WHITE)
            c.text(186, y, msg, WHITE)
        else:
            c.text(186, y, msg, DIM)
    c.save(OUT / 'T_X01_BootLog_Retro.png')


def ly_login():
    c = Canvas(1920, 1080)
    c.text(18, 12, 'F1 shutdown  F2 reboot  F7 toggle password', WHITE)
    c.text(18, 1035, 'Ly version 1.4.1', WHITE)
    c.text(1890 - c.width('Press Enter to login'), 1035, 'Press Enter to login', WHITE)
    bx, by, bw, bh = 590, 290, 740, 470
    c.rect(bx, by, bw, bh, (232, 232, 232))
    c.text(bx + (bw - c.width('campus')) / 2, by + 60, 'campus', WHITE)
    left, arr_l, val, arr_r = bx + 44, bx + 220, bx + 260, bx + bw - 64
    for dy, label, value in [(165, '', ''), (235, 'x11', 'i3'), (305, 'login', 'memory')]:
        y = by + dy + 4
        if label:
            c.text(left, y, label, WHITE)
            c.text(arr_l, y, '<', WHITE)
            c.text(val, y, value, WHITE)
        else:
            c.text(left, y, '<', WHITE)
        c.text(arr_r, y, '>', WHITE)
    c.text(left, by + 379, 'password', WHITE)
    for k in range(8):
        c.star(850 + k * 22 + 11, by + 393, WHITE)
    c.save(OUT / 'T_X01_LyLogin_Retro.png')


NAMES = ['T_X01_BootLog_Retro.png', 'T_X01_LyLogin_Retro.png']


def main():
    boot_log()
    ly_login()
    PUBLIC.mkdir(parents=True, exist_ok=True)
    for n in NAMES:
        shutil.copy2(OUT / n, PUBLIC / n)
    print('ok', NAMES)


def import_retro():
    """Run inside UE: import from the neutral folder, sharp (nearest) and without mips."""
    import unreal as ue
    tasks = []
    for n in NAMES:
        t = ue.AssetImportTask()
        t.set_editor_property('filename', str(PUBLIC / n))
        t.set_editor_property('destination_path', '/Game/MemoryOrbs/Story/Textures')
        t.set_editor_property('replace_existing', True)
        t.set_editor_property('automated', True)
        t.set_editor_property('save', True)
        tasks.append(t)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    names = []
    for t in tasks:
        for p in t.get_editor_property('imported_object_paths'):
            tex = ue.load_asset(p)
            tex.set_editor_property('compression_settings', ue.TextureCompressionSettings.TC_EDITOR_ICON)
            tex.set_editor_property('mip_gen_settings', ue.TextureMipGenSettings.TMGS_NO_MIPMAPS)
            tex.set_editor_property('lod_group', ue.TextureGroup.TEXTUREGROUP_UI)
            tex.set_editor_property('filter', ue.TextureFilter.TF_NEAREST)
            tex.set_editor_property('srgb', True)
            ue.EditorAssetLibrary.save_loaded_asset(tex)
            names.append(tex.get_name())
    return names


if __name__ == '__main__':
    main()
