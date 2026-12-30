"""Stage 1 walking gunner. The two ground probes look at different heights."""

from . import enemies, player, object_pool
from .damage import resolve
from .force import word, put
from .geometry import bounds


class Walker:
    def walker(self, slot, obj):
        state = word(obj, 0) + 0x400
        right = bool(obj[30])
        sign = 1 if right else -1
        if state != 0x5F9F:
            self.enemy_fire(obj)
        if state == 0x5F4D and enemies.path_step(self.program, obj):
            state = 0x5F9F
        if state == 0x5F9F:
            put(obj, 0, 0x5BA4)
            self.enemy_fire(obj)
            state = 0x5FA4
        if not right or state == 0x60A6:
            self.scroll_object(obj)
        bank = obj[6]
        if state == 0x5E2B:
            player.move(obj, 3, sign * 192)
            art = self.table((0x2922 if right else 0x291A) + ((self.tick & 24) >> 2))
        elif state in (0x5F4D, 0x5FA4):
            if state == 0x5FA4:
                put(obj, 8, word(obj, 8) - 3)
            art = (0x2970 if right else 0x294C) + (0 if self.tick & 8 else 6)
            bank = obj[60]
        elif state == 0x60A6:
            art = 0x295E if word(self.r, 0x24) >= word(obj, 4) else 0x293A
        else:
            art = self.table(word(obj, 32))
        self.draw(obj, art, palette=bank)
        hit = resolve(obj, slot, self.r, self.edges(0x2982), self.tick, simple=True)
        x, y = word(obj, 4), word(obj, 8)
        outside = state not in (0x5EE9, 0x603E) and bounds(x, y)[0]
        if hit or outside or self.r[0x2FC4]:
            self.unlink(slot)
            self.release(obj[6])
            self.release(obj[60])
            if hit:
                self.sound(0x51)
                self.points(0x86EC, obj[60] * 2)
                put(obj, 0, 0xE7BE)
            else:
                object_pool.recycle(self.r, slot)
            return

        def floor(dx, dy):
            return self.solid(0, self.offsets(x + dx * sign, y + dy)[0])

        def pose(next_state):
            put(obj, 32, 0x2932 if right else 0x292A)
            obj[34] = 4
            put(obj, 0, next_state)

        if state == 0x5E2B:
            if not floor(16, -20):
                pose(0x5AE9)
            elif floor(18, -12):
                put(obj, 0, 0x5CA6)
        elif state == 0x5FA4 and floor(8, -16):
            put(obj, 8, (y + 7) & ~7)
            pose(0x5C3E)
        elif state in (0x5EE9, 0x603E):
            obj[34] = (obj[34] - 1) & 255
            if not obj[34]:
                put(obj, 32, word(obj, 32) + 2)
                if state == 0x603E or self.table(word(obj, 32)):
                    obj[34] = 4
                if not self.table(word(obj, 32)):
                    if state == 0x603E:
                        put(obj, 0, 0x5A2B)
                    else:
                        path = 0x9B0A if right else 0x9AF8
                        put(obj, 18, path)
                        put(obj, 20, self.table(path))
                        obj[23] = 2
                        put(obj, 0, 0x5B4D)
