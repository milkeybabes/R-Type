"""Bow laser, aimed guns, fan batteries and detachable mounts."""

from .force import word, put
from . import object_pool, player
from .heavy import elapsed
from .geometry import contact, bounds
from .damage import resolve
from .fleet_tables import gun_ready


class DeckGuns:
    def deck_round(self, o, ptr, x, y):
        self.boss_part(
            0x1000,
            0xE601,
            (
                (4, word(o, 4) + x),
                (8, word(o, 8) + y),
                (48, self.table(ptr)),
                (50, self.table(ptr + 2)),
                (32, 4),
            ),
            86,
        )

    def deck_gun(self, slot, o):
        """Small and medium aimed batteries share a clock. Fans use global phase."""
        pc = word(o, 0) + 1024
        medium = pc in (0xE529, 0xE557)
        fan = pc < 0xE100
        if pc in (0xE66A, 0xE677, 0xE529):
            put(o, 48, {0xE66A: 0x8258, 0xE677: 0x8278, 0xE529: 0x81FA}[pc])
            if not medium:
                put(o, 16, 0x8304 if pc == 0xE66A else 0x830C)
            self.deck_init(
                o,
                4 if medium else 2,
                58 if medium else 59,
                0xE157 if medium else 0xE2AA,
            )
            self.gun(o, 32 if medium else 16)
        if fan and pc != 0xDFB5:
            i = (pc - 0xDF63) // 13
            put(o, 48, 0x8006 + 24 * i)
            put(o, 50, 0x8066 + 24 * i)
            self.deck_init(o, 4, 58, 0xDBB5)
        self.carry_deck(o)
        base = word(o, 48)
        if fan:
            phase = (self.tick >> 4) & 3
            self.deck_draw(o, base + 6 * phase)
            if not self.tick & 15:
                p = word(o, 50)
                for i in ((1, 4) if phase == 1 else (phase,)):
                    self.deck_round(
                        o, p + 4 * i, self.table(p + 20), self.table(p + 22)
                    )
        else:
            angle = self.aim_at_ship(o)
            self.deck_draw(o, self.table(base + angle // 2))
            if gun_ready(o, angle, base != 0x8278):
                self.deck_round(
                    o,
                    word(o, 40) + angle,
                    0,
                    6 if medium else -5 if base == 0x8258 else 5,
                )
        if self.deck_hit(
            slot, o, 0x80C6 if fan else 0x8250 if medium else word(o, 16)
        ) or self.sinking(o):
            self.cave_remove(
                slot,
                o,
                60,
                (82, 0x8700 if fan else 0x86F0 if medium else 0x86EC, 0xE7BE),
            )
        elif self.r[0x2FC4] or word(o, 4) < (304 if medium else 288):
            self.cave_remove(slot, o, 60)

    def deck_laser(self, slot, o):
        """Bow laser, its three muzzle flashes and the falling assembly."""
        pc = word(o, 0) + 1024
        if pc == 0xD29F:
            return self.mount_burst(slot, o, 0x7958)
        if pc == 0xD2EA:
            if word(self.r, word(o, 48)) != 0xCC1B:
                self.remove(slot)
                return
            self.carry_deck(o)
            t = word(o, 32)
            if t >= 96:
                art = 0x79AC + 3 * (t & 12)
                self.draw(o, art, 2)
                self.draw(o, art + 48, 2)
            else:
                art = 0x7A24 if t & 4 else 0x7A0C
                self.draw(o, art, 2)
                self.draw(o, art + 12, 2)
                o[31] = 0
                o[47] = 128
                resolve(o, slot, self.r, self.edges(0x7A44), self.tick, lock=False)
            if self.r[0x2FC4] or elapsed(o, 32):
                self.remove(slot)
            return
        if pc in (0xD36C, 0xD37C, 0xD38C):
            self.draw(o, {0xD36C: 0x7982, 0xD37C: 0x798E, 0xD38C: 0x7988}[pc])
            self.remove(slot)
            return
        if pc == 0xD39C:
            self.cave_move(o, 32)
            put(o, 16, word(o, 16) + 1)
            self.draw(o, 0x7994 + 3 * (o[16] & 6))
            x, y = word(o, 4), word(o, 8)
            if not self.r[87] and contact(x, y, self.edges(0x7A4C), self.r, 86)[0]:
                self.r[87] = 1
            if (
                self.solid(0, self.offsets(x, y)[0])
                or bounds(x, y)[0]
                or self.r[0x2FC4]
            ):
                self.remove(slot)
            return
        if pc == 0xD1ED:
            put(o, 8, word(o, 8) + word(self.r, 0x2ED6))
            if word(o, 8) < 128:
                self.cave_remove(slot, o, 60)
                return
            put(o, 4, word(o, 4) - 1)
            if elapsed(o, 50):
                put(o, 50, 1)
                player.move(o, 7, -128)
            self.deck_draw(o, 0x7970, 3)
            if self.deck_hit(slot, o, 0x7A3C, False) or word(o, 8) < 176:
                self.break_mount(slot, o, True)
            elif self.r[0x2FC4]:
                self.cave_remove(slot, o, 60)
            return
        if pc == 0xCFEF:
            self.deck_init(o, 250 if self.r[0x2F2D] else 20, 47, 0xCC1B)
        self.carry_deck(o)
        self.deck_draw(o, 0x7970, 3)
        o[16] = (o[16] + 1) & 255
        x, y = word(o, 4), word(o, 8)
        if not o[16]:
            self.sound(90)
            self.boss_part(
                4096, 0xCEEA, ((4, x - 111), (8, y), (32, 112), (48, slot)), 49
            )
        for phase, dx, dy, vx, vy, flash in (
            (57, -26, 15, -768, 768, 0xCF6C),
            (50, -24, 0, -768, -768, 0xCF8C),
            (44, -26, 0, -1536, 0, 0xCF7C),
        ):
            if o[16] & 63 == phase and self.boss_part(
                0x8001, 0xCF9C, ((4, x + dx), (8, y + dy), (32, vx), (34, vy)), 49
            ):
                self.boss_part(0x8002, flash, ((4, x), (8, y)), 49)
        if self.deck_hit(slot, o, 0x7A3C) or self.sinking(o):
            self.unlink(slot)
            o[31] = 0
            o[47] = 10
            put(o, 0, 0xCDED)
            put(o, 50, 48)
            self.sound(91)
            self.sound(82)
        elif self.r[0x2FC4] or x < 272:
            self.cave_remove(slot, o, 60)

    def break_mount(self, slot, o, laser):
        self.cave_remove(slot, o, 60, (83, 0x8704 if laser else 0x86FC, 0xE7B6))
        self.boss_part(
            0xEF00,
            0xCE9F if laser else 0xD244,
            (
                (4, word(o, 4)),
                (8, word(o, 8) + 4),
                (16, 0x7958 if laser else 0x7A54),
                (32, 16 if laser else 20),
            ),
        )

    def mount_burst(self, slot, o, base):
        if not self.tick & 1:
            p = word(o, 16)
            if self.boss_part(
                0xF000,
                0xE7B6,
                ((4, word(o, 4) + self.table(p)), (8, word(o, 8) + self.table(p + 2))),
            ):
                put(o, 16, base if self.table(p + 4) == 0x8000 else p + 4)
        if self.r[0x2FC4] or elapsed(o, 32):
            object_pool.recycle(self.r, slot)

    def deck_mount(self, slot, o):
        """Small guns take offsets from a mounting that can detach and fall."""
        pc = word(o, 0) + 1024
        if pc == 0xD644:
            return self.mount_burst(slot, o, 0x7A54)
        if pc == 0xD68F:
            parent = word(o, 34)
            put(o, 4, word(self.r, parent + 4) + word(o, 56))
            put(o, 8, word(self.r, parent + 8) + word(o, 58))
            angle = self.aim_at_ship(o)
            self.deck_draw(o, self.table(0x7A94 + angle // 2))
            if gun_ready(o, angle, False):
                p = word(o, 40) + angle
                self.boss_part(
                    0xA000,
                    0xE601,
                    (
                        (4, word(o, 4)),
                        (8, word(o, 8) + 5),
                        (48, self.table(p)),
                        (50, self.table(p + 2)),
                        (32, 8),
                    ),
                    86,
                )
            hit = self.deck_hit(slot, o, 0x7AEA)
            if not hit and (word(o, 4) < 288 or self.r[0x2FC4]):
                self.cave_remove(slot, o, 60)
            elif hit or word(self.r, parent) == 0xE7D4:
                self.unlink(slot)
                self.release(o[6])
                self.release(o[60])
                self.sound(82)
                put(o, 0, 0xE7BE)
            return
        if pc in (0xD3E9, 0xD495):
            pair = pc == 0xD3E9
            for dx in ((16, -16) if pair else (8,)):
                p = self.boss_part(
                    0xE800, 0xD28F, ((48, 0x7A94), (34, slot), (56, dx), (58, -32))
                )
                if not p:
                    break
                child = memoryview(self.r)[p : p + 64]
                self.deck_init(child, 2, 59, 0xD28F)
                self.gun(child, 16)
            self.deck_init(o, 20 if pair else 14, 47, 0xD0FF)
            put(o, 16, 0x7A78 if pair else 0x7A6C)
            put(o, 18, 0x7A8C if pair else 0x7A84)
        falling = pc == 0xD588
        if falling:
            self.scroll_object(o)
            if word(o, 8) < 128:
                self.cave_remove(slot, o, 60)
                return
            if not self.solid(0, self.offsets(word(o, 4), word(o, 8) - 16)[0]):
                player.move(o, 7, -128)
        else:
            self.carry_deck(o)
        self.deck_draw(o, word(o, 16), 2)
        hit = self.deck_hit(slot, o, word(o, 18), False)
        if falling and (hit or word(o, 4) < 352):
            self.break_mount(slot, o, False)
        elif not falling and (hit or self.sinking(o)):
            put(o, 0, 0xD188)
            self.sound(82)
            o[31] = 0
            o[47] = 10
        elif self.r[0x2FC4] or word(o, 4) < 272:
            self.cave_remove(slot, o, 60)
