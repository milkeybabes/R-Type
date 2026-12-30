"""Stage 1 object services shared by the live game and CPU-free tests."""

from struct import pack, pack_into, unpack_from
from . import object_pool
from .force import word, put
from .geometry import rectangle, PARKED
from .sprites import submit
from .terrain import tile_offset


class ActorMemory:
    """A view of one update. read/write operate on physical video addresses."""

    def __init__(self, program, ram, read, write, calls):
        self.program = program
        self.r = ram
        self.read = read
        self.write = write
        self.calls = calls
        self.last_sprite_y = None
        self.tick = word(ram, 0x2EB6)

    def table(self, address):
        return word(self.program, 0x10000 + address)

    def edges(self, address):
        return unpack_from("<4h", self.program, 0x10000 + address)

    def palette(self, colour):
        """$55EE. Reuse a matching bank or initialise the lowest free bank."""
        r = self.r
        free = None
        for bank in range(15, -1, -1):
            p = 0x2114 + bank * 2
            if r[p] == colour:
                break
            if r[p] == 255:
                free = bank
        else:
            if free is None:
                return 255
            bank = free
            p = 0x2114 + bank * 2
            r[p] = colour
            request = 0x2D34 + 12 * bank
            put(r, request, 0x8000 + colour)
            put(r, request + 4, 0)
        r[p + 1] = (r[p + 1] + 1) & 255
        return bank

    def release(self, bank):
        if bank == 255:
            return
        p = 0x2114 + 2 * bank
        if self.r[p + 1]:
            self.r[p + 1] -= 1
            if not self.r[p + 1]:
                self.r[p] = 255

    def sound(self, command):
        tail = word(self.r, 0x2EDE)
        end = (tail + 1) & 31
        if end != word(self.r, 0x2EDC):
            self.r[0x2020 + tail] = command
            put(self.r, 0x2EDE, end)

    def points(self, table, scratch):
        tail = word(self.r, 0x2EDA)
        end = (tail + 8) & 511
        if end != word(self.r, 0x2ED8):
            pack_into("<3H", self.r, 0x1E20 + tail, 0xE8BD, table, scratch)
            put(self.r, 0x2EDA, end)

    def remove(self, slot):
        self.release(self.r[slot + 6])
        object_pool.recycle(self.r, slot)

    def draw(self, obj, source, count=1, fixed=None, palette=None):
        start = 0x10000 + source
        cursor = word(self.r, 0x2EFC) if fixed is None else fixed
        result = submit(
            self.write_sprite,
            cursor,
            self.program[start : start + 6 * count],
            word(obj, 4),
            word(obj, 8),
            obj[6] if palette is None else palette,
            fixed=fixed is not None,
        )
        if result.complete:
            self.last_sprite_y = word(obj, 8)
        if fixed is None:
            put(self.r, 0x2EFC, result.cursor)

    def write_sprite(self, offset, data):
        self.write(0xC0000 + offset, data)

    def box(self, obj, table=None):
        box = (
            PARKED
            if table is None
            else rectangle(word(obj, 4), word(obj, 8), self.edges(table))
        )
        pack_into("<4H", obj, 24, *box)

    def offsets(self, x, y):
        a, b, v = unpack_from("<H6xH2xH", self.r, 0x2EC1)
        return tile_offset(x, y, a), tile_offset(x, y, b, v)

    def code(self, layer, offset):
        return word(self.read(0xD0000 + layer * 0x8000 + offset, 2), 0) & 4095

    def solid(self, layer, offset):
        return self.code(layer, offset) < (0xDFC, 0x7D0)[layer]

    def blocked(self, x, y):
        a, b = self.offsets(x, y)
        return self.solid(0, a) or self.solid(1, b)

    def erase(self, offset):
        if self.code(0, offset) == 0x9F6:
            self.write(0xD0000 + offset, bytes.fromhex("a0 0f 00 00"))
            self.r[0x2F30] = (self.r[0x2F30] + 1) & 255

    def square(self, x, y):
        if x >= 320:
            offset = tile_offset(x - 4, y + 4, word(self.r, 0x2EC1))
            right = (offset & 0x3F00) | ((offset + 4) & 255)
            for p in (offset, right, (right + 256) & 0x3FFF, (offset + 256) & 0x3FFF):
                self.erase(p)

    @staticmethod
    def signed(obj, offset):
        return unpack_from("<h", obj, offset)[0]
