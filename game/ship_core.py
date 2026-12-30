"""Extension, exposed core, barrage and collapse."""

from .force import word, put
from . import object_pool, player
from .heavy import elapsed
from .geometry import bounds
from .damage import resolve


class ShipCore:
    def ship_core(self, slot, o):
        """Only the open state keeps damage. Closed poses still absorb shots."""
        pc = word(o, 0) + 1024
        if pc == 0xE0C0:
            self.deck_init(o, 20, 57, 0xDCE6)
            put(o, 16, 1536)
            pc = 0xE0E6
        self.carry_deck(o)
        if pc == 0xE125:
            put(o, 4, word(o, 4) + word(o, 32))
        if pc == 0xE1F4:
            self.deck_draw(o, 0x81BE, 2)
            old = o[31]
            resolve(
                o, slot, self.r, self.edges(0x81D2), self.tick, lock=False, ship=False
            )
            if o[31] != old:
                o[61] = 6
            if o[31] >= o[47]:
                put(self.r, word(o, 62) + 62, 1)
                self.collapse_started = self.tick
                self.cave_remove(slot, o, 60, (83, 0x871C, 0xE7B6))
                self.deck_priority(0x9D02, 256)
                self.boss_part(
                    0xEF00,
                    0xDEC9,
                    ((4, word(o, 4)), (8, word(o, 8) + 4), (16, 0x80CE), (32, 320)),
                )
                return
        else:
            if pc in (0xE18A, 0xE344):
                t = word(o, 16) * (-1 if pc == 0xE18A else 1)
                art = 0x815E + 12 * ((t >> 3) & 7)
            else:
                art = 0x812E + 12 * ((self.tick >> 3) & 3)
            self.draw(o, art, 2)
            if pc != 0xE0E6:
                old = o[31]
                resolve(o, slot, self.r, self.edges(0x81CA), self.tick)
                o[31] = old
        powered = self.r[62] >= 2 or self.r[0x2F2D]
        if pc == 0xE395 and not self.tick & (3 if powered else 7):
            p = self.boss_part(
                0xC000, 0xE060, ((4, word(o, 4) - 10), (8, word(o, 8) + 16)), 2
            )
            if p:
                a = self.random_word()
                v = (a >> 8) + 128
                put(self.r, p + 48, -v if a & 32 else v)
                b = self.random_word()
                put(self.r, p + 32, 640 + (b >> 8) + ((b & 1) << 8))
                self.sound(93)
        if pc in (0xE0E6, 0xE395) and self.r[0x2FC4]:
            self.cave_remove(slot, o, 60)
            return
        if elapsed(o, 16):
            if pc in (0xE0E6, 0xE395, 0xE344):
                put(o, 0, 0xDD25)
                put(o, 32, -1 if pc == 0xE344 else 1)
                put(o, 16, 36)
            elif pc == 0xE125:
                put(o, 0, 0xDF95 if o[33] & 128 else 0xDD8A)
                put(o, 16, 63)
            elif pc == 0xE18A:
                put(o, 0, 0xDDF4)
                put(o, 16, 64 if powered else 128)
                o[61] = 0
            else:
                put(o, 0, 0xDF44)
                put(o, 16, 63)
        elif pc not in (0xE0E6, 0xE395) and (self.r[0x2FC4] or word(o, 4) < 320):
            self.cave_remove(slot, o, 60)

    def core_shrapnel(self, slot, o):
        """Gravity changes vertical speed by 1/16 pixel per tick."""
        player.move(o, 3, self.signed(o, 48))
        player.move(o, 7, self.signed(o, 32))
        rising = word(o, 0) == 0xE060
        if not rising:
            put(o, 32, word(o, 32) - 16)
        self.draw(o, 0x81DA + 6 * ((slot >> 6) & 3))
        x, y = word(o, 4), word(o, 8)
        if not self.blocked(x, y):
            if bounds(x, y)[0]:
                self.remove(slot)
                return
            if not resolve(o, slot, self.r, self.edges(0x81F2), self.tick, simple=True):
                if rising:
                    if word(o, 32) < 16:
                        put(o, 32, 0)
                        put(o, 0, 0xE0D9)
                        return
                    put(o, 32, word(o, 32) - 16)
                if self.r[0x2FC4]:
                    self.remove(slot)
                return
        self.release(o[6])
        self.sound(80)
        put(o, 0, 0xE7AE)

    def deck_collapse(self, slot, o):
        self.carry_deck(o)
        if not self.tick & 3:
            if not self.tick & 19:
                self.sound(82 + ((self.random_word() & 4) >> 2))
            p = word(o, 16)
            child = self.boss_part(
                0xF000,
                0xE7B6,
                ((4, word(o, 4) + self.table(p)), (8, word(o, 8) + self.table(p + 2))),
            )
            if child:
                if not self.random_word() & 6:
                    put(self.r, child, 0xE817)
                put(o, 16, 0x80CE if self.table(p + 4) == 0x8000 else p + 4)
        if self.r[0x2FC4] or elapsed(o, 32):
            object_pool.recycle(self.r, slot)
