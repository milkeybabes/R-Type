"""The two Bit satellites use separate target histories and acceleration tables."""

from . import player
from .force import word, put


class Satellites:
    def bit_standby(self, slot, obj):
        upper = slot == 0x120
        put(obj, 4, 0x120)
        self.box(obj)
        self.draw(obj, 0x26FE, fixed=0x3D0 if upper else 0x3D8)
        if self.r[51] < (1 if upper else 2):
            return
        obj[2:32] = bytes(30)
        history = 0x1D80 if upper else 0x1DC0
        cursor = 0x8C if upper else 0x9C
        x, y = word(self.r, 36), word(self.r, 40)
        for pos in range(0, 32, 2):
            put(self.r, history + pos, y + (16 if upper else -16))
            put(self.r, history + 32 + pos, x)
        put(obj, 4, x)
        put(obj, 8, y)
        put(self.r, cursor, 2)
        put(self.r, cursor + 2, 0)
        obj[6] = self.palette(86)
        put(obj, 0, 0x2D50 if upper else 0x2F11)

    def satellite(self, slot, obj):
        upper = slot == 0x120
        direction, changed = self.r[0x2F25:0x2F27]
        if changed and obj[17] < 224:
            obj[17] += 5
        obj[17] = max(0, obj[17] - 1)
        if not self.tick & 7:
            if obj[19] >= 7:
                obj[17] = 0
            obj[19] = 0
        if not changed:
            obj[19] += 1
        cursor = 0x8C if upper else 0x9C
        history = 0x1D80 if upper else 0x1DC0
        target = 0x15DE + 4 * (direction & 15) + 64 * (obj[17] >> 6)
        write_at = history + (word(self.r, cursor) & 30)
        put(
            self.r,
            write_at,
            word(self.r, 40) + self.table(target + 2) + (32 if upper else -32),
        )
        put(self.r, write_at + 32, word(self.r, 36) + self.table(target))
        put(self.r, cursor, word(self.r, cursor) + 2)
        read_at = history + (word(self.r, cursor + 2) & 30)
        speeds = 0x16DE if upper else 0x171E
        for axis, source in ((4, read_at + 32), (8, read_at)):
            band = (obj[17] >> 3) if direction or axis == 8 else 0
            speed = self.table(speeds + 2 * band)
            gap = word(self.r, source) - word(obj, axis)
            threshold = speed >> 8
            player.move(
                obj,
                axis - 1,
                speed if gap >= threshold else -speed if gap < -threshold else 0,
            )
        put(self.r, cursor + 2, word(self.r, cursor + 2) + 2)
        if not self.tick & 3:
            obj[12] = (obj[12] + 1) % 12
        self.draw(
            obj,
            (0x175E if upper else 0x17A6) + 6 * obj[12],
            fixed=0x3D0 if upper else 0x3D8,
        )
        self.box(obj, 0x17EE)
        self.square(word(obj, 4), word(obj, 8))
        if not self.r[51]:
            self.release(obj[6])
            put(obj, 0, 0x2CE5 if upper else 0x2EA6)
