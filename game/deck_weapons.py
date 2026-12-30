"""Broadside battery, hatches and heavy shells."""

from .force import word, put
from . import player
from .heavy import elapsed
from .geometry import bounds
from .damage import resolve


class DeckWeapons:
    def deck_battery(self, slot, o):
        """Track vertical alignment for 64 ticks before releasing the pair."""
        pc = word(o, 0) + 1024
        if pc in (0xEAAB, 0xEAC0):
            if pc == 0xEAAB:
                o[6] = self.palette(2)
                put(o, 0, 0xE6C0)
                o[31] = o[47] = 0
            player.move(o, 3, self.signed(o, 48))
            self.draw(o, 0x84CE + 6 * (self.tick & 6), 2)
            self.ship_contact(o, 0x84FE, 255)
            if self.r[0x2FC4] or bounds(word(o, 4), word(o, 8))[0]:
                self.remove(slot)
            return
        if pc == 0xD79E:
            self.deck_init(o, 20, 48, 0xD3C9)
            put(o, 16, 1056)
            put(o, 32, 0)
            pc = 0xD7C9
        if pc == 0xD7C9:
            self.carry_deck(o)
        elif pc == 0xD8CD:
            player.move(o, 7, -128)
        else:
            put(o, 4, word(o, 4) - 1)
        flash = o[60] if o[61] and self.tick & 1 else None
        if o[61]:
            o[61] -= 1
        self.draw(o, 0x7B28, 3, palette=flash)
        self.draw(o, 0x7B3A, 2, palette=flash)
        hit = self.deck_hit(slot, o, 0x7B46, False)
        x, y = word(o, 4), word(o, 8)
        if pc == 0xD7C9:
            if hit or elapsed(o, 16) or self.sinking(o):
                o[31] = 0
                o[47] = 20
                put(o, 16, 96)
                put(o, 0, 0xD4CD)
                self.sound(82)
                return
            if word(self.r, 40) - 16 < y <= word(self.r, 40) + 32:
                put(o, 32, (word(o, 32) + 1) & 63)
                if not word(o, 32) and self.boss_part(
                    0x4000, 0xE6AB, ((4, x - 48), (8, y - 4), (48, -768))
                ):
                    self.sound(89)
                    self.boss_part(
                        0x4000, 0xE6AB, ((4, x - 60), (8, y - 16), (48, -768))
                    )
            else:
                put(o, 32, 0)
        elif pc == 0xD8CD and (hit or elapsed(o, 16)):
            put(o, 0, 0xD518)
            self.deck_battery(slot, o)
            return
        elif pc == 0xD918 and hit:
            self.cave_remove(slot, o, 60, (83, 0x8704, 0xE7BE))
            p = 0x7AF2
            while self.table(p) != 0x8000 and self.boss_part(
                0xF000, 0xE7B6, ((4, x + self.table(p)), (8, y + self.table(p + 2)))
            ):
                p += 4
            return
        if self.r[0x2FC4] or (pc != 0xD7C9 and x < 288):
            self.cave_remove(slot, o, 60)

    def hatch_effect(self, slot, o, frame):
        return self.boss_part(
            0x7000 if frame != 12 else 0xC000,
            0xDAC8,
            (
                (4, word(o, 4)),
                (8, word(o, 8)),
                (32, frame),
                (48, slot),
                (50, word(o, 0)),
            ),
        )

    def deck_hatch(self, slot, o):
        """The ship clock selects a hatch pose. The top bit triggers an effect."""
        pc = word(o, 0) + 1024
        if pc in (0xDEC8, 0xDF02):
            if pc == 0xDEC8:
                p = 0x7ED2 + 2 * (o[32] & 12)
                put(o, 4, word(o, 4) + self.table(p))
                put(o, 8, word(o, 8) + self.table(p + 2))
                put(o, 18, self.table(p + 4))
                put(o, 20, self.table(p + 6))
                o[6] = self.palette(49)
                put(o, 16, 5)
                put(o, 0, 0xDB02)
            if word(self.r, word(o, 48)) != word(o, 50):
                self.remove(slot)
                return
            self.carry_deck(o)
            if elapsed(o, 16):
                put(o, 16, 5)
                put(o, 18, word(o, 18) + 2)
                if not self.table(word(o, 18)):
                    self.remove(slot)
                    return
            art = self.table(word(o, 18))
            self.draw(o, art)
            self.draw(o, art + 6)
            if word(o, 32) != 12:
                self.ship_contact(o, word(o, 20))
            return
        if pc < 0xDD0E:
            i = (pc - 0xDCB7) // 13
            put(o, 34, 0xC9A0 + 12 * i)
            put(o, 36, (28, 52, 36, 36)[i])
            put(o, 48, 0x7E56)
            self.deck_init(o, 18, 53, 0xD90E)
        self.carry_deck(o)
        x, y = word(o, 4), word(o, 8)
        if pc == 0xDE49:
            self.draw(o, 0x7EC4)
            if not (self.tick + word(o, 52)) & 127:
                self.hatch_effect(slot, o, 12)
            if self.r[0x2FC4] or x < 288:
                self.cave_remove(slot, o, 60)
                return
            put(o, 31, 0)
            put(o, 47, 10)
            resolve(o, slot, self.r, self.edges(0x7ECA), self.tick)
            if o[31] >= 10 or word(o, 38):
                put(o, 0, 0xE7BE)
                self.release(o[6])
                self.unlink(slot)
            return
        # $DD1C can inherit a stale frame. BX wraps inside the 64 KiB data bank.
        self.deck_draw(o, self.table((0x7E9A + word(o, 32)) & 0xFFFF))
        if self.deck_hit(slot, o, 0x7ECA) or self.sinking(o):
            self.points(0x86FC, 0)
            self.sound(82)
            self.unlink(slot)
            self.boss_part(0xE000, 0xE7BE, ((4, x), (8, y)))
            put(o, 52, (self.random_word() & 15) | 3)
            put(o, 0, 0xDA49)
            if self.boss_part(
                0x5000,
                word(o, 34),
                ((4, x - 12), (8, y + word(o, 36)), (32, slot), (62, word(o, 62))),
            ):
                put(o, 38, 0)
            return
        ptr = word(o, 48)
        if word(self.r, word(o, 62) + 50) >= self.table(ptr):
            frame = self.table(ptr + 2)
            put(o, 32, frame & 255)
            if frame & 32768:
                self.sound(97)
                p = self.hatch_effect(slot, o, frame & 255)
                if p:
                    put(self.r, p + 16, (self.random_word() & 7) | 4)
            put(o, 48, ptr + 4)
        if self.r[0x2FC4] or x < 288:
            self.cave_remove(slot, o, 60)

    def deck_heavy(self, slot, o):
        """Roll a starting phase and allow one shot per 128 updates."""
        pc = word(o, 0) + 1024
        if pc >= 0xDB89:
            return self.deck_shell(slot, o, pc)
        if pc < 0xDA08:
            i = (pc - 0xD996) // 13
            put(o, 48, (0x7B4E, 0x7B6E, 0x7B8E, 0x7BAE, 0x7B8E, 0x7BCE)[i])
            put(o, 50, 0x7C30 + 32 * i)
            self.deck_init(o, 14, 52, 0xD608)
            put(o, 52, self.random_word())
        self.carry_deck(o)
        angle = self.aim_at_ship(o) // 2
        art = self.table(word(o, 48) + angle)
        if pc == 0xDB1D:
            if not self.r[0x2F2D] and word(self.r, word(o, 62) + 50) < 0x1C30:
                put(o, 54, 256)
            if elapsed(o, 54):
                o[31] = 0
                o[47] = 14
                put(o, 0, 0xD608)
                return
            if word(o, 54) < 32 and self.tick & 1:
                self.draw(o, art)
            if self.sinking(o) or word(o, 4) < 288 or self.r[0x2FC4]:
                self.cave_remove(slot, o, 60)
            return
        self.deck_draw(o, art)
        put(o, 52, (word(o, 52) + 1) & 127)
        if not word(o, 52):
            p = self.table(word(o, 50) + angle)
            if p and self.boss_part(
                0x6000,
                0xD7B9,
                (
                    (4, word(o, 4)),
                    (8, word(o, 8)),
                    (48, self.table(p)),
                    (50, self.table(p + 2)),
                    (52, self.table(p + 4)),
                ),
                1,
            ):
                self.sound(93)
        if self.deck_hit(slot, o, 0x7E46) or self.sinking(o):
            self.unlink(slot)
            self.points(0x86F4, 0)
            self.sound(82)
            self.boss_part(0xF000, 0xE7BE, ((4, word(o, 4)), (8, word(o, 8))))
            o[61] = 0
            put(o, 54, 256)
            put(o, 0, 0xD71D)
            if not self.sinking(o):
                return
        if self.sinking(o) or word(o, 4) < 288 or self.r[0x2FC4]:
            self.cave_remove(slot, o, 60)

    def deck_shell(self, slot, o, pc):
        if pc in (0xDB89, 0xDC92):
            if pc == 0xDB89:
                self.carry_deck(o)
            self.draw(o, (0x7DB6 if pc == 0xDB89 else word(o, 16)) + 3 * (o[32] & 14))
            if elapsed(o, 32):
                self.remove(slot)
            elif pc == 0xDC92:
                self.ship_contact(o, 0x7E4E)
            return
        if pc == 0xDBB9:
            put(o, 0, 0xD807)
            put(o, 32, 12)
            self.boss_part(
                0x4000,
                0xD789,
                (
                    (4, word(o, 4) + (self.signed(o, 48) >> 4)),
                    (8, word(o, 8) + (self.signed(o, 50) >> 4)),
                    (32, 15),
                ),
                1,
            )
        self.cave_move(o, 48)
        if word(o, 32):
            elapsed(o, 32)
            self.carry_deck(o)
        else:
            self.draw(o, word(o, 52) + (6 if self.tick & 4 else 0))
        x, y = word(o, 4), word(o, 8)
        if self.blocked(x, y):
            put(o, 16, 0x7DE6 if o[51] & 128 else 0x7E16)
            put(o, 8, (y & 65528) + 8)
            put(o, 32, 15)
            put(o, 0, 0xD892)
            return
        self.ship_contact(o, 0x7E4E)
        if bounds(x, y)[0] or self.r[0x2FC4]:
            self.remove(slot)
