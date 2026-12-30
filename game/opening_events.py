"""Stage 1 early enemy spawns and the two independent formation timers."""

from . import enemies, object_pool
from .force import put, word


class OpeningEvents:
    def random_word(self):
        a, b, c = self.r[0x2F28:0x2F2B]
        self.r[0x2F28:0x2F2B] = bytes([(b + c) & 255, a, b])
        return (c << 8) | ((b + c) & 255)

    def gun(self, obj, command):
        p = 0x8E10 + 6 * ((command >> 4) & 15) + 96 * self.r[0x2F2E]
        first = self.table(p)
        put(obj, 42, first)
        put(obj, 44, self.table(p + 2))
        put(obj, 40, self.table(p + 4))
        put(obj, 38, (self.random_word() << 2) & (first - 1))

    def event(self, slot, obj):
        ptr = word(self.r, 0x2EFE)
        due = enemies.event(self.program, ptr, word(self.r, 0x2F4B))
        if due is None:
            return
        cmd, index = due
        handler = self.table(0xB92D + index) + 0x400
        if handler in (0x9A60, 0xC4A9, 0xFF10, 0xF2AB, 0xF20B) and getattr(
            self, "independent", False
        ):
            put(self.r, 0x2EFE, ptr + 4)
            self.bydo_event(handler, cmd)
            return
        if handler in (0x9012, 0x729B, 0x8869, 0xBBFB) and getattr(
            self, "independent", False
        ):
            put(self.r, 0x2EFE, ptr + 4)
            self.works_event(handler, cmd)
            return
        if handler in (0x62ED, 0x7694, 0xB4E1) and getattr(self, "independent", False):
            put(self.r, 0x2EFE, ptr + 4)
            self.maze_event(handler, cmd)
            return
        if handler in (0x7CF8, 0x7582, 0x60EA, 0x8961, 0xB5D8) and getattr(
            self, "independent", False
        ):
            put(self.r, 0x2EFE, ptr + 4)
            self.snake_event(handler, cmd)
            return
        if handler in (0x6D6E, 0x935E, 0xAB1D) and getattr(self, "independent", False):
            put(self.r, 0x2EFE, ptr + 4)
            self.garden_event(handler, cmd)
            return
        if handler == 0xC86E and getattr(self, "independent", False):
            put(self.r, 0x2EFE, ptr + 4)
            self.start_fleet()
            return
        if getattr(self, "independent", False) and handler in (
            0xF41B,
            0x7389,
            0x8B5D,
            0x8168,
            0x955B,
            0xA62E,
        ):
            put(self.r, 0x2EFE, ptr + 4)
            self.cave_event(slot, handler, cmd)
            return
        if handler in (0xE830, 0xF861) and getattr(self, "independent", False):
            put(self.r, 0x2EFE, ptr + 4)
            if handler == 0xF861:
                if self.boss_part(256, 0xF477, ((16, 3),)):
                    self.r[0x2FC4] = 1
            else:
                base = 0x8314 + 6 * (cmd & 3)
                p = self.boss_part(
                    4096,
                    0xE4A5,
                    (
                        (16, self.table(base)),
                        (50, self.table(base + 2)),
                        (38, self.table(base + 4)),
                        (40, 0),
                    ),
                )
                if p:
                    for n, colour in enumerate((87, 89, 90, 92)):
                        self.r[p + 32 + n] = self.palette(colour)
            return
        if handler == 0xF530 and getattr(self, "independent", False):
            put(self.r, 0x2EFE, ptr + 4)
            self.enter_score()
            return
        if handler in (0x9CFD, 0xF829, 0x5996):
            put(self.r, 0x2EFE, ptr + 4)
            self.boss_event(handler)
            return
        if handler == 0xF766:
            put(self.r, 0x2EFE, ptr + 4)
            self.stage_cue()
            return
        if handler == 0x64BA:
            put(self.r, 0x2EFE, ptr + 4)
            self.spawn_heavy(cmd)
            return
        if handler in (0x6E9B, 0xFF9C):
            put(self.r, 0x2EFE, ptr + 4)
            if handler == 0x6E9B:
                self.rotor_event()
            else:
                new = object_pool.allocate(self.r, 0xFF00, 0xFBED)
                if new:
                    p = new[0]
                    start = 0x1989C + 16 * (cmd & 255)
                    self.r[p + 32 : p + 44] = self.program[start : start + 12]
                    put(self.r, p + 44, self.random_word() * 4)
            return
        if handler in (0x8D7E, 0x8AA6):
            put(self.r, 0x2EFE, ptr + 4)
            chaser = handler == 0x8D7E
            result = object_pool.allocate(
                self.r, 0x8030 if chaser else 0x8020, 0x89B0 if chaser else 0x86D3
            )
            if not result:
                return
            child = memoryview(self.r)[result[0] : result[0] + 64]
            self.gun(child, cmd)
            if chaser:
                p = 0x8DD0 + 4 * (cmd & 15)
                put(child, 4, self.table(p))
                put(child, 8, self.table(p + 2))
                put(child, 32, 127)
                put(child, 48, self.table(0x3C1A + 2 * self.r[0x2F2E]))
                child[6] = self.palette(29)
            else:
                y = self.table(0x930C + 2 * (cmd & 7))
                put(child, 4, 712)
                put(child, 8, y)
                put(child, 32, 0x3A96 if y & 256 else 0x3A36)
                child[6] = self.palette(16)
            return
        if handler == 0xF4F3:
            put(self.r, 0x2EFE, ptr + 4)
            p = 0x87FA + 14 * (cmd & 31)
            put(self.r, 0x2EEC, self.table(p + 6))
            put(self.r, 0x2EF4, self.table(p + 8))
            put(self.r, 0x2F40 if self.r[0x2F20] else 0x2F38, self.table(p))
            put(self.r, 0x2F4B, self.table(p))
            self.r[0x2F4A] = 0
            return
        if handler == 0x78B4:
            put(self.r, 0x2EFE, ptr + 4)
            self.spawn_lobber(cmd)
            return
        if handler == 0x84E3:
            put(self.r, 0x2EFE, ptr + 4)
            self.spawn_pursuer(cmd)
            return
        if handler in (0x59E9, 0x5926):
            put(self.r, 0x2EFE, ptr + 4)
            if handler == 0x59E9:
                self.spawn_carrier(cmd)
            else:
                p = 0x2754 + 4 * (cmd & 255)
                self.fade(0x2DF4, self.table(p), self.table(p + 2), 15)
            return
        if handler not in (0x5D6D, 0x61C8, 0x5E02):
            return False
        put(self.r, 0x2EFE, ptr + 4)
        self.spawn_opening_enemy(obj, handler, cmd)

    def spawn_opening_enemy(self, obj, handler, cmd):
        priority, state = {
            0x5D6D: (0x8010, 0x59A2),
            0x61C8: (0x8010, 0x5DFE),
            0x5E02: (0x8020, 0x5B9F),
        }[handler]
        result = object_pool.allocate(self.r, priority, state)
        if not result:
            return
        p = result[0]
        child = memoryview(self.r)[p : p + 64]
        if handler == 0x61C8:
            enemies.begin_formation(self.program, child, cmd)
        elif handler == 0x5D6D:
            put(child, 4, 712)
            put(child, 8, self.table(0x8DB0 + 2 * (cmd & 15)))
            self.gun(child, cmd)
            put(child, 18, 0x9ACE)
            put(child, 20, self.table(0x9ACE))
            child[23] = 2
            child[6] = self.palette(13)
            # $5D9E writes through BP, the event reader, not the child in SI.
            put(obj, 22, self.random_word() & 31)
        else:
            start = 0x8DD0 + 4 * (cmd & 15)
            put(child, 4, self.table(start))
            put(child, 8, self.table(start + 2))
            self.gun(child, cmd)
            child[30] = (cmd >> 8) & 1
            child[6] = self.palette(30)
            child[60] = self.palette(31)

    def formation(self, slot, obj):
        state = enemies.formation_update(obj, word(self.r, 0x2ED0))
        if state == "spawn":
            result = object_pool.allocate(self.r, 0x8010, 0x5E8E)
            if result:
                p = result[0]
                child = memoryview(self.r)[p : p + 64]
                index = word(obj, 50)
                self.gun(child, self.table(word(obj, 48) + 2 * index) << 4)
                for offset in (4, 8, 18, 20, 22):
                    put(child, offset, word(obj, offset))
                put(child, 38, self.random_word() & 15)
                child[6] = self.palette(12)
                self.calls["child"] += 1
                put(obj, 50, (index + 1) % 5)
                put(obj, 52, word(obj, 52) - 1)
                if not word(obj, 52):
                    state = "retire"
        if state == "retire" or self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)

    def star(self, slot, obj):
        put(obj, 0, 0xE5CD)
        table = word(obj, 50)
        put(obj, 48, self.table(table + 2 * (self.random_word() & 31)))
        p = 0x83AC + 4 * (self.random_word() & 31)
        put(obj, 52, self.table(p))
        obj[6] = self.palette(self.table(p + 2) & 255)
        seed = self.random_word()
        put(obj, 8, self.table(0x842C + (seed & 62)) + (seed & 7))
        put(obj, 4, 316 if table == 0x832C else 684)

    def star_colour(self, bank, source, speed):
        p = 0x2D34 + 12 * bank
        put(self.r, p, 0x8000 + source)
        put(self.r, p + 4, 1)
        put(self.r, p + 8, speed)
        put(self.r, p + 10, 31)

    def star_source(self, slot, obj):
        left = word(obj, 16)
        if not self.r[0x2FC4]:
            left = (left - 1) & 65535
            put(obj, 16, left)
        if not left or self.r[0x2FC4]:
            for bank in obj[32:36]:
                self.release(bank)
            object_pool.recycle(self.r, slot)
            return
        if left == 64:
            for bank in obj[32:36]:
                self.star_colour(bank, 0, 1)
        if left >= 72:
            if not self.tick & 63:
                self.star_colour(obj[32], 0x57 + bool(self.tick & 64), 1)
            if not (self.tick + 20) & 31:
                self.star_colour(obj[34], 0x5A + bool((self.tick + 20) & 64), 0)
        put(obj, 40, word(obj, 40) + 1)
        if word(obj, 40) >= word(obj, 38):
            put(obj, 40, -6 - (self.random_word() & 7) if left < 64 else 0)
            result = object_pool.allocate(self.r, 16, 0xE568)
            if result:
                put(self.r, result[0] + 50, word(obj, 50))

    def stage_cue(self):
        flag = 0x2F44 + bool(self.r[0x2F20])
        if self.r[flag]:
            index = self.r[0x2FC5]
            self.sound(self.program[0x18C16 + index])
            delay, command = 256, self.program[0x18C0C + index]
        else:
            self.r[flag] = 1
            self.sound(0x21)
            delay, command = 384, 0x20
        new = object_pool.allocate(self.r, 0x1000, 0xF3C1)
        if new:
            put(self.r, new[0] + 16, delay)
            # $F7B0 replaces AL only. AH still holds the predecessor high byte.
            put(self.r, new[0] + 18, command | (new[1] & 0xFF00 if delay == 256 else 0))

    def delayed_cue(self, slot, obj):
        if not self.r[0x2FC4]:
            put(obj, 16, word(obj, 16) - 1)
            if word(obj, 16):
                return
        self.sound(obj[18])
        object_pool.recycle(self.r, slot)
