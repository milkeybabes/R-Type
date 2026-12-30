"""Stage 1 armoured flyer. Steering samples a delayed point ahead of the pilot."""

from . import enemies, object_pool, player
from .damage import resolve
from .force import word, put
from .geometry import bounds, contact


class Pursuer:
    def spawn_pursuer(self, cmd):
        new = object_pool.allocate(self.r, 0xA000, 0x8138)
        if not new:
            return
        obj = memoryview(self.r)[new[0] : new[0] + 64]
        start = 0x8DD0 + 4 * (cmd & 15)
        put(obj, 4, self.table(start))
        put(obj, 8, self.table(start + 2))
        obj[31], obj[47] = 0, 30
        put(obj, 38, 448)
        put(obj, 20, self.random_word() & 31)
        put(obj, 22, -1)
        for a, b, v in [(36, 48, word(self.r, 36) + 240), (40, 50, word(self.r, 40))]:
            put(obj, a, v)
            put(obj, b, v)
        obj[6], obj[60], obj[61] = self.palette(32), self.palette(85), 0

    def draw_armoured(self, obj, art, count):
        if obj[61]:
            obj[61] -= 1
        else:
            return self.draw(obj, art, count)
        self.draw(obj, art, count, palette=obj[6] if obj[61] & 3 else obj[60])

    def armour_hit(self, slot, obj, edges, blink):
        old = obj[31]
        resolve(obj, slot, self.r, self.edges(edges), self.tick)
        if obj[31] != old:
            obj[61] = blink
            self.sound(0x56)
        return obj[31] >= obj[47]

    def retire_armoured(self, slot, obj, dead, award=0x86F8):
        self.unlink(slot)
        self.release(obj[6])
        self.release(obj[60])
        if dead:
            self.sound(0x53)
            self.points(award, obj[60] * 2)
            put(obj, 0, 0xE817)
        else:
            object_pool.recycle(self.r, slot)

    def pursuer(self, slot, obj):
        sx, sy = word(self.r, 36), word(self.r, 40)
        attack = word(obj, 0) == 0x82D6
        if not attack:
            put(obj, 22, word(obj, 22) + 1)
            if not obj[22] & 31:
                put(obj, 36, word(obj, 48))
                put(obj, 40, word(obj, 50))
                put(obj, 48, sx + 160)
                put(obj, 50, sy)
                p = 0x3966 + enemies.aim(
                    word(obj, 4), word(obj, 8), word(obj, 36), word(obj, 40)
                )
                put(obj, 32, self.table(p) if word(obj, 38) else -256)
                put(obj, 34, self.table(p + 2))
            dx, dy = self.signed(obj, 32), self.signed(obj, 34)
            x, y = word(obj, 4), word(obj, 8)
            if (x < 672 or dx < 0) and not self.blocked(
                x + (48 if dx >= 0 else -48), y
            ):
                player.move(obj, 3, dx)
            if not self.blocked(word(obj, 4), y + (48 if dy >= 0 else -48)):
                player.move(obj, 7, dy)
            age = word(obj, 56)
            put(obj, 56, age + int(age < 62) if dx < 0 else 0)
            p = (
                0x3866
                + 16 * (sx >= word(obj, 4))
                + 8 * (dx < 0)
                + ((obj[56] & 48) >> 3)
            )
            self.draw_armoured(obj, self.table(p), 2)
            if sy - 24 < word(obj, 8) <= sy + 24:
                put(obj, 20, word(obj, 20) - 1)
                if not word(obj, 20):
                    put(obj, 20, self.table(0x3856 + 2 * self.r[0x2F2E]))
                    put(obj, 58, 31)
                    put(obj, 0, 0x82D6)
        else:
            if obj[58] < 14:
                player.move(obj, 3, 512 if obj[58] >= 8 else -192)
            p = 0x3886 + 8 * (sx >= word(obj, 4)) + ((obj[58] & 24) >> 2)
            self.draw_armoured(obj, self.table(p), 2)
            if obj[58] == 16:
                self.pursuer_shot(obj)
        dead = self.armour_hit(slot, obj, 0x3956, 16)
        if dead or self.r[0x2FC4]:
            self.retire_armoured(slot, obj, dead)
            return
        if attack:
            obj[58] -= 1
            if not obj[58]:
                put(obj, 0, 0x8138)
        elif word(obj, 38):
            put(obj, 38, word(obj, 38) - 1)
        if word(obj, 4) < 304:
            self.retire_armoured(slot, obj, False)

    def pursuer_shot(self, obj):
        x, y = word(obj, 4), word(obj, 8)
        right = word(self.r, 36) >= x
        for priority, state in ((0x2000, 0x842C), (0x1F00, 0x83DF)):
            result = object_pool.allocate(self.r, priority, state)
            if not result:
                return
            p = result[0]
            put(self.r, p + 8, y)
            self.r[p + 6] = self.palette(9)
            if state == 0x842C:
                put(self.r, p + 4, x + (48 if right else -48))
                speed = self.table(0x385E + 2 * self.r[0x2F2E])
                put(self.r, p + 48, -speed if right else speed)
            else:
                put(self.r, p + 4, x + (50 if right else -38))
                put(self.r, p + 16, 15)
                put(self.r, p + 18, 4)
                put(self.r, p + 48, 0x38F6 if right else 0x390E)
                self.sound(0x59)

    def pursuer_flash(self, slot, obj):
        put(obj, 18, word(obj, 18) - 1)
        if word(obj, 18):
            return
        put(obj, 18, 1)
        put(obj, 16, word(obj, 16) - 1)
        if not word(obj, 16):
            self.remove(slot)
        else:
            self.draw(obj, word(obj, 48) + 6 * ((obj[16] & 12) >> 2))

    def pursuer_bolt(self, slot, obj):
        dx = self.signed(obj, 48)
        player.move(obj, 3, dx)
        self.draw(obj, 0x3926 + (0 if self.tick & 4 else 24) + 12 * (dx >= 0), 2)
        x, y = word(obj, 4), word(obj, 8)
        if not self.r[0x57] and contact(x, y, self.edges(0x395E), self.r, 0x56)[0]:
            self.r[0x57] = 1
        if bounds(x, y)[0]:
            self.remove(slot)
