"""M72 collision map addressing ($226C and $22B5). Read the live tile rings."""

from struct import unpack_from


class Terrain:
    limits = (0xDFC, 0x7D0)

    def __init__(self, read):
        self.planes = (read(0xD0000, 0x4000), read(0xD8000, 0x4000))
        self.fg_x, self.bg_x, self.bg_y = unpack_from("<H6xH2xH", read(0x42EC1, 14))

    def offsets(self, x, y):
        for sx, sy in ((self.fg_x, 0), (self.bg_x, self.bg_y)):
            yield tile_offset(x, y, sx, sy)

    def solid(self, layer, offset):
        code = unpack_from("<H", self.planes[layer], offset & 0x3FFF)[0]
        return (code & 4095) < self.limits[layer]

    def blocked(self, x, y):
        return any(self.solid(i, p) for i, p in enumerate(self.offsets(x, y)))


def tile_offset(x, y, sx, sy=0):
    """Byte offset in the live 64 by 64 ring. Clamp before adding coarse Y."""
    column = 0x1020 + ((sx >> 1) & 0xFC)
    column += (((x + (sx & 7) - 320) & 65535) >> 1) & 0xFFFC
    row = (sy & ~7) + (max(0, 383 + (sy & 7) - y) & ~7)
    return ((column & 0x10FF) + (row << 5)) & 0x3FFF


def probe(read, plane, x, y, sx, sy=0):
    """Return the tile number and the offset needed for later map edits."""
    offset = tile_offset(x, y, sx, sy)
    address = (0xD0000, 0xD8000)[plane] + offset
    return int.from_bytes(read(address, 2), 'little') & 4095, offset


def break_tile(write, offset, pending):
    """$53B9. The caller checks the tile ID before entering this routine."""
    write(0xD0000 + offset, b'\xa0\x0f\x00\x00')
    return (pending + 1) & 255
