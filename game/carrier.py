"""POW carrier, its walking cycle and the pickup that reuses its slot."""

from . import enemies, object_pool, player
from .force import word, put
from .geometry import bounds, contact
from .damage import resolve


class Carrier:
    def spawn_carrier(self, command):
        result = object_pool.allocate(self.r, 0x8010, 0x5629)
        if not result:
            return
        obj = memoryview(self.r)[result[0] : result[0] + 64]
        start = 0x8DD0 + 4 * (command & 15)
        x = self.table(start)
        put(obj, 4, x)
        put(obj, 8, self.table(start + 2))
        obj[17] = (command >> 4) & 7
        obj[6] = self.palette(15)
        self.carrier_path(obj, 0x9A96 if x >= 336 else 0x9AB2)

    def carrier_path(self, obj, path):
        put(obj, 18, path)
        put(obj, 20, self.table(path))
        put(obj, 0, 0x5629)
        obj[23] = 2

    def carrier(self, slot, obj):
        state = word(obj, 0) + 1024
        if state == 0x5A29:
            enemies.path_step(self.program, obj)
        if state == 0x5A20:
            player.move(obj, 7, -256)
        air = state in (0x5A20, 0x5A29)
        walking = state == 0x5B04
        if air or walking:
            obj[22] &= 12
        left = obj[22] in (4, 8)
        facing = -1 if left else 1
        if walking:
            player.move(obj, 3, 256 * facing)
        self.scroll_object(obj)
        x, y = word(obj, 4), word(obj, 8)
        if air:
            art = 0x2826 + 6 * left
        else:
            base = {0x5AC0: 0x2832, 0x5B04: 0x2862, 0x5BB1: 0x2892}[state]
            phase = self.tick if walking else obj[18]
            art = base + 24 * left + 6 * ((phase >> 3) & 3)
        self.draw(obj, art)
        if resolve(obj, slot, self.r, self.edges(0x28DA), self.tick, simple=True):
            self.drop(slot, obj)
            return
        if self.r[0x2FC4] or ((walking or air) and bounds(x, y)[0]):
            self.unlink(slot)
            self.remove(slot)
            return

        def solid(dx, dy):
            return self.solid(0, self.offsets(x + dx * facing, y + dy)[0])

        if air:
            if solid(0, -16):
                put(obj, 8, (y + 7) & ~7)
                obj[18] = 31
                put(obj, 0, 0x56C0)
            elif solid(16, 0) or solid(0, 16):
                put(obj, 0, 0x5620)
        elif walking:
            if solid(16, -20):
                if not solid(18, -14):
                    return
                obj[22] ^= 8
            obj[18] = 31
            put(obj, 0, 0x57B1)
        else:
            obj[18] -= 1
            if not obj[18]:
                if state == 0x5AC0:
                    put(obj, 0, 0x5704)
                else:
                    put(obj, 8, y + 4)
                    self.carrier_path(obj, 0x9AA2 if left else 0x9AB2)

    def drop(self, slot, obj):
        self.unlink(slot)
        self.release(obj[6])
        self.points(0x86EC, obj[6] * 2)
        self.sound(0x50)
        blast = object_pool.allocate(self.r, 0xA000, 0xE7BE)
        if blast:
            for field in (4, 8):
                put(self.r, blast[0] + field, word(obj, field))
        self.make_pickup(obj)

    def make_pickup(self, obj):
        item = self.table(0x27FE + 4 * (obj[17] & 7) + (self.tick & 2))
        obj[17] = item >> 8
        obj[6] = self.palette(item & 255)
        obj[20] = 0
        put(obj, 0, 0x586A)

    def pickup(self, slot, obj):
        if not self.tick & 7:
            obj[20] = (obj[20] + 1) % 12
        self.scroll_object(obj)
        kind = obj[17]
        if kind == 8:
            art = 0x27B6 + 6 * obj[20]
        else:
            if not self.tick & 31:
                self.fade(0x2D34, obj[6], 10 + ((self.tick >> 5) & 1), 0)
            art = 0x278C + 3 * kind
        self.draw(obj, art)
        x, y = word(obj, 4), word(obj, 8)
        if not self.r[0x57] and contact(x, y, self.edges(0x2784), self.r, 0x56)[0]:
            self.sound(0x3A)
            self.points(0x86F4, 0x2784)
            if kind < 8:
                self.r[0x3C] = kind
                dest = 0x37
            else:
                dest = self.table(0x281E + kind - 8)
            self.r[dest] = (self.r[dest] + 1) & 255
            if dest == 0x36:
                self.release(obj[6])
                obj[6] = self.palette(9)
                put(obj, 32, 16)
                put(obj, 0, 0x5914)
                self.speed_flash(slot, obj)
            else:
                self.remove(slot)
        elif bounds(x, y)[0] or self.r[0x2FC4]:
            self.unlink(slot)
            self.remove(slot)

    def speed_flash(self, slot, obj):
        put(obj, 4, word(self.r, 0x24) - 31)
        put(obj, 8, word(self.r, 0x28))
        self.draw(obj, 0x28C2 + 6 * ((obj[32] >> 2) & 3))
        put(obj, 32, word(obj, 32) - 1)
        if not word(obj, 32):
            self.remove(slot)

    def fade(self, base, bank, colour, delay):
        p = base + 12 * bank
        for i, v in ((0, 0x8000 | colour), (4, 1), (8, delay), (10, 31)):
            put(self.r, p + i, v)
