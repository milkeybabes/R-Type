"""Stage 5. The head and all followers own separate path cursors."""

from .force import word, put
from . import player, object_pool, enemies
from .heavy import elapsed
from .snake_tables import snake_spec, pace, follow_link, seek
from .geometry import bounds
from .damage import resolve
from .orb_cloud import OrbCloud


class Snakes(OrbCloud):
    def snake_routes(self):
        self.routes.update(
            {
                0x7D35: self.release_segment,
                0x75C7: self.steering_hunter,
                0x612D: self.broadside,
                0x89B0: self.broadside,
            }
        )
        self.routes.update(
            dict.fromkeys(
                (
                    0x7D9C,
                    0x7DC1,
                    0x7E1E,
                    0x7E3F,
                    0x7ED9,
                    0x7EFA,
                    0x7FBB,
                    0x7FFC,
                    0x80D3,
                ),
                self.snake_segment,
            )
        )
        self.cloud_routes()

    def snake_event(self, handler, cmd):
        if handler == 0x7CF8:
            x, y, priority, path, schedule = snake_spec(self.program, cmd)
            self.boss_part(
                priority,
                0x7935,
                ((4, x), (8, y), (18, path), (48, schedule), (50, 1), (52, priority)),
            )
            return
        if handler == 0xB5D8:
            if self.boss_part(0x7D00, 0xB1FA):
                self.sound(25)
                self.r[0x2EEC:0x2EF0] = bytes(4)
                self.r[0x2EF4:0x2EF8] = bytes([96, 0, 0, 0])
            return
        rank = self.r[0x2F2E]
        lane = cmd & 15
        if handler == 0x7582:
            pos = 0x8DD0 + 4 * lane
            p = self.boss_part(
                0x8020,
                0x71C7,
                (
                    (4, self.table(pos)),
                    (8, self.table(pos + 2)),
                    (16, 1),
                    (18, self.table(0x31F6 + rank * 2)),
                    (32, 640),
                ),
                68,
            )
            if p:
                self.gun(memoryview(self.r)[p : p + 64], cmd)
                self.r[p + 22] = self.program[0x131FE + lane]
            return
        large = handler == 0x8961
        pos = (0x941C if large else 0x8DB0) + 2 * lane
        table = (0x39B4 if large else 0x298A) + 4 * rank
        period = self.table(table + 2)
        p = self.boss_part(
            0x8020,
            0x85B0 if large else 0x5D2D,
            (
                (4, 712),
                (8, self.table(pos)),
                (48, period),
                (50, self.table(table)),
                (52, period),
            ),
        )
        if not p:
            return
        if large:
            self.r[p + 31] = self.r[p + 63] = 0
            self.r[p + 47] = 30
            put(self.r, p + 54, 0)
            self.r[p + 62] = self.palette(85)
            self.r[p + 6] = self.palette(25)
        else:
            put(self.r, p + 18, 48 + (self.random_word() & 31))
            self.r[p + 6] = self.palette(14)

    def release_segment(self, slot, o):
        if not self.r[0x2FC4]:
            if not elapsed(o, 50):
                return
            cursor = word(o, 48)
            priority = word(o, 52)
            put(o, 52, priority - 1)
            p = self.boss_part(priority, self.table(cursor))
            if p:
                for k in (60, 4, 8, 18):
                    put(self.r, p + k, word(o, k))
                put(o, 60, p)
                put(self.r, p + 20, self.table(word(o, 18)))
                self.r[p + 23] = 2
                for k in (30, 32, 36):
                    put(self.r, p + k, 0)
            # Even an exhausted pool consumes this entry.
            delay = self.table(cursor + 2)
            put(o, 50, delay)
            if delay:
                put(o, 48, cursor + 4)
                return
        object_pool.recycle(self.r, slot)

    def snake_segment(self, slot, o):
        pc = word(o, 0) + 1024
        head = pc in (0x7D9C, 0x7DC1)
        tail = pc in (0x7ED9, 0x7EFA, 0x7FBB)
        if pc in (0x7D9C, 0x7E1E, 0x7ED9):
            o[6] = self.palette(37 if head or tail else 38)
            o[62] = self.palette(85)
            o[63] = o[31] = 0
            o[47] = 14 if head else 6
            if head:
                o[30] = 0
            pc = 0x7DC1 if head else 0x7EFA if tail else 0x7E3F
            put(o, 0, pc - 1024)
        if self.r[0x2FC4]:
            self.cave_remove(slot, o, 62)
            return
        art = 0x3526 if head else 0x371E if tail else 0x3676
        if pc == 0x80D3:
            self.cave_move(o, 56)
            put(o, 22, word(o, 22) + 1)
            source = word(o, 48) + 3 * (word(o, 22) & 30)
        else:
            if pc in (0x7E3F, 0x7EFA):
                p = word(o, 60)
                resume = follow_link(
                    self.program, o, memoryview(self.r)[p : p + 64], tail
                )
                if resume in (0x809E, 0x80A6):
                    put(o, 48, art)
                    k = 0x8FD0 + 4 * (o[24] & 15)
                    put(o, 56, self.table(k))
                    put(o, 58, self.table(k + 2))
                    put(o, 22, self.random_word())
                    put(o, 0, 0x7CD3)
                    return
                if resume is not None:
                    return
            if enemies.path_step(self.program, o):
                self.cave_remove(slot, o, 62)
                return
            if head:
                pace(o)
            source = art + (12 if head else 6) * o[22]
        flash = None
        if o[63]:
            o[63] -= 1
            if not o[63] & 3:
                flash = o[62]
        self.draw(o, source, 2 if head else 1, palette=flash)
        if pc == 0x80D3 and bounds(word(o, 4), word(o, 8))[0]:
            self.cave_remove(slot, o, 62)
            return
        if pc != 0x7E3F or (self.tick ^ o[24]) & 1:
            old = o[31]
            resolve(
                o,
                slot,
                self.r,
                self.edges(0x37C6 if head else 0x37D6 if tail else 0x37CE),
                self.tick,
            )
            if old != o[31]:
                o[63] = 12
                self.sound(87)
        if o[31] >= o[47]:
            o[30] = 1 if head else 2
            self.cave_remove(
                slot, o, 62, (83 if head else 81, 0x8704 if head else 0x86F0, 0xE7BE)
            )

    def steering_hunter(self, slot, o):
        if word(o, 32):
            elapsed(o, 32)
            if elapsed(o, 16):
                o[22] = seek(o[22], self.aim_at_ship(o) >> 2)
                k = self.table(0x320E + 2 * self.r[0x2F2E]) + 4 * o[22]
                put(o, 48, self.table(k))
                put(o, 50, self.table(k + 2))
                put(o, 16, word(o, 18))
        self.cave_move(o, 48)
        self.draw(o, 0x3216 + 6 * o[22])
        self.enemy_fire(o)
        if resolve(o, slot, self.r, self.edges(0x3276), self.tick, simple=True):
            self.cave_remove(slot, o, kill=(80, 0x86F0, 0xE7BE))
        elif self.r[0x2FC4] or bounds(word(o, 4), word(o, 8))[0]:
            self.cave_remove(slot, o)

    def broadside(self, slot, o):
        large = word(o, 0) == 0x85B0
        x = player.move(o, 3, -256 if large else -512)
        phase = self.tick + word(o, 32)
        if large:
            flash = o[62] if o[63] and not self.tick & 3 else None
            if o[63]:
                o[63] -= 1
            self.draw(o, 0x39CE + 3 * (phase & 112) // 4, 2, palette=flash)
        else:
            self.draw(o, 0x299A + 3 * (phase & 28) // 2)
        if elapsed(o, 52):
            put(o, 52, word(o, 48))
            p = self.boss_part(
                0x6000,
                0xE6AB,
                ((4, x - 16 if large else x), (8, word(o, 8)), (48, word(o, 50))),
            )
            if p:
                if large:
                    i = word(o, 54)
                    put(self.r, p + 8, word(o, 8) + self.table(0x39C4 + i))
                    put(o, 54, (i + 2) % 10)
                self.sound(89)
        if not self.tick & 1:
            if large:
                old = o[31]
                resolve(o, slot, self.r, self.edges(0x3A2E), self.tick)
                if old != o[31]:
                    self.sound(86)
                    o[63] = 7
                    if o[31] >= 30:
                        self.cave_remove(slot, o, 62, (83, 0x8704, 0xE817))
                        return
            elif resolve(o, slot, self.r, self.edges(0x29CA), self.tick, simple=True):
                self.cave_remove(slot, o, kill=(80, 0x86F4, 0xE7BE))
                return
        if x < 320 or self.r[0x2FC4]:
            self.cave_remove(slot, o, 62 if large else None)
