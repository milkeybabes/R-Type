"""Force slot $0060. State changes take effect on the next dispatch."""

from . import force, object_pool
from .force import word, put
from .geometry import contact


class ForceActions:
    def orb(self, slot, obj):
        mode = word(obj, 0) + 0x400
        x, y = word(self.r, 0x24), word(self.r, 0x28)
        pressed = self.r[0x2F23] & 64
        power = obj[18]
        if mode == 0x28CE:
            history = memoryview(self.r)[0x1D40:0x1D80]
            if force.target(obj, x, history, pressed):
                self.calls["follow"] += 1
                wall = self.blocked(word(obj, 4) + 8, word(obj, 8))
                force.drift(obj, wall, word(self.r, 0x2ED0))
                force.vertical(obj, history, self)
            self.draw_orb(obj, mode)
            self.box(obj, self.table(0x15BE + power * 2))
            self.clear_orb(obj)
            if (
                not self.r[0x57]
                and contact(
                    word(obj, 4), word(obj, 8), self.edges(0x1428), self.r, 0x56
                )[0]
            ):
                self.calls["dock"] += 1
                force.dock(obj, x)
                self.sound(0x37)
                put(obj, 0, 0x2581)
                self.r[0x3F] = 1
        elif mode == 0x2981:
            self.calls["attached"] += 1
            force.attached(obj, x, y)
            self.box(obj, 0x1438)
            self.clear_orb(obj)
            self.draw_orb(obj, mode)
            if pressed:
                self.calls["launch"] += 1
                force.launch(obj)
                self.sound(0x36)
                put(obj, 0, 0x2614)
                self.r[0x3F] = 0
                flash = object_pool.allocate(self.r, 0x100, 0x27CC)
                if flash:
                    p = flash[0]
                    self.r[p + 6] = self.palette(1)
                    self.r[p + 12] = self.palette(9)
                    put(self.r, p + 32, 23)
                    put(self.r, p + 34, 0x13E0 if obj[10] else 0x1398)
        else:
            self.calls["thrown"] += 1
            if force.projectile(obj, pressed):
                self.clear_orb(obj)
                here = word(obj, 4)
                if (
                    self.blocked(here + self.signed(obj, 48) // 256, word(obj, 8))
                    or not 336 <= here < 672
                ):
                    put(obj, 0, 0x24CE)
            self.draw_orb(obj, mode)
            self.box(obj, self.table(0x15BE + power * 2))
        # The ship can consume a pending crystal before the Force has drawn.
        if power != self.r[0x3E]:
            self.release(obj[6])
            obj[18] = self.r[0x3E]
            obj[19] = 0
            if not obj[18]:
                put(obj, 4, 128)
                put(obj, 8, 32)
                obj[6] = 255
                put(obj, 0, 0x24CE)
                obj[10] = obj[11] = 0
            else:
                obj[6] = self.palette(0x56)
                if obj[18] == 1:
                    put(obj, 8, 256)
                    put(obj, 58, 1)

    def clear_orb(self, obj):
        self.clear_force_area(word(obj, 4), word(obj, 8))

    def clear_force_area(self, x, y):
        if x >= 320:
            for dx, dy in [(8, 8), (-8, 8), (-8, -8), (8, -8)]:
                self.square(x + dx, y + dy)

    def draw_orb(self, obj, mode):
        power = obj[18]
        attached = mode == 0x2981
        thrown = mode == 0x2A14
        rear = obj[20] & 1
        direction = self.r[0x2F21] & 15
        vertical = self.signed(obj, 58)
        if not power:
            self.draw(obj, 0x26FE, fixed=0x3E8)
            return
        if thrown:
            count = 4 if power == 3 else 6
            if obj[19] >= count:
                obj[19] = 0
            elif not self.tick & 1:
                obj[19] = (obj[19] + 1) % count
            base = {
                1: 0x144C,
                2: 0x1458 if rear else 0x1470,
                3: 0x14A2 if obj[49] & 128 else 0x149A,
            }[power]
        elif power == 3:
            if not attached:
                delta = (word(obj, 4) - word(obj, 42)) * 256 + obj[3] - obj[52]
                direction = (1 if delta > 0 else 2 if delta < 0 else 0) | (
                    8 if vertical > 0 else 4 if vertical < 0 else 0
                )
                if not direction:
                    obj[19] = 0
            obj[21] = self.program[0x115AE + direction]
            if not self.tick & 7:
                obj[19] = (obj[19] + 1) % 4
            base = self.table(0x1488 + 2 * obj[21])
        elif attached:
            if not self.tick & 3:
                step = self.program[0x1159E + direction]
                obj[19] = (obj[19] + (-1 if step == 255 else step)) % 6
            base = 0x1440 if power == 1 else (0x1458 if rear else 0x1470)
        else:
            if not self.tick & 3 and (power == 2 or vertical):
                obj[19] = (obj[19] + (-1 if power == 1 and vertical < 0 else 1)) % 6
                obj[53] = obj[19]
            base = (
                0x144C
                if power == 1
                else (0x1458 if rear else 0x1470) + (0 if vertical < 0 else 12)
            )
        self.draw(obj, self.table(base + 2 * obj[19]), fixed=0x3E8)

    def launch_flash(self, slot, obj):
        timer = word(obj, 32)
        origin = 0x20 if timer >= 20 else 0x60
        for field in (4, 8):
            put(obj, field, word(self.r, origin + field))
        self.draw(
            obj, word(obj, 34) + 3 * (timer & 30), palette=obj[6 if timer >= 20 else 12]
        )
        put(obj, 32, timer - 1)
        if timer == 1:
            self.release(obj[12])
            self.remove(slot)
