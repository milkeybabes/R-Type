"""$A62E. The heart lives in the foreground tile ring."""

from struct import pack
from .cave_tables import tile_rows
from .force import word, put
from .heavy import elapsed
from .damage import resolve
from . import object_pool


class CaveHeart:
    def start_heart(self):
        p = self.boss_part(
            0x3800,
            0xA290,
            ((4, 512), (8, 260), (32, 0), (34, 356), (36, 480), (16, 0), (18, 0x4D1C)),
        )
        if p:
            self.r[0x2EEC:0x2EF0] = self.r[0x2EF4:0x2EF8] = bytes(4)
            self.r[p + 31] = self.r[p + 63] = 0
            self.r[p + 47] = 8
            self.sound(25)

    def heart(self, slot, o):
        state = word(o, 0)
        if state == 0xA523:
            self.heart_collapse(slot, o)
            return
        # $A693 returns while damage <= 8. Recoil must finish before this test.
        if state == 0xA290:
            if o[31] > o[47]:
                self.r[0x2FC6] = 1
                self.points(0x8718, 0)
                self.boss_part(
                    0xEF00,
                    0xA6A5,
                    ((4, word(o, 4)), (8, word(o, 8) + 4), (16, 0x5602), (32, 352)),
                )
                self.strip_priority()
                put(o, 48, 384)
                put(o, 0, 0xA523)
                return
            if elapsed(o, 36):
                put(o, 36, 15)
                put(o, 0, 0xA334)
        else:
            if state != 0xA2B0:
                start = 65536 + self.table(
                    (0x51CA if state == 0xA334 else 0x51DA) + (o[36] & 14)
                )
                tile_rows(
                    self.write,
                    self.offsets(492, 268)[0],
                    self.program[start : start + 96],
                    4,
                    24,
                )
                if elapsed(o, 36):
                    if state == 0xA334:
                        put(o, 36, 4)
                        put(o, 0, 0xA2B0)
                    elif state == 0xA375:
                        put(o, 36, 15)
                        put(o, 0, 0xA290)
                    else:
                        o[63] = o[31]
                        put(o, 36, 224)
                        put(o, 0, 0xA290)
            if state in (0xA334, 0xA2B0) and word(o, 16) < 0x1738:
                resolve(
                    o,
                    slot,
                    self.r,
                    self.edges(0x54EA),
                    self.tick,
                    lock=False,
                    ship=False,
                )
                if o[31] != o[63]:
                    self.sound(87)
                    put(o, 36, 15)
                    put(o, 0, 0xA3B3)
                    for bank in (7, 8):
                        if not self.boss_part(
                            0xF800,
                            0xFC20,
                            ((16, 16), (32, 3), (48, 36), (50, 32 + bank), (52, bank)),
                        ):
                            break
                elif state == 0xA2B0 and elapsed(o, 36):
                    put(o, 36, 15)
                    put(o, 0, 0xA375)
        self.heart_clock(slot, o)

    def strip_priority(self):
        data = bytearray(self.read(0xD1C02, 4608))
        for p in range(0, 4608, 4):
            put(data, p, data[p] & 15)
        self.write(0xD1C02, data)

    def heart_fade(self, delay):
        for bank in range(15):
            self.fade(0x2DF4, bank, 0, delay)

    def heart_exit(self, slot, aborted=False):
        r = self.r
        r[0x2EF0:0x2EF4] = bytes(4)
        for p in (0x2EEC, 0x2EF4):
            put(r, p, 0 if aborted else 128)
            put(r, p + 2, 0)
        if aborted:
            self.sound(26)
        else:
            r[0x2FC6] = 1
        object_pool.recycle(r, slot)

    def heart_clock(self, slot, o):
        """Keep the independent worm, tissue and escape timers running."""
        if self.r[0x2FC4]:
            self.heart_exit(slot, True)
            return
        age = word(o, 16)
        if age < 0x1720 and not self.tick & 15:
            self.fade(0x2DF4, 7, 46 if self.tick & 16 else 39, 0)
        age += 1
        put(o, 16, age)
        if age == 0x1740:
            self.r[0x2FC6] = 1
            self.heart_fade(1)
            self.sound(26)
            self.sound(28)
            self.r[0x2FC1] = 255
        if age == 0x1760:
            self.strip_priority()
        if age >= 0x1780:
            self.heart_exit(slot)
            return
        if elapsed(o, 34):
            p = 0x4D62 + word(o, 32)
            delay = self.table(p + 2)
            put(o, 34, delay)
            if delay:
                self.start_worm(slot, self.table(p))
                put(o, 32, word(o, 32) + 4)
        p = word(o, 18)
        if age >= self.table(p):
            self.boss_part(128, 0xA5EB, ((16, self.table(p + 2)), (48, slot)))
            put(o, 18, p + 4)

    def tissue(self, slot, o):
        if word(o, 0) == 0xA5EB:
            p = 0x4D82 + 10 * word(o, 16)
            for j, k in enumerate((16, 18, 20, 4, 8)):
                put(o, k, self.table(p + 2 * j))
            put(o, 22, self.offsets(word(o, 4), word(o, 8))[0])
            put(o, 32, 272 + (self.random_word() & 3))
            put(o, 0, 0xA638)
            return
        if word(self.r, word(o, 48)) == 0xA523 or self.r[0x2FC4] or elapsed(o, 32):
            object_pool.recycle(self.r, slot)
            return
        if o[32] & 3:
            return
        if not o[32] & 7:
            self.sound(95)
        p = word(o, 16 if o[32] & 4 else 18)
        rows, cols = o[20], o[21]
        data = b"".join(
            pack("<HH", self.table(p + 2 * j), 136) for j in range(rows * cols)
        )
        tile_rows(self.write, word(o, 22), data, rows, 4 * cols)

    def heart_collapse(self, slot, o):
        if elapsed(o, 48):
            self.heart_exit(slot)
            return
        timer = word(o, 48)
        if timer == 256:
            self.sound(27)
            self.heart_fade(7)
        if timer < 256:
            if timer == 128:
                self.sound(26)
                self.sound(28)
                self.r[0x2FC1] = 255
            put(self.r, 0x2EF0, 192 if timer & 2 else -256)
            put(self.r, 0x2EF2, 0 if timer & 2 else -1)

    def heart_debris(self, slot, o):
        put(o, 8, word(o, 8) + word(self.r, 0x2ED2))
        if not self.tick & 1:
            if not self.tick & 3:
                n = (self.random_word() & 6) >> 1
                if n:
                    self.sound(80 + n)
            p = self.boss_part(0xF000, 0xE7B6)
            if p:
                if not self.random_word() & 6:
                    put(self.r, p, 0xE817)
                ptr = word(o, 16)
                pos = self.table(ptr)
                put(self.r, p + 4, word(o, 4) + self.table(pos))
                put(self.r, p + 8, word(o, 8) + self.table(pos + 2))
                put(o, 16, ptr + 2 if self.table(ptr + 2) else 0x5602)
        if self.r[0x2FC4] or elapsed(o, 32):
            object_pool.recycle(self.r, slot)
