"""The Stage 7 machine room. Child priorities place the controller last."""

from .force import word, put
from .heavy import elapsed
from .damage import resolve
from . import object_pool, player, enemies
from .works_tables import increment, gate_frame, drop_due, install_drop

# Handler, sprite record, collision record, palette, random pose bit.
SCRAP = {
    **{
        pc: (0x616C + 12 * i, 0x6244, 95, 8)
        for i, pc in enumerate((0xBF40, 0xBF72, 0xBF7E, 0xBF8A, 0xBF96, 0xBFA2))
    },
    0xBFAE: (0x61B4, 0x6254, 95, 0),
    0xBFC3: (0x61C0, 0x6244, 15, 4),
    0xC008: (0x61CC, 0x6244, 68, 0),
    0xC031: (0x622C, 0x624C, 12, 2),
    0xC063: (0x6238, 0x6244, 46, 2),
}


class Disposal:
    def disposal_routes(self):
        self.routes.update(
            {
                0xBC05: self.disposal_setup,
                0xBCD5: self.disposal_clock,
                0xBD50: self.disposal_exit,
                0xBD97: self.shutter,
                0xBDFD: self.shutter,
                0xBE9B: self.shutter_spark,
                0xBEA7: self.chutes,
                0xC095: self.falling,
                0xC132: self.floor_timer,
                0xC1B2: self.floor_gun,
                0xC281: self.side_press,
                0xC3E8: self.press_collapse,
                0xC43F: self.press_shot,
                0xC469: self.press_shot,
            }
        )
        self.routes.update(dict.fromkeys(SCRAP, self.scrap_setup))

    def disposal_setup(self, slot, o):
        for k, v in ((16, 0), (48, 0), (32, 960), (34, 5), (36, 720)):
            put(o, k, v)
        while word(o, 34):
            p = self.boss_part(
                0xA100,
                0xB997,
                ((4, word(o, 36)), (8, 352), (48, 0), (32, word(o, 32)), (16, slot)),
                47,
            )
            if not p:
                break
            put(o, 32, word(o, 32) - 32)
            put(o, 36, word(o, 36) + 64)
            elapsed(o, 34)
        self.boss_part(
            0xA110,
            0xBAA7,
            ((48, 0), (32, 0x611E), (16, slot), (50, 32), (52, 32), (54, 32)),
        )
        self.boss_part(0xA120, 0xBD32, ((16, slot), (32, 0), (34, 0x627C)))
        p = self.boss_part(
            0xA130, 0xBE81, ((16, slot), (4, 744), (8, 272), (48, 65535), (50, 383))
        )
        if p:
            self.r[p + 31] = 0
            self.r[p + 47] = 85
            self.r[p + 60] = self.palette(85)
            self.r[p + 61] = 0
            self.r[p + 6] = self.palette(84)
        put(o, 0, 0xB8D5)

    def disposal_clock(self, slot, o):
        if self.r[0x2FC4]:
            self.sound(26)
            object_pool.recycle(self.r, slot)
            return
        age = increment(o, 16)
        if age == 736:
            for k in (0x2EEC, 0x2EF4):
                self.r[k : k + 4] = bytes(4)
        if age == 768:
            self.sound(25)
            rows = bytearray(self.read(0xD1000, 512))
            for k in range(2, 512, 4):
                rows[k] |= 128
            self.write(0xD1000, rows)
        if age >= 4384:
            o[48] = 255
            self.sound(27)
        if age == 4448 or o[49]:
            self.r[0x2FC6] = 1
            put(o, 50, 192)
            put(o, 0, 0xB950)

    def disposal_exit(self, slot, o):
        if not self.r[0x2FC4]:
            if word(o, 50) == 64:
                self.sound(26)
                self.sound(28)
                self.r[0x2FC1] = 255
            if not elapsed(o, 50):
                return
        self.r[0x2FC4] = 255
        for k, v in ((0x2EEC, 128), (0x2EF4, 96)):
            put(self.r, k, v)
            put(self.r, k + 2, 0)
        object_pool.recycle(self.r, slot)

    def shutter(self, slot, o):
        self.scroll_object(o)
        if self.r[0x2FC4]:
            self.remove(slot)
            return
        closing = word(o, 0) == 0xB9FD
        age = increment(o, 48)
        delay = word(o, 32)
        if age == (32 if closing else delay + 16):
            self.sound(104)
        self.draw(o, gate_frame(age, delay, closing), 2)
        o[31] = 0
        o[47] = 160
        resolve(o, slot, self.r, self.edges(0x6116), self.tick, lock=False)
        parent = word(o, 16)
        if closing:
            if word(o, 4) < 288:
                self.remove(slot)
        elif self.r[parent + 48]:
            put(o, 48, 0)
            put(o, 0, 0xB9FD)
        elif self.r[parent + 49]:
            for k in range(0x60B6, 0x60E6, 4):
                p = self.boss_part(
                    0xE000,
                    0xBA9B,
                    (
                        (4, word(o, 4) + self.table(k)),
                        (8, word(o, 8) + self.table(k + 2)),
                    ),
                )
                if not p:
                    break
                put(self.r, p + 48, (self.random_word() & 7) + (word(o, 4) >> 4) + 3)
            self.remove(slot)

    def shutter_spark(self, slot, o):
        if elapsed(o, 48):
            put(o, 0, 0xE7B6)

    def chutes(self, slot, o):
        if self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)
            return
        if drop_due(o):
            p = self.boss_part(0xF00, self.table(0x612C + (self.random_word() & 62)))
            if p:
                install_drop(self.program, o, memoryview(self.r)[p : p + 64])
        if word(self.r, word(o, 16) + 48):
            object_pool.recycle(self.r, slot)

    def scrap_setup(self, slot, o):
        pc = word(o, 0) + 1024
        if pc == 0xBFC3 and (self.random_word() + self.tick) & 7:
            object_pool.recycle(self.r, slot)
            return
        art, box, colour, mask = SCRAP[pc]
        if mask and self.random_word() & mask:
            art += 6
        put(o, 34, art)
        put(o, 36, box)
        put(o, 38, int(pc == 0xBFAE))
        o[47] = 12 if pc == 0xBFAE else 1
        o[6] = self.palette(colour)
        o[50] = int(pc == 0xBFC3)
        o[51] = int(pc == 0xC008)
        put(o, 0, 0xBC95)

    def falling(self, slot, o):
        if self.r[0x2FC4]:
            self.cave_remove(slot, o)
            return
        y = player.move(o, 7, self.signed(o, 32))
        art = word(o, 34)
        self.draw(o, art + ((self.tick & 60) * 3 // 2 if o[51] else 0))
        if word(o, 38):
            self.draw(o, art + 6)
        old = o[31]
        resolve(o, slot, self.r, self.edges(word(o, 36)), self.tick)
        if old != o[31] and o[47] != 1:
            self.sound(86)
        if o[31] >= o[47]:
            self.sound(81)
            self.points(0x86E8, 0)
        elif y >= 176:
            if not self.r[word(o, 16) + 49]:
                return
            self.sound(81)
            self.points(0x86E8, 0)
        self.unlink(slot)
        self.release(o[6])
        if o[50]:
            o[17] = self.random_word() & 7
            self.make_pickup(o)
        else:
            put(o, 0, 0xE7BE)

    def floor_timer(self, slot, o):
        if self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)
            return
        age = increment(o, 32)
        if age >= 864 and not age & 127:
            k = word(o, 34)
            x = self.table(k)
            advance = x == 0x8000
            if not advance:
                p = self.boss_part(
                    0x2000, 0xBDB2, ((4, x), (8, 144), (48, 0), (16, word(o, 16))), 33
                )
                if p:
                    self.r[p + 47] = 2
                    self.r[p + 31] = 0
                    self.sound(101)
                    advance = True
            if advance:
                put(o, 34, k + 2 if self.table(k + 2) else 0x627C)
        if word(self.r, word(o, 16) + 48):
            object_pool.recycle(self.r, slot)

    def floor_gun(self, slot, o):
        if self.r[0x2FC4]:
            self.cave_remove(slot, o)
            return
        age = word(o, 48)
        if age >= 192:
            player.move(o, 7, -256)
        if age < 64:
            player.move(o, 7, 256)
        sector = self.aim_at_ship(o)
        if age in (96, 160):
            k = 0x9010 + sector
            self.boss_part(
                0xA000,
                0xE601,
                (
                    (4, word(o, 4)),
                    (8, word(o, 8)),
                    (48, self.table(k)),
                    (50, self.table(k + 2)),
                    (32, 3),
                ),
                86,
            )
        self.draw(o, self.table(0x625C + sector // 2), 2)
        resolve(o, slot, self.r, self.edges(0x630A), self.tick)
        if o[31] >= o[47] or self.r[word(o, 16) + 49]:
            self.cave_remove(slot, o, kill=(82, 0x86F4, 0xE7BE))
        elif increment(o, 48) == 256:
            self.cave_remove(slot, o)

    def side_press(self, slot, o):
        if self.r[0x2FC4]:
            self.cave_remove(slot, o, 60)
            return
        if increment(o, 48) < 1280:
            return
        parent = word(o, 16)
        if word(o, 50) >= 256 and self.r[parent + 48]:
            self.cave_remove(slot, o, 60)
            return
        age = increment(o, 50)
        if age >= 384:
            age = 0
            put(o, 50, 0)
            p = self.boss_part(
                0x1000,
                0xC03F,
                (
                    (4, word(o, 4) - 48),
                    (8, word(o, 8) - 24),
                    (18, 0xA7FC),
                    (20, self.table(0xA7FC)),
                ),
                95,
            )
            if p:
                put(self.r, p + 52, self.table(0x6312 + (self.random_word() & 6)))
                self.r[p + 23] = 1
        if age >= 256:
            return
        if age == 16:
            self.sound(103)
        player.move(o, 3, self.signed(self.program, 0x1631A + ((age & 240) >> 3)))
        index = (age & 248) >> 2
        flash = o[60] if o[61] and self.tick & 1 else None
        if o[61]:
            o[61] -= 1
        self.draw(o, self.table(0x633A + index), 2, palette=flash)
        saved = word(o, 30), word(o, 46), word(o, 8)
        put(o, 8, saved[2] - 16)
        o[47] = 160
        resolve(o, slot, self.r, self.edges(self.table(0x637C + index)), self.tick)
        for k, v in zip((30, 46, 8), saved):
            put(o, k, v)
        resolve(o, slot, self.r, self.edges(0x63BE), self.tick)
        if o[31] != saved[0] >> 8:
            o[61] = 5
        if o[31] >= o[47]:
            self.r[parent + 49] = 255
            self.unlink(slot)
            self.release(o[6])
            self.release(o[60])
            put(o, 0, 0xBFE8)
            put(o, 48, 128)
            rows = bytearray(self.read(0xD1000, 8192))
            for k in range(2, 8192, 4):
                rows[k] &= 15
                rows[k + 1] = 0
            self.write(0xD1000, rows)

    def press_collapse(self, slot, o):
        if not self.tick & 3:
            self.sound(82 + ((self.random_word() >> 1) & 1))
        p = self.boss_part(0x7000, 0xE7B6)
        if p:
            put(self.r, p + 4, 320 + (self.random_word() & 511))
            a = self.random_word()
            put(self.r, p + 8, (a & 127) + 128 + (160 if a & 128 else 0))
            if a & 64:
                put(self.r, p, 0xE817)
        if elapsed(o, 48):
            object_pool.recycle(self.r, slot)

    def press_shot(self, slot, o):
        if self.r[0x2FC4]:
            self.cave_remove(slot, o)
            return
        if enemies.path_step(self.program, o):
            if word(o, 0) == 0xC03F:
                self.sound(102)
                put(o, 0, 0xC069)
                o[23] = 3
            else:
                self.unlink(slot)
                self.release(o[6])
                put(o, 0, 0xE7BE)
            return
        self.draw(o, word(o, 52))
        if resolve(o, slot, self.r, self.edges(0x6244), self.tick, simple=True):
            self.points(0x871C, 0)
            self.unlink(slot)
            self.release(o[6])
            put(o, 0, 0xE7BE)
