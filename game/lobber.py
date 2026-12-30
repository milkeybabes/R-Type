"""Stage 1 ground launcher. It alternates between pacing and a salvo of arcing shots."""

from . import object_pool, player
from .damage import resolve
from .force import word, put
from .geometry import bounds


class Lobber:
    def spawn_lobber(self, cmd):
        new = object_pool.allocate(self.r, 0x8230, 0x7607)
        if not new:
            return
        obj = memoryview(self.r)[new[0] : new[0] + 64]
        start = 0x8DD0 + 4 * (cmd & 15)
        put(obj, 4, self.table(start))
        put(obj, 8, self.table(start + 2) - 8)
        period = self.table(0x3346 + 2 * self.r[0x2F2E])
        for field, value in ((34, period), (36, period), (32, 32), (48, 128)):
            put(obj, field, value)
        obj[31], obj[47] = 0, 6
        obj[6], obj[60], obj[61] = self.palette(43), self.palette(85), 0

    def pace(self, obj):
        gap = word(obj, 4) - word(self.r, 36)
        waiting = 104 < gap <= 124
        if not waiting:
            put(obj, 16, 512 if gap <= 104 else -384)
        put(obj, 0, 0x759F if waiting else 0x7502)
        put(obj, 32, 8)

    def lobber(self, slot, obj):
        state = word(obj, 0) + 1024
        if state == 0x7A07:
            put(obj, 16, -384)
            put(obj, 0, 0x7502)
            put(obj, 32, 8)
            return
        self.scroll_object(obj)
        walking = state == 0x7902
        ready = state in (0x7902, 0x799F)
        shooting = state == 0x7AAC
        dx = self.signed(obj, 16)
        if ready:
            art = 0x337E if dx < 0 else 0x334E
            if walking:
                art += 6 * ((obj[48] >> 2) & 7)
        elif shooting:
            put(obj, 48, word(obj, 48) + 1)
            art = word(obj, 22) + (6 if obj[48] & 8 else 0)
        else:
            art = word(obj, 20) + 6 * ((obj[32] >> 3) & 3)
        self.draw_armoured(obj, art, 1)
        if shooting and not obj[48] & 15:
            self.lob(obj)
        if self.armour_hit(slot, obj, 0x3426, 12):
            self.points(0x86F8, 0x3426)
            self.sound(0x51)
            self.unlink(slot)
            self.release(obj[6])
            self.release(obj[60])
            put(obj, 0, 0xE7BE)
            return
        if walking:
            probe = self.offsets(
                word(obj, 4) + (16 if dx >= 0 else -16), word(obj, 8) - 12
            )[0]
            if self.solid(0, probe):
                put(obj, 0, 0x759F)
                put(obj, 32, 8)
                return
            player.move(obj, 3, dx)
        if state != 0x799F and bounds(word(obj, 4), word(obj, 8))[0]:
            self.retire_armoured(slot, obj, False)
            return
        if not shooting:
            put(obj, 48, word(obj, 48) + 1)
        if ready:
            put(obj, 34, word(obj, 34) - 1)
            if not word(obj, 34):
                put(obj, 34, word(obj, 36))
                put(obj, 32, 31)
                put(obj, 0, 0x7654)
                right = word(self.r, 36) >= word(obj, 4)
                put(obj, 20, 0x33C6 if right else 0x33AE)
                put(obj, 22, 0x3402 if right else 0x33DE)
                return
        if shooting:
            put(obj, 32, word(obj, 32) + 1)
            if word(obj, 32) >= 128:
                put(obj, 32, 31)
                put(obj, 20, word(obj, 22) + 12)
                put(obj, 0, 0x7719)
                return
        else:
            put(obj, 32, word(obj, 32) - 1)
            if not word(obj, 32):
                if state == 0x7A54:
                    put(obj, 0, 0x76AC)
                else:
                    self.pace(obj)
                return
        if self.r[0x2FC4]:
            self.retire_armoured(slot, obj, False)

    def lob(self, obj):
        result = object_pool.allocate(self.r, 0xC000, 0x780E)
        if not result:
            return
        p = result[0]
        self.r[p + 6] = self.palette(44)
        put(self.r, p + 4, word(obj, 4))
        put(self.r, p + 8, word(obj, 8) + 16)
        rnd = self.random_word()
        put(self.r, p + 32, 640 + (rnd >> 8) + ((rnd & 1) << 8))
        speed = 192 + (self.random_word() >> 8)
        put(self.r, p + 48, -speed if word(obj, 22) == 0x33DE else speed)
        self.sound(0x5D)

    def arc(self, slot, obj):
        dx, dy = self.signed(obj, 48), self.signed(obj, 32)
        x = player.move(obj, 3, dx)
        y = player.move(obj, 7, dy)
        rising = word(obj, 0) == 0x780E
        if rising:
            art = 0x343A + 12 * sum(dy < t for t in (576, 384, 256))
        else:
            put(obj, 32, dy - 16)
            art = 0x346A + 12 * sum(dy - 16 >= t for t in (-576, -384, -256, -128))
        self.draw(obj, art + 6 * (dx >= 0))
        hit = self.solid(0, self.offsets(x, y)[0])
        if not hit:
            if bounds(x, y)[0]:
                self.remove(slot)
                return
            hit = resolve(obj, slot, self.r, self.edges(0x34A6), self.tick, simple=True)
        if hit:
            self.release(obj[6])
            put(obj, 0, 0xE7AE)
            self.sound(0x50)
            return
        if rising:
            put(obj, 32, max(0, dy - 16))
            if dy < 16:
                put(obj, 0, 0x7891)
                return
        if self.r[0x2FC4]:
            self.remove(slot)
