"""Stage 1, $9CFD. The controller and its independently scheduled parts."""

from . import object_pool, enemies, player
from .heavy import elapsed
from .force import word, put
from .damage import resolve
from .geometry import bounds, contact


class Dobkeratops:
    def boss_part(self, priority, state, fields=(), colour=None):
        new = object_pool.allocate(self.r, priority, state)
        if not new:
            return None
        p = new[0]
        for offset, value in fields:
            put(self.r, p + offset, value)
        if colour is not None:
            self.r[p + 6] = self.palette(colour)
        return p

    def boss_setup(self, slot, o):
        for i in (36, 52, 50):
            put(o, i, 0)
        put(o, 0, 0x9A80)
        put(o, 62, 4096)
        for priority, state, x, y in (
            (0x3810, 0x9B26, 808, 296),
            (0x3818, 0x9B9B, 856, 256),
        ):
            core = self.boss_part(
                priority, state, ((4, x), (8, y), (32, 512), (48, slot)), 21
            )
            if not core:
                return
        put(o, 56, 4)
        put(o, 58, 0x4394)
        for p in range(0x4394, 0x43AC, 6):
            part = self.boss_part(
                0x3821,
                0x9F63,
                (
                    (4, self.table(p)),
                    (8, self.table(p + 2)),
                    (16, self.table(p + 4)),
                    (34, 640),
                    (48, slot),
                    (54, core),
                ),
            )
            if not part:
                return
            put(o, 52, word(o, 52) + 1)
            put(self.r, part + 62, 2304 + (self.random_word() & 31))
            put(o, 58, p + 6)
            elapsed(o, 56)
        put(o, 56, 18)
        put(o, 62, 4096)
        put(o, 60, 0xFF90)
        for n in range(18):
            p = word(o, 58)
            put(o, 60, 0xFF91 + n)
            fields = [
                (off, self.table(p + 2 * i)) for i, off in enumerate((4, 8, 32, 34, 50))
            ]
            if not self.boss_part(
                0xFF90 + n, 0xA035, fields + [(36, 32), (48, slot)], 23
            ):
                return
            put(o, 58, p + 10)
            elapsed(o, 56)
        tip = self.boss_part(
            0xFFA8,
            0xA133,
            (
                (4, 631),
                (8, 191),
                (34, 0x4C76),
                (36, 32),
                (50, 104),
                (48, slot),
                (42, 64),
                (44, 128),
                (40, 0x4460),
            ),
            23,
        )
        if tip:
            put(self.r, tip + 38, self.random_word() & 63)

    def boss_control(self, slot, o):
        r = self.r
        if word(o, 0) == 0x9AC8:
            if elapsed(o, 34):
                r[0x2FC6] = 1
                for p in (0x2EEC, 0x2EF4):
                    put(r, p, 128)
                    put(r, p + 2, 0)
                object_pool.recycle(r, slot)
            elif word(o, 34) == 16:
                self.sound(26)
                self.sound(28)
                r[0x2FC1] = 255
            return
        if not elapsed(o, 62):
            if not word(o, 52):
                put(r, 0x2EF4, 64)
                put(r, 0x2EF6, 0)
            if r[0x2FC4]:
                r[0x2EEC:0x2EF0] = r[0x2EF4:0x2EF8] = bytes(4)
                object_pool.recycle(r, slot)
                self.sound(26)
                return
            if word(o, 36):
                r[0x2FC4] = 1
            elif not word(o, 50):
                return
        self.sound(27)
        r[0x2FC6] = 1
        put(o, 0, 0x9AC8)
        put(o, 34, 192)

    def jaws(self, slot, o):
        self.scroll_object(o, 1)
        art = 0x44AC
        if word(o, 0) == 0x9B26 and elapsed(o, 32):
            put(o, 0, 0x9B39)
        if word(o, 0) == 0x9B39:
            t = (word(o, 32) + 1) % 384
            put(o, 32, t)
            if t >= 192:
                art = 0x44A6 if 208 <= t < 368 else 0x44A0
        self.draw(o, art)
        if word(o, 4) < 288:
            self.remove(slot)
        elif word(self.r, word(o, 48) + 50):
            self.release(o[6])
            put(o, 0, 0xE7BE)
        elif self.r[0x2FC4]:
            self.remove(slot)

    def core(self, slot, o):
        self.scroll_object(o, 1)
        state = word(o, 0)
        parent = word(o, 48)
        if state == 0x9B9B:
            self.draw(o, 0x44D2)
            if self.r[0x2FC4]:
                self.remove(slot)
            elif elapsed(o, 32):
                put(o, 0, 0x9C33)
                put(o, 32, 63)
                self.release(o[6])
                o[6], o[60], o[61] = self.palette(22), self.palette(85), 0
            elif word(o, 32) == 96:
                for _ in range(4):
                    p = self.boss_part(0xF280, 0xE7B6)
                    if not p:
                        break
                    for off in (4, 8):
                        put(
                            self.r,
                            p + off,
                            word(o, off) + (self.random_word() & 31) - 16,
                        )
            return
        if state == 0x9C33:
            self.draw(o, 0x44DE + 6 * ((o[32] >> 4) & 3))
        else:
            put(o, 32, (o[32] - 1) & 127)
            if o[61]:
                o[61] -= 1
                flash = not self.tick & 4
            else:
                flash = False
            self.draw(o, 0x44F6 + 6 * (o[32] >> 4), palette=o[60] if flash else o[6])
        if self.r[0x2FC4]:
            pass
        elif state == 0x9C33:
            if elapsed(o, 32):
                put(o, 0, 0x9C70)
                put(o, 32, 192)
                o[31], o[47] = 0, 30
            return
        else:
            old = o[31]
            resolve(o, slot, self.r, self.edges(0x4526), self.tick, lock=False)
            if old != o[31]:
                self.sound(87)
                o[61] = 16
                flash_slot = self.boss_part(
                    0xF800, 0xFC20, ((16, 16), (32, 3), (48, 35), (50, 22), (52, 6))
                )
            if o[31] >= o[47]:
                self.points(
                    0x8714,
                    (
                        word(self.r, flash_slot + 26)
                        if old != o[31] and flash_slot
                        else 0x4526
                    ),
                )
                put(self.r, parent + 50, 1)
                put(o, 0, 0x9D30)
                put(o, 16, 0x454E)
                put(o, 18, 1)
                self.core_burst(slot, o)
                return
            if o[32] == 48:
                x, y = word(o, 4) - 8, word(o, 8) - 12
                if self.boss_part(
                    0xF000,
                    0x9E07,
                    ((52, x), (4, x), (56, y), (8, y), (48, 32), (16, 64)),
                    63,
                ):
                    self.sound(100)
            if word(o, 4) >= 288:
                return
            put(self.r, parent + 36, 65535)
        self.release(o[60])
        self.remove(slot)

    def burst_noise(self):
        variation = self.random_word() & 3
        if variation:
            self.sound(80 + variation)

    def core_burst(self, slot, o):
        self.scroll_object(o, 1)
        if elapsed(o, 18):
            self.burst_noise()
            self.random_word()
            put(o, 18, 1)
            p = word(o, 16)
            if self.boss_part(
                0xEF00,
                self.table(p + 4),
                (
                    (4, word(o, 4) + self.table(p)),
                    (8, word(o, 8) + self.table(p + 2)),
                    (62, 0x452E),
                ),
            ):
                put(o, 16, p + 6)
        if self.table(word(o, 16)) == 0x8000:
            self.release(o[60])
            self.remove(slot)

    def spit(self, slot, o):
        if self.r[0x2FC4]:
            return self.remove(slot)
        state = word(o, 0)
        leader = state in (0x9E07, 0x9E78)
        curved = state in (0x9E78, 0x9F18)
        if state == 0x9E07:
            elapsed(o, 16)
            if not o[16] & 3:
                self.boss_part(
                    0xF000,
                    0x9EC0,
                    (
                        (4, word(o, 52)),
                        (8, word(o, 56)),
                        (16, word(o, 16)),
                        (48, 32),
                        (50, slot),
                    ),
                    63,
                )
        if curved:
            if elapsed(o, 22):
                put(o, 22, 2)
                put(o, 20, word(o, 20) + word(o, 18))
            player.move(o, 7, self.signed(o, 20))
        put(o, 4, word(o, 4) - 4)
        phase = self.tick + (0 if leader else word(o, 16))
        self.draw(o, 0x44BA + 6 * ((phase >> 2) & 3))
        x, y = word(o, 4), word(o, 8)
        if not self.r[87] and contact(x, y, self.edges(0x44B2), self.r, 86)[0]:
            self.r[87] = 1
        if curved:
            if bounds(x, y)[0]:
                self.remove(slot)
        elif elapsed(o, 48):
            sy = word(self.r, 40)
            accel = (
                (32 if sy >= 260 else 0 if sy >= 242 else -32)
                if leader
                else word(self.r, word(o, 50) + 18)
            )
            put(o, 18, accel)
            put(o, 20, 0)
            put(o, 22, 2)
            put(o, 0, 0x9E78 if leader else 0x9F18)

    def anchor(self, slot, o):
        if self.r[0x2FC4]:
            return object_pool.recycle(self.r, slot)
        if word(o, 0) == 0x9F63:
            self.scroll_object(o)
            if elapsed(o, 34):
                o[31], o[47] = 0, 1
                put(o, 0, 0x9F84)
            return
        if word(o, 0) == 0x9F84:
            if not elapsed(o, 62):
                self.scroll_object(o)
                resolve(o, slot, self.r, self.edges(0x46C4), self.tick, lock=False)
                if o[31] < o[47] and self.r[word(o, 54) + 31] < 15:
                    return
            x, y = word(o, 4), word(o, 8)
            put(o, 32, self.offsets(x, y)[0])
            p = self.boss_part(0xFE00, 0xE7B6, ((4, x + 4), (8, y - 4)))
            if p:
                self.sound(82)
                self.points(0x86F0, word(self.r, p + 26))
            put(o, 0, 0x9FE9)
            return
        if self.tick & 1:
            return
        if not self.tick & 7:
            self.sound(98)
        if self.erase_path(o, 16, 0):
            p = word(o, 48) + 52
            put(self.r, p, word(self.r, p) - 1)
            object_pool.recycle(self.r, slot)

    def erase_path(self, o, cursor, layer):
        cell = word(o, 32)
        self.write(0xD0000 + layer * 0x8000 + cell, b"\xa0\x0f")
        p = word(o, cursor)
        step = self.table(p)
        put(o, cursor, p + 2)
        if step == 0x8000:
            return True
        put(o, 32, ((cell + step) & 255) | ((cell + (step & 0xFF00)) & 0xFF00))
        return False

    def tail(self, slot, o):
        state = word(o, 0)
        if state == 0xA107:
            if elapsed(o, 50):
                self.release(o[6])
                self.burst_noise()
                put(o, 0, 0xE7BE)
            else:
                self.scroll_object(o, 1)
                self.draw(o, word(o, 32))
            return
        tip = state != 0xA035
        if state == 0xA133 and self.r[0x2FC4]:
            return self.remove(slot)
        if state == 0xA1A3:
            self.enemy_fire(o)
        self.scroll_object(o, 1)
        if state == 0xA1A3:
            player.move(o, 3, self.signed(o, 16))
            player.move(o, 7, self.signed(o, 18))
        if tip:
            put(o, 32, self.table(0x4CC6 + self.aim_at_ship(o) // 2))
        self.draw(o, word(o, 32))
        o[31], o[47] = 0, 128
        resolve(o, slot, self.r, self.edges(0x4CBE), self.tick, lock=False)
        if state == 0xA1A3:
            enemies.segment_clock(o, self.program)
            if self.r[0x2FC4]:
                self.remove(slot)
            elif word(self.r, word(o, 48) + 50):
                put(o, 0, 0xA107)
        elif self.r[0x2FC4]:
            self.remove(slot)
        elif elapsed(o, 36):
            p = word(o, 34)
            put(o, 36, p)
            put(o, 16, self.table(p))
            put(o, 18, -self.table(p + 2))
            put(o, 20, self.table(p + 4))
            put(o, 34, p + 6)
            put(o, 0, 0xA1A3 if tip else 0xA08B)
            if tip:
                self.gun(o, 48)
                if not self.r[0x2F2D]:
                    put(o, 40, 0)

    def core_flash(self, slot, o):
        done = self.r[0x2FC4]
        if not done:
            if not self.tick & word(o, 32):
                self.boss_palette(o, 50 if self.tick & (word(o, 32) + 1) else 48)
            done = elapsed(o, 16)
        if done:
            self.boss_palette(o, 50)
            object_pool.recycle(self.r, slot)

    def boss_palette(self, o, field):
        p = 0x2DF4 + 12 * word(o, 52)
        for off, value in ((0, 0x8000 | o[field]), (4, 0), (8, 0), (10, 31)):
            put(self.r, p + off, value)

    def tile_burst(self, slot, o):
        if word(o, 0) == 0xE700:
            put(o, 18, 16)
            o[13] = 2
            put(o, 14, 0x8506)
            o[6] = self.palette(1)
            put(o, 0, 0xE71C)
            return
        if elapsed(o, 18):
            put(o, 32, self.offsets(word(o, 4) - 12, word(o, 8) + 12)[1])
            while not self.erase_path(o, 62, 1):
                pass
            put(o, 18, 65535)
        self.scroll_object(o, 1)
        p = word(o, 14)
        self.draw(o, self.table(p + 2))
        o[13] -= 1
        if not o[13]:
            put(o, 14, p + 4)
            o[13] = self.table(p + 4) & 255
        if not o[13] or self.r[0x2FC4]:
            self.remove(slot)

    def boss_event(self, handler):
        if handler == 0x9CFD:
            if self.boss_part(0x3800, 0x9915, ((16, 0),)):
                self.sound(25)
        elif handler == 0xF829:
            for p in (0x2EEC, 0x2EF4):
                self.r[p : p + 4] = bytes(4)
        elif handler == 0x5996:
            for i in range(15):
                self.fade(0x2DF4, i, 0, 3)
