"""Paired Stage 1 missiles. A broad acquisition rectangle precedes physical contact."""

from struct import pack_into
from . import enemies, player
from .force import word, put
from .geometry import rectangle, bounds


class Missiles:
    def arm_missile(self, slot, obj):
        upper = slot == 0xA0
        if upper:
            put(obj, 4, 64)
            self.box(obj)
            if not (self.r[53] and self.r[58] and word(self.r, 0xC0) == 0x3364):
                return
            put(self.r, 0xC0, 0x336D)
            obj[23] = obj[55] = 1
        put(obj, 4, word(self.r, 36))
        put(obj, 8, word(self.r, 40) + (0 if upper else 2))
        obj[6] = self.palette(60)
        obj[22] = 48 + (self.random_word() & 63)
        obj[18], obj[19] = 4, 16
        put(obj, 20, 0)
        put(obj, 0, 0x33A1 if upper else 0x366D)
        if upper:
            self.sound(0x34)

    def park_missile(self, slot, obj):
        put(obj, 0, 0x3304 if slot == 0xA0 else 0x3364)
        self.release(obj[6])
        self.r[59] = 0

    def hit_missile(self, slot, obj):
        put(obj, 0, 0x360A if slot == 0xA0 else 0x38D4)
        self.release(obj[6])
        obj[6] = self.palette(1)
        put(obj, 16, 31)

    def missile_burst(self, slot, obj):
        self.scroll_object(obj)
        self.draw(obj, 0x1A28 + 6 * ((obj[16] >> 2) & 7))
        put(obj, 16, word(obj, 16) - 1)
        if not word(obj, 16):
            self.park_missile(slot, obj)

    def missile_wall(self, obj):
        x, y = word(obj, 4), word(obj, 8)
        fg, bg = self.offsets(x, y)
        if self.solid(0, fg):
            self.erase(fg)
            return True
        return self.solid(1, bg)

    def missile(self, slot, obj):
        upper = slot == 0xA0
        sign = 1 if upper else -1
        target = word(obj, 20)
        if not obj[23]:
            return self.hit_missile(slot, obj)
        tracking = word(obj, 0) in (0x3512, 0x37DC)
        if obj[19] >= 24 and target:
            put(obj, 0, 0x3512 if upper else 0x37DC)
            tracking = True
        homing = tracking and target
        if homing:
            index = enemies.aim(
                word(obj, 4),
                word(obj, 8),
                word(self.r, target + 4),
                word(self.r, target + 8),
            )
            player.move(obj, 3, self.signed(self.program, 0x11A98 + index))
            player.move(obj, 7, self.signed(self.program, 0x11A9A + index))
            desired = index // 4
        else:
            if obj[2] != 4:
                put(obj, 8, word(obj, 8) + sign * 3)
            else:
                obj[19] = (obj[19] + 1) & 255
                if obj[19] >= 36:
                    player.move(obj, 3, 24 * obj[19])
            wall = obj[19] >= 20 and self.blocked(word(obj, 4) + 32, word(obj, 8))
            obj[2] = desired = (0 if upper else 8) if wall else 4
            if self.missile_wall(obj):
                return self.hit_missile(slot, obj)
            if obj[22]:
                obj[22] -= 1
                if obj[22] < 16:
                    player.move(obj, 7, sign * 128)
        # Turn the drawing one step at a time. The exhaust uses the unmasked angle.
        turn = (desired - obj[18]) & 15
        if turn:
            obj[18] = (obj[18] + (1 if turn < 8 else -1)) & 255
        if homing or obj[19] >= 34:
            x, y = word(obj, 4), word(obj, 8)
            p = 0x1A58 + 4 * obj[18]
            put(obj, 4, x + self.table(p))
            put(obj, 8, y + self.table(p + 2))
            self.draw(obj, 0x1B50 + 6 * (self.tick & 7))
            put(obj, 4, x)
            put(obj, 8, y)
        if not homing and obj[19] < 36:
            player.move(obj, 7, sign * 144)
            player.move(obj, 3, 192)
        obj[18] &= 15
        self.draw(obj, 0x1AF0 + 6 * obj[18])
        x, y = word(obj, 4), word(obj, 8)
        outside = bounds(x, y)[0]
        if not homing and outside:
            return self.park_missile(slot, obj)
        paired = word(self.r, 0xC0 if upper else 0xA0) == (0x366D if upper else 0x33A1)
        search = (0x1A08 if upper else 0x1A10) if paired or homing else 0x1A18
        box = (
            rectangle(x, y, self.edges(search))
            if obj[19] >= 56
            else (496, 498, 496, 498)
        )
        pack_into("<4H", obj, 10, *box)
        self.box(obj, 0x1A20)
        if homing:
            if self.missile_wall(obj):
                self.hit_missile(slot, obj)
            elif outside:
                self.park_missile(slot, obj)
