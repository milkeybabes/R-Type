"""Organic cavern. Event arguments select data, callbacks own the clocks."""

from .cave_tables import cave_profile, swarm_clock
from .force import word, put
from . import player, object_pool, enemies
from .damage import resolve
from .geometry import bounds
from .heavy import elapsed
from .cave_worm import CaveWorm
from .cave_heart import CaveHeart


def inc(o, k):
    put(o, k, word(o, k) + 1)
    return word(o, k)


class Cavern(CaveWorm, CaveHeart):
    def cave_routes(self):
        for fn, pcs in [
            (self.heart, (0xA690, 0xA734, 0xA6B0, 0xA775, 0xA7B3, 0xA923)),
            (self.tissue, (0xA9EB, 0xAA38)),
            (self.heart_debris, (0xAAA5,)),
            (self.worm_train, (0x95CC,)),
            (
                self.worm_link,
                (
                    0x9646,
                    0x965B,
                    0x96C3,
                    0x96D8,
                    0x973C,
                    0x9755,
                    0x9825,
                    0x9877,
                    0x988C,
                    0x98E1,
                    0x98F6,
                ),
            ),
            (self.worm_shot, (0x99F1,)),
            (self.blooming, (0x81BB, 0x8218, 0x8280, 0x82EB, 0x8349, 0x83AD)),
            (self.cave_seed, (0x9185, 0x91C6, 0x9215)),
            (self.ambush, (0x73D0, 0x7448, 0x7506)),
            (self.swarm_timer, (0x8B98,)),
            (self.swimmer, (0x8C61, 0x8D3E)),
            (self.explosion, (0xEBA6, 0xEBBE, 0xEC17, 0xEC2D)),
        ]:
            self.routes.update(dict.fromkeys(pcs, fn))

    def cave_event(self, slot, handler, cmd):
        if handler == 0xF41B:
            self.change_stage(cmd & 31)
        elif handler == 0x7389:
            fields = zip(
                (8, 48, 50, 56, 58, 32, 54, 52), cave_profile(self.program, cmd)
            )
            p = self.boss_part(
                0x8010, 0x6FD0, [(4, 720), (30, 0), (34, 0), *fields], 39
            )
            if p:
                self.r[p + 47] = 10
                self.r[p + 60] = 0
                self.r[p + 62] = self.palette(85)
        elif handler == 0x8B5D:
            self.boss_part(
                0x8000,
                0x8798,
                (
                    (32, 0x3AFE),
                    (4, 704),
                    (8, 288),
                    (36, 64),
                    (38, 4),
                    (42, 304),
                    (44, 4),
                    (46, 64),
                    (40, 1536),
                ),
            )
        elif handler == 0x8168:
            base = 0x37DE + 4 * (cmd & 1)
            p = self.boss_part(
                0xA000,
                0x7DBB,
                ((8, self.table(base)), (40, self.table(base + 2)), (4, 720)),
            )
            if p:
                self.r[p + 31] = 0
                self.r[p + 47] = 40
                put(self.r, p + 22, self.random_word() + self.tick)
                self.r[p + 6] = self.palette(41)
                self.r[p + 60] = self.palette(85)
                # $81B6 writes via BP (the event reader), not SI (the new bud).
                self.r[slot + 61] = 0
        elif handler == 0x955B:
            self.start_worm(slot, cmd)
        elif handler == 0xA62E:
            self.start_heart()

    def cave_move(self, o, k):
        player.move(o, 3, self.signed(o, k))
        player.move(o, 7, self.signed(o, k + 2))

    def cave_remove(self, slot, o, extra=None, kill=None):
        self.unlink(slot)
        self.release(o[6])
        if extra:
            self.release(o[extra])
        if kill:
            sound, points, state = kill
            self.sound(sound)
            self.points(points, 0)
            put(o, 0, state)
        else:
            object_pool.recycle(self.r, slot)

    def cave_damage(self, slot, o, table):
        old = o[31]
        resolve(o, slot, self.r, self.edges(table), self.tick)
        if old != o[31]:
            self.sound(87)
            return True
        return False

    def ambush(self, slot, o):
        """Wait for an angle or a timer, then select speed by foreground character."""
        self.scroll_object(o)
        state = word(o, 0)
        flash = None
        if state == 0x6FD0:
            aimed = word(o, 52) & 32768
            if self.aim_at_ship(o) == word(o, 54) if aimed else elapsed(o, 52):
                put(o, 0, 0x7048)
                return
            frame = 2 if aimed or word(o, 52) & 63 else 4
        elif state == 0x7106:
            if elapsed(o, 40):
                o[30] = o[31]
                put(o, 0, word(o, 42))
                return
            frame = (inc(o, 34) & 60) >> 1
            if not o[40] & 3:
                flash = o[62]
        elif self.code(0, self.offsets(word(o, 4), word(o, 8))[0]) == 0xFA0:
            o[60] = 0
            self.cave_move(o, 48)
            frame = 4
        else:
            if not o[60]:
                self.sound(95)
                o[60] = 32
            else:
                o[60] -= 1
            self.cave_move(o, 56)
            frame = (inc(o, 34) & 60) >> 1
        self.draw(o, self.table(word(o, 32) + frame), 2, palette=flash)
        self.cave_damage(slot, o, 0x31EE)
        if o[31] >= o[47]:
            self.cave_remove(slot, o, 62, (83, 0x86F8, 0xE817))
        elif state != 0x7106 and o[31] != o[30]:
            put(o, 40, 23)
            put(o, 42, state)
            put(o, 0, 0x7106)
        elif self.r[0x2FC4] or (state != 0x7106 and bounds(word(o, 4), word(o, 8))[0]):
            self.cave_remove(slot, o, 62)

    def swarm_timer(self, slot, o):
        if elapsed(o, 40):
            object_pool.recycle(self.r, slot)
            return
        swarm_clock(self.program, o, self.r[0x2F2E])
        if elapsed(o, 46):
            p = self.boss_part(0xA000, 0x8861)
            if p:
                put(self.r, p + 4, word(o, 4))
                put(self.r, p + 8, word(o, 8) - 32 + (self.random_word() & 63))
                put(self.r, p + 30, 0)
                self.r[p + 6] = self.palette(45)
                put(self.r, p + 48, slot)
                delay = 0
                if elapsed(o, 44):
                    put(o, 44, word(o, 38))
                    delay = self.random_word() & 255
                put(self.r, p + 54, delay)
            put(o, 46, word(o, 36))
        if self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)

    def swimmer(self, slot, o):
        """Random steering and an independent byte-sized bob precede breakaway."""
        self.scroll_object(o)
        d = 2 * self.r[0x2F2E]
        swimming = word(o, 0) == 0x8861
        if swimming:
            player.move(o, 3, self.signed(self.program, 0x13B2A + d))
            target = word(self.r, word(o, 48) + 42) - 32 + (self.random_word() & 63)
            player.move(o, 7, -16 if word(o, 8) >= target else 16)
            o[40] = (o[40] + 1) & 255
            player.move(o, 7, -64 if o[40] & 64 else 64)
            art = 0x3BB2
        else:
            self.cave_move(o, 34)
            art = word(o, 38)
        self.draw(o, art + 6 * ((inc(o, 32) >> 2) & 3))
        if resolve(o, slot, self.r, self.edges(0x3C12), self.tick, simple=True):
            self.cave_remove(slot, o, kill=(84, 0x86E8, 0xE7A6))
        elif swimming and word(o, 54) and elapsed(o, 54):
            angle = self.aim_at_ship(o)
            ptr = self.table(0x3B22 + d) + angle
            put(o, 34, self.table(ptr))
            put(o, 36, self.table(ptr + 2))
            put(o, 38, self.table(0x3B32 + angle // 2))
            put(o, 0, 0x893E)
        elif self.r[0x2FC4] or bounds(word(o, 4), word(o, 8))[0]:
            self.cave_remove(slot, o)

    def cave_flash(self, o, art, count):
        flash = None
        if o[61]:
            o[61] -= 1
            if not o[61] & 3:
                flash = o[60]
        self.draw(o, art, count, palette=flash)

    def blooming(self, slot, o):
        """One drawing sequence serves floor and ceiling, forwards and backwards."""
        self.scroll_object(o)
        state = word(o, 0)
        side = word(o, 40)
        timer = word(o, 38)
        if state == 0x7E18:
            put(o, 8, word(o, 8) + 4 * side - 2)
        phase = {0x7E80: (-timer >> 4) & 3, 0x7EEB: 3, 0x7F49: (timer >> 4) & 3}.get(
            state, 0
        )
        self.cave_flash(o, 0x37E6 + 12 * side + 24 * phase, 2)
        if self.cave_damage(slot, o, 0x3846 + 8 * side):
            o[61] = 16
        if o[31] >= o[47]:
            self.cave_remove(slot, o, 60, (82, 0x8700, 0xE817))
            return
        if self.r[0x2FC4] or (state == 0x7FAD and word(o, 4) < 304):
            self.cave_remove(slot, o, 60)
            return
        if state == 0x7FAD:
            return
        if state == 0x7EEB and (
            timer in (192, 128) or (timer == 64 and self.r[0x2F2E])
        ):
            path = ((0xA470, 0xA45A, 0xA434), (0xA4CE, 0xA4B8, 0xA484))[side][
                timer // 64 - 1
            ]
            self.sound(93)
            p = self.boss_part(
                0x3000,
                0x8D85,
                ((18, path), (20, self.table(path)), (4, word(o, 4)), (8, word(o, 8))),
                62,
            )
            if p:
                self.r[p + 23] = 3
                self.r[p + 60] = self.palette(85)
                self.r[p + 61] = 0
        if word(o, 4) < 624 if state == 0x7DBB else elapsed(o, 38):
            nxt, duration = {
                0x7DBB: (0x7E18, 8),
                0x7E18: (0x7E80, 63),
                0x7E80: (0x7EEB, 192),
                0x7EEB: (0x7F49, 63),
                0x7F49: (0x7FAD, 0),
            }[state]
            put(o, 0, nxt)
            put(o, 38, duration)

    def cave_seed(self, slot, o):
        """Follow a packed path, hatch, then choose fixed targets or the ship."""
        state = word(o, 0)
        if state == 0x8D85:
            if not enemies.path_step(self.program, o):
                self.scroll_object(o)
                self.draw(o, 0x3F26 + 6 * (((self.tick + word(o, 22)) >> 2) & 3))
                if self.r[0x2FC4]:
                    self.cave_remove(slot, o, 60)
                    return
                if not resolve(
                    o, slot, self.r, self.edges(0x3F6E), self.tick, simple=True
                ):
                    return
            put(o, 0, 0x8DC6)
            put(o, 38, 31)
        elif state == 0x8DC6:
            self.draw(o, 0x3F3E + 6 * ((o[38] >> 3) & 3))
            resolve(o, slot, self.r, self.edges(0x3F6E), self.tick, simple=True)
            if self.r[0x2FC4]:
                self.cave_remove(slot, o, 60)
            elif elapsed(o, 38):
                o[31] = 0
                o[47] = 70 if self.r[0x2F2D] else 4
                put(o, 36, 0)
                put(o, 38, 1)
                put(o, 0, 0x8E15)
        else:
            if elapsed(o, 38):
                put(o, 56, 0)
                if word(o, 36):
                    target = self.r
                    ptr = 36
                    put(o, 36, 0)
                else:
                    i = self.random_word() & 15
                    target = self.program
                    ptr = 0x13EE6 + 4 * i
                    if i < 4:
                        put(o, 36, 1)
                for k in (0, 2):
                    put(
                        o,
                        48 + k,
                        2
                        * (
                            word(target, ptr + (2 * k if target is self.r else k))
                            - word(o, 4 + 2 * k)
                        ),
                    )
                put(o, 38, 128)
            self.cave_move(o, 48)
            self.cave_flash(
                o,
                0x3F56
                + 6 * (0 if word(o, 56) else ((self.tick + word(o, 22)) >> 3) & 3),
                1,
            )
            if self.cave_damage(slot, o, 0x3F6E):
                o[61] = 12
                y = word(o, 8) - 176
                put(o, 48, 0)
                put(o, 50, -768 if y >= 0 else 0)
                put(o, 38, max(y, 0) // 2 + 1)
                if y >= 0:
                    put(o, 56, 1)
            if o[31] >= o[47]:
                self.cave_remove(slot, o, 60, (82, 0x86F8, 0xE7BE))
            elif self.r[0x2FC4]:
                self.cave_remove(slot, o, 60)
