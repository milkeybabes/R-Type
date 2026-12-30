"""Native stage intermission, including the seven staggered digit stops."""

from struct import pack
from . import object_pool
from .force import word, put
from .heavy import elapsed


class StageClear:
    def enter_score(self):
        r = self.r
        r[0x2EEC:0x2EFC] = bytes(16)
        if word(r, 32) != 0x2027:
            return
        r[0x2FC4] = r[0x2FC6] = 1
        r[0x2EC0:0x2ED0] = bytes(16)
        self.boss_part(0xFF00, 0xF1BF)
        self.score_wait = 2

    def score_jobs(self):
        # The tile clears and two text rows span two blanks.
        if self.score_wait == 2:
            self.write(0xD0200, b"\xa0\x0f\x00\x00" * 3968)
            if self.r[0x2FCD] in (3, 11):
                # The interrupt can catch $ECAD in the middle of plane B.
                # Estimate progress from sprite work. Two protected timeout
                # traces stopped at $13F4 and $2070 after 38 and 27 entries.
                used = (word(self.r, 0x2EFC) - 192) // 8
                end = min(0x4000, max(0, 0x2070 + (27 - used) * 292))
                self.write(0xD8000, bytes.fromhex("a00f0000") * (end // 4))
                self.score_wait -= 1
                return
            self.write(0xD8000, b"\xa0\x0f\x00\x00" * 4096)
        else:
            if self.r[0x2FCD] in (3, 11):
                self.write(0xD8000, bytes.fromhex("a00f0000") * 4096)
            for p in (0x8BAA, 0x8BCE):
                attr = self.table(p)
                dst = 0xD0000 + self.table(p + 4)
                for n in range(self.program[65536 + p + 2]):
                    code = self.program[65536 + p + 6 + n]
                    self.write(
                        dst + 4 * n,
                        pack("<HH", 0xDF0 + (60 if code == 32 else code), attr),
                    )
        self.score_wait -= 1

    def score_screen(self, slot, o):
        r = self.r
        state = word(o, 0)
        if state == 0xF1BF:
            if self.score_wait:
                return
            number = self.table(0x8BE0 + 2 * r[0x2FCD])
            self.write(
                0xD1774,
                pack("<4H", 0xDF0 + (number & 255), 5, 0xDF0 + (number >> 8), 5),
            )
            self.fade(0x2DF4, 5, 16, 0)
            base = 0x3018 if r[0x2F20] else 0x2FD8
            base += (r[0x2FCD] - 1) * 4
            digits = bytearray(int(c, 16) for c in r[base : base + 4][::-1].hex())
            for i in range(1, 8):
                if digits[i]:
                    break
                digits[i] = 255
            r[0x3058:0x3060] = digits
            put(o, 48, 224)
            put(o, 0, 0xF260)
        elif state == 0xF260:
            if elapsed(o, 48):
                self.fade(0x2DF4, 5, 0, 0)
                put(o, 48, 32)
                put(o, 0, 0xF34D)
                return
            moving = False
            for i, stop in enumerate((16, 32, 48, 80, 112, 144, 160)):
                digit = r[0x3059 + i]
                if o[48] < stop:
                    continue
                if digit == 255:
                    if o[48] == stop:
                        r[0x3059 + i] = 0
                    continue
                if o[48] > stop:
                    digit = self.random_word() & 15
                    if digit >= 10:
                        digit &= 7
                    moving = True
                self.write(0xD1D90 + 4 * i, pack("<HH", 0xE20 + digit, 5))
            if moving and not self.tick & 3:
                self.sound(85)
        elif elapsed(o, 48):
            object_pool.recycle(r, slot)
            put(r, 0x2EEC, 128)
            for p in range(0x2DF4, 0x2DF4 + 180, 12):
                put(r, p, 0x8000)
                put(r, p + 4, 0)
