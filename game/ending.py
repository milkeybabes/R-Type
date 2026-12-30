"""The last explosion, escape flight, formation and both credit sequences."""

from struct import pack
from . import object_pool, maps
from .force import put, word
from .heavy import elapsed
from .bydo_tables import formation_step

BLANK = b"\xa0\x0f\0\0" * 4096


class Ending:
    def collapse_bydo(self, o):
        r = self.r
        put(r, 62, 0)
        o[50] = 255
        r[0x2FC6] = 255
        self.points(0x8720, 0)
        self.boss_part(
            0xEF00, 0xC284, ((4, word(o, 4)), (8, word(o, 8) + 4), (32, 352))
        )
        # STOSW advances DI between planes. Strip the priority then erase the next foreground code.
        rear = bytearray(self.read(0xD9000, 8192))
        front = bytearray(self.read(0xD1004, 8192))
        for i in range(0, 8192, 4):
            rear[i + 2] &= 15
            rear[i + 3] = 0
            put(front, i, 0xFA0)
        self.write(0xD9000, rear)
        self.write(0xD1004, front)
        put(o, 48, 384)
        put(o, 0, 0xC1EB)
        r[0x2FC4] = 255

    def blast_field(self, slot, o):
        if not self.tick & 3:
            n = (self.random_word() & 6) // 2
            if n:
                self.sound(80 + n)
            for x, y, mask in ((544, 160, 255), (576, 208, 127)):
                p = self.boss_part(0xF000, 0xE817)
                if not p:
                    break
                put(self.r, p + 4, x + (self.random_word() & mask))
                put(self.r, p + 8, y + (self.random_word() & mask))
        if elapsed(o, 32):
            object_pool.recycle(self.r, slot)

    def escape_tiles(self):
        # $EEA9 replaces two columns of five 8 by 6 blocks on the rear map.
        base = self.offsets(580, 380)[1]
        codes, attrs = maps.expand(self.program, 1, (0x1EAF3, 0x1EB07))
        for x in (0, 8):
            start = (base & 0xFF00) | ((base + x * 4) & 255)
            for y in range(30):
                address = 0xD8000 + start + 256 * y
                for col in range(x, x + 8):
                    self.write(address, pack("<HB", codes[y, col], attrs[y, col]))
                    address += 4

    def escape(self, slot, o):
        state = word(o, 0)
        if state == 0xC1EB:
            left = word(o, 48)
            if left == 380:
                self.r[0x2FC4] = 0
            if left == 128:
                self.escape_tiles()
            if elapsed(o, 48):
                self.r[0x2FC1] = 15
                for p in (0x2EEC, 0x2EF4):
                    put(self.r, p, 192)
                put(o, 16, 224)
                put(o, 0, 0xC238)
            elif left == 129:
                self.sound(26)
        elif elapsed(o, 16):
            if state == 0xC238:
                for bank in (1, 2, 3, 15):
                    self.fade(0x2DF4, bank, 0, 7)
                put(o, 16, 64)
                put(o, 0, 0xC275)
            else:
                self.sound(43)
                object_pool.recycle(self.r, slot)

    def ending_event(self, handler):
        if handler == 0xFF10:
            self.r[0x2FC6] = 0
            cursor = 0x945C
            while self.table(cursor):
                if not self.boss_part(
                    0xFF70,
                    0xFB53,
                    (
                        (16, self.table(cursor)),
                        (18, 0),
                        (4, 288),
                        (8, self.table(cursor + 2)),
                    ),
                    self.table(cursor + 4) & 255,
                ):
                    break
                cursor += 6
        elif handler == 0xF2AB:
            self.boss_part(256, 0xEEB5)
        elif self.boss_part(512, 0xEE3C, ((16, 8),)):
            self.r[0x2EC0:0x2ED0] = bytes(16)
            for p in (0x2EEC, 0x2EF4):
                put(self.r, p, 0)

    def formation_ship(self, slot, o):
        self.draw(o, formation_step(self.program, o))
        if word(o, 4) >= 736 or self.r[0x2FC4]:
            self.remove(slot)

    def caption(self, ptr):
        attr = self.table(ptr)
        size = self.table(ptr + 2)
        dest = self.table(ptr + 4)
        src = 65536 + ptr + 6
        for row in range(size >> 8):
            for col in range(size & 255):
                code = self.program[src]
                src += 1
                self.write(
                    0xD0000 + dest + row * 256 + 4 * col,
                    pack("<HH", 0xDF0 + (60 if code == 32 else code), attr),
                )

    def credits(self, slot, o):
        r = self.r
        state = word(o, 0)
        if state == 0xEEB5:
            r[0x2FBF] = 255
            put(r, 0x2DF4, 0x8010)
            put(r, 0x2DF8, 0)
            put(r, 0x2DFC, 0)
            put(r, 0x2DFE, 31)
            put(r, 0x2EBE, 0)
            r[0x2EC0:0x2EC8] = bytes(8)
            put(r, 0x2EC5, 240)
            put(r, 0x2EEC, 0)
            self.write(0xD0000, BLANK)
            for ptr in (0x8A02, 0x8A20):
                self.caption(ptr)
            put(o, 16, 0x88E8)
            put(o, 18, 48)
            put(o, 20, 1376)
            put(o, 0, 0xEF09)
            return
        if state == 0xEF09:
            if word(r, 0x2ED8) != word(r, 0x2EDA):
                return
            put(r, 0x2EF0, 128)
            put(o, 0, 0xEF1E)
        if state in (0xEF09, 0xEF1E):
            if elapsed(o, 18):
                put(o, 18, 64)
                ptr = word(o, 16)
                put(o, 16, ptr + 2)
                if self.table(ptr):
                    self.caption(self.table(ptr))
                else:
                    put(r, 0x2EF0, 0)
                    put(o, 18, 65535)
            if elapsed(o, 20):
                put(r, 0x2EC4, 0)
                put(r, 0x2EC6, 0)
                put(r, 0x2EBE, 144)
                if r[0x2F2D]:
                    put(o, 16, 288)
                    put(o, 0, 0xEFB8)
                    return
                self.caption(0x8B88)
                put(o, 16, 128)
                self.fade(0x2DF4, 1, 16, 0)
                put(o, 0, 0xEF83)
        elif state == 0xEFB8 and elapsed(o, 16):
            for offset in (0x2EEC, 0x2EF4):
                r[offset : offset + 4] = bytes(4)
            put(r, 0x2F32 + 8 * bool(r[0x2F20]), 1)
            r[0x2F42 + bool(r[0x2F20])] += 1
            self.sound(34)
            self.boss_part(0xFF20, 0x23C8, ((4, 512), (8, 272), (16, 3)), 97)
            put(o, 0, 0xF012)
        elif state == 0xF012:
            r[0x2FC2] = 255
            object_pool.recycle(r, slot)
        elif state == 0xEF83 and elapsed(o, 16):
            for bank in range(15):
                self.fade(0x2DF4, bank, 0, 3)
            put(o, 16, 64)
            put(o, 0, 0xEF97)
        elif state == 0xEF97 and elapsed(o, 16):
            self.write(0xD0000, BLANK)
            put(r, 0x2EEC, 128)
            object_pool.recycle(r, slot)
        elif state == 0xEE3C and word(r, 0x2ED8) == word(r, 0x2EDA) and elapsed(o, 16):
            # The bonus game starts at $06C0, past the first launch.
            for i in (0x2EE6, 0x2EEA):
                put(r, i, 0)
            put(r, 0x2EFE, 0xB9B3)
            r[0x2F42 + bool(r[0x2F20])] += 1
            r[0x2F2D] = r[0x2F42 + bool(r[0x2F20])]
            self.change_stage(self.table(0xB9B5) & 31)

            r[0x2FC0] = 0
            object_pool.recycle(r, slot)
            self.ending_complete = not getattr(self, "second_loop", False)
