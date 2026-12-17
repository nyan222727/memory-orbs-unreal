"""Bake local NanoGS landing positions from the 竹銘館後 PLY, not its 8.8M points per play."""
import json
import math
import mmap
from pathlib import Path
import struct
import sys


def sample(source):
    cells = {}
    with source.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        start = data[:1024].index(b'end_header\n') + len(b'end_header\n')
        header = data[:start].decode('ascii').splitlines()
        fields = [line.split()[-1] for line in header if line.startswith('property float ')]
        assert fields[:3] == ['x', 'y', 'z'] and fields[10] == 'opacity' and len(fields) == 14
        # The study orbs are 375 cm above the scan origin. Keep nearby opaque
        # surfaces, spaced by angle so dense pavement doesn't crowd out the trees.
        for i in range(start, len(data), 113 * 56):
            y, nz, x, opacity = struct.unpack_from('<3f28xf', data, i)
            if opacity < 0:
                continue
            radius = math.hypot(x, y)
            height = -nz - 3.75
            if not 5 < radius < 17 or not -2.6 < height < 7:
                continue
            cell = (round(math.atan2(y, x) * 24), round(height / radius * 12))
            cells.setdefault(cell, (round(x * 100), round(y * 100), round(-nz * 100)))
    return list(cells.values())


if __name__ == '__main__':
    points = sample(Path(sys.argv[1]))
    out = Path(__file__).resolve().parents[1] / 'Sources' / 'CampusTargets.json'
    out.write_text(json.dumps(points, separators=(',', ':')), encoding='ascii')
    print(out.name, len(points))
