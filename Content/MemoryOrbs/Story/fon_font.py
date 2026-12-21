"""Read Windows raster fonts (.fon: an NE executable holding FNT bitmap fonts), such as the
Terminal / DOS fonts. Pillow cannot load them; this returns each glyph as rows of 0/1."""
import struct


def read_fon(path):
    data = open(path, 'rb').read()
    ne = struct.unpack_from('<I', data, 0x3c)[0]
    if data[ne:ne + 2] != b'NE':
        raise ValueError('not an NE font file')
    rtab = ne + struct.unpack_from('<H', data, ne + 0x24)[0]
    shift = struct.unpack_from('<H', data, rtab)[0]
    pos = rtab + 2
    fonts = []
    while True:
        rtype, count = struct.unpack_from('<HH', data, pos)
        if rtype == 0:
            break
        pos += 8
        for _ in range(count):
            offset, length = struct.unpack_from('<HH', data, pos)
            pos += 12
            if rtype == 0x8008:  # RT_FONT
                fonts.append(parse_fnt(data[offset << shift:(offset << shift) + (length << shift)]))
    return fonts


def parse_fnt(f):
    version = struct.unpack_from('<H', f, 0)[0]
    height = struct.unpack_from('<H', f, 0x58)[0]
    first, last = f[0x5f], f[0x60]
    ascent = struct.unpack_from('<H', f, 0x4a)[0]
    table = 0x76 if version == 0x200 else 0x94
    entry = 4 if version == 0x200 else 6
    glyphs = {}
    for i in range(last - first + 2):
        if version == 0x200:
            width, off = struct.unpack_from('<HH', f, table + i * entry)
        else:
            width, off = struct.unpack_from('<HI', f, table + i * entry)
        cols = (width + 7) // 8
        rows = []
        for y in range(height):
            bits = 0
            for c in range(cols):
                bits = (bits << 8) | f[off + c * height + y]
            rows.append([(bits >> (cols * 8 - 1 - x)) & 1 for x in range(width)])
        code = first + i
        if code <= 255:
            glyphs[chr(code)] = rows
    return {'height': height, 'ascent': ascent, 'width': len(glyphs.get('A', [[0] * 8])[0]),
            'glyphs': glyphs, 'name': f[f.find(b'\0', 0x71):].split(b'\0')[0] if False else ''}
