"""$955B. A train of independent path readers with a firing signal."""

from . import object_pool, enemies
from .force import word, put
from .damage import resolve
from .geometry import bounds
from .heavy import elapsed


class CaveWorm:
    def start_worm(self, parent, cmd):
        ptr = 0x4086 + 6 * (cmd & 7)
        delay = (
            192
            if cmd & 4
            else self.table(0x40B6 + (8 if self.r[0x2F2D] else 0) + ((cmd & 48) >> 3))
        )
        self.boss_part(
            0x1800,
            0x91CC,
            (
                (18, self.table(ptr)),
                (4, self.table(ptr + 2)),
                (8, self.table(ptr + 4)),
                (32, delay),
                (48, 0x40C6),
                (50, 1),
                (52, 0x201F),
                (54, parent),
                (56, 2),
            ),
        )

    def worm_train(self, slot, o):
        """Send each link down the same path after the preceding table delay."""
        if self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)
            return
        if not elapsed(o, 50):
            return
        ptr = word(o, 48)
        priority = word(o, 52)
        put(o, 52, priority - 1)
        path = word(o, 18)
        p = self.boss_part(
            priority,
            self.table(ptr),
            (
                (52, priority - 1),
                (54, word(o, 54)),
                (56, word(o, 56)),
                (60, word(o, 60)),
                (4, word(o, 4)),
                (8, word(o, 8)),
                (34, word(o, 32)),
                (32, word(o, 32) + 40),
                (18, path),
                (20, self.table(path)),
            ),
        )
        if p:
            put(o, 60, p)
            self.r[p + 23] = 2
            put(o, 56, word(o, 56) + 2)
        delay = self.table(ptr + 2)
        put(o, 50, delay)
        if delay:
            put(o, 48, ptr + 4)
        else:
            object_pool.recycle(self.r, slot)

    def worm_burst(self, o):
        start = 0x414E if self.r[0x2F2D] else 0x411E
        for ptr in range(start, start + 48, 6):
            if not self.boss_part(
                0xF000,
                self.table(ptr),
                (
                    (16, self.table(ptr + 2)),
                    (18, self.table(ptr + 4)),
                    (4, word(o, 4)),
                    (8, word(o, 8)),
                ),
                63,
            ):
                break
        self.sound(93)

    def worm_link(self, slot, o):
        state = word(o, 0)
        if state in (0x9246, 0x92C3, 0x933C, 0x9477, 0x94E1):
            o[62] = self.palette(85)
            o[6] = self.palette(63 if state == 0x933C else 64)
            if state == 0x933C:
                o[31] = 0
            state += 25 if state == 0x933C else 21
            put(o, 0, state)
        if self.r[0x2FC4] or enemies.path_step(self.program, o):
            self.cave_remove(slot, o, 62)
            return
        prev = word(o, 60)
        parent = word(self.r, word(o, 54))
        check = not self.tick & 1
        reset = True
        if state == 0x925B:
            put(o, 36, 0)
            if elapsed(o, 32):
                put(o, 32, word(o, 34))
                put(o, 36, 1 + (self.random_word() & 3))
            art = 0x419E + 6 * o[22]
        elif state == 0x92D8:
            put(o, 36, word(self.r, prev + 36) if word(self.r, prev) == 0x925B else 0)
            art = 0x41FE + 6 * o[22]
        elif state in (0x9355, 0x9425):
            signal = (word(self.r, prev + 36) - 1) & 65535
            # A destroyed link or a nearby ship passes 1 on to the next link.
            if not signal:
                if state == 0x9425:
                    signal = 1
                elif word(self.r, prev) in (0x9355, 0x9425, 0x92D8):
                    distance = abs(word(self.r, 36) - word(o, 4)) + abs(
                        word(self.r, 40) - word(o, 8)
                    )
                    if distance >= 144:
                        self.worm_burst(o)
                    else:
                        signal = 1
            put(o, 36, signal)
            art = 0x4276 if state == 0x9425 else 0x425E + 6 * ((self.tick >> 3) & 3)
            check = (self.tick ^ word(o, 52)) & 1
            reset = False
        else:
            art = (0x419E if state == 0x948C else 0x41FE) + 6 * ((o[22] + 8) & 15)
            check = self.tick & 1
            reset = False
        self.draw(o, art, palette=o[62] if parent == 0xA3B3 and self.tick & 1 else None)
        if (reset or check) and state != 0x9355:
            o[31] = 0
            o[47] = 255
        if check and resolve(
            o, slot, self.r, self.edges(0x427C), self.tick, simple=state == 0x9355
        ):
            self.boss_part(0xC000, 0xE7BE, ((4, word(o, 4)), (8, word(o, 8))))
            self.points(0x86EC, 0)
            self.sound(82)
            put(o, 0, 0x9425)
        elif parent == 0xA523 and elapsed(o, 56):
            self.unlink(slot)
            self.release(o[6])
            self.release(o[62])
            self.points(0x86EC, 0)
            put(o, 0, 0xE7B6)

    def worm_shot(self, slot, o):
        self.cave_move(o, 16)
        self.draw(o, 0x417E + 3 * (self.tick & 6))
        x, y = word(o, 4), word(o, 8)
        impact = self.tick & 1 and self.blocked(x, y)
        if self.tick & 1 and not impact and bounds(x, y)[0]:
            self.remove(slot)
            return
        if impact or (
            not self.tick & 1
            and resolve(o, slot, self.r, self.edges(0x4196), self.tick, simple=True)
        ):
            self.release(o[6])
            self.sound(80)
            put(o, 0, 0xE7AE)
        elif self.r[0x2FC4]:
            self.remove(slot)
