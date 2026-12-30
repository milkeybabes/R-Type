"""Stage 1 callbacks that finish without a program-counter handoff."""

from . import enemies, object_pool, player
from .force import word, put
from .geometry import contact, bounds
from .damage import resolve


class EnemyActions:
    def scroll_object(self, obj, plane=0):
        put(obj, 4, word(obj, 4) + word(self.r, 0x2ED0 + 4 * plane))

    def aim_at_ship(self, obj):
        return enemies.aim(
            word(obj, 4), word(obj, 8), word(self.r, 0x24), word(self.r, 0x28)
        )

    def enemy_fire(self, obj):
        if not enemies.fire_due(obj):
            return
        new = object_pool.allocate(self.r, 0xA000, 0xE601)
        if not new:
            return
        self.calls["aim"] += 1
        p = new[0]
        put(self.r, p + 4, word(obj, 4))
        put(self.r, p + 8, word(obj, 8))
        table = 0x10000 + word(obj, 40) + self.aim_at_ship(obj)
        self.r[p + 48 : p + 52] = self.program[table : table + 4]
        put(self.r, p + 32, 3)
        self.r[p + 6] = self.palette(0x56)

    def bullet(self, slot, obj):
        player.move(obj, 3, self.signed(obj, 48))
        player.move(obj, 7, self.signed(obj, 50))
        delay = word(obj, 32)
        if delay and word(obj, 0) != 0xE603:
            put(obj, 32, delay - 1)
        else:
            index = (((slot >> 3) + self.tick) & 24) >> 3
            self.draw(obj, 0x84AE + 6 * index)
        x, y = word(obj, 4), word(obj, 8)
        edges = self.edges(0x84C6)
        if not self.r[0x57] and contact(x, y, edges, self.r, 0x56)[0]:
            self.r[0x57] = 1
        if contact(x, y, edges, self.r, 0x76)[0]:
            self.stop_bullet(obj)
        elif not self.tick & 1:
            if self.blocked(x, y):
                self.stop_bullet(obj)
            elif self.r[0x2FC4] or bounds(x, y)[0]:
                self.remove(slot)

    def stop_bullet(self, obj):
        put(obj, 32, 10)
        put(obj, 0, 0xE691)

    def bullet_fade(self, slot, obj):
        age = word(obj, 32)
        self.draw(obj, 0x8490 + 3 * (age & 14))
        put(obj, 32, age - 1)
        if age == 1:
            self.remove(slot)

    def drift(self, slot, obj):
        if not self.r[0x2FC4]:
            player.move(obj, 3, self.signed(obj, 48))
            self.draw(obj, word(obj, 52))
            x = word(obj, 4)
            if x < 704 if word(obj, 50) == 0x832C else x >= 320:
                return
        self.remove(slot)

    def unlink(self, slot):
        for address in (0xB4, 0xD4):
            if word(self.r, address) == slot:
                put(self.r, address, 0)

    def finish_enemy(self, slot, obj, table, outside=False):
        hit = resolve(obj, slot, self.r, self.edges(table), self.tick, simple=True)
        if not (hit or outside or self.r[0x2FC4]):
            return
        self.unlink(slot)
        if hit:
            self.release(obj[6])
            gun = table == 0x3AF6
            self.sound(0x52 if gun else 0x50)
            self.points(0x86E8 if gun else 0x86EC, obj[6] * 2)
            put(obj, 0, 0xE7BE)
        else:
            self.remove(slot)

    def flyer(self, slot, obj):
        if enemies.path_step(self.program, obj):
            self.unlink(slot)
            self.remove(slot)
            return
        self.scroll_object(obj)
        self.enemy_fire(obj)
        wing = word(obj, 0) == 0x5E8E
        frame = (
            0x29D2 + 6 * obj[22]
            if wing
            else 0x28E2 + 6 * (((self.tick + word(obj, 22)) & 28) >> 2)
        )
        self.draw(obj, frame)
        self.finish_enemy(slot, obj, 0x2A38 if wing else 0x2912)

    def turret(self, slot, obj):
        if word(obj, 0) == 0x86D3:
            put(obj, 34, word(obj, 32) + 6 * (self.aim_at_ship(obj) // 4))
            put(obj, 0, 0x86EA)
        self.enemy_fire(obj)
        self.scroll_object(obj)
        if not self.tick & 15:
            put(obj, 34, word(obj, 32) + 6 * (self.aim_at_ship(obj) // 4))
        self.draw(obj, word(obj, 34))
        self.finish_enemy(slot, obj, 0x3AF6, word(obj, 4) < 320)

    def explosion(self, slot, obj):
        large = word(obj, 0) in (0xE80C, 0xE817, 0xE82D)
        if word(obj, 0) in (0xE80C, 0xE817):
            put(obj, 14, 0x85FA)
            obj[13] = 1
            obj[6] = self.palette(99 if word(obj, 0) == 0xE80C else 1)
            put(obj, 0, 0xE82D)
        if word(obj, 0) in (0xE7A6, 0xE7BE, 0xE7AE, 0xE7B6):
            put(
                obj,
                14,
                (
                    0x8552
                    if word(obj, 0) == 0xE7AE
                    else (
                        0x8574
                        if word(obj, 0) == 0xE7A6
                        else 0x8506 if word(obj, 0) == 0xE7B6 else 0x8530
                    )
                ),
            )
            obj[13] = 2
            obj[6] = self.palette(1)
            put(obj, 0, 0xE7D4)
        self.scroll_object(obj)
        cursor = word(obj, 14)
        self.draw(obj, self.table(cursor + 2), 2 if large else 1)
        obj[13] = (obj[13] - 1) & 255
        if not obj[13]:
            put(obj, 14, cursor + 4)
            duration = self.table(cursor + 4)
            if not duration:
                self.remove(slot)
                return
            obj[13] = duration & 255
        if self.r[0x2FC4]:
            self.remove(slot)

    def segment(self, slot, obj):
        self.scroll_object(obj, 1)
        player.move(obj, 3, self.signed(obj, 16))
        player.move(obj, 7, self.signed(obj, 18))
        self.draw(obj, word(obj, 32))
        obj[31], obj[47] = 0, 128
        if self.tick & obj[24] & 1:
            resolve(obj, slot, self.r, self.edges(0x4CBE), self.tick, lock=False)
        enemies.segment_clock(obj, self.program)
        if self.r[0x2FC4]:
            self.remove(slot)
        elif word(self.r, word(obj, 48) + 50):
            put(obj, 0, 0xA107)

    def blink(self, slot, obj):
        if self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)
            return
        put(obj, 38, word(obj, 38) - 1)
        if not word(obj, 38):
            object_pool.recycle(self.r, slot)
            return
        phase = (self.tick + word(obj, 44)) & 65535
        mask = word(obj, 42)
        if phase & mask:
            return
        p = 0x2DF4 + 12 * word(obj, 32)
        self.r[p] = obj[36 if phase & (mask + 1) else 34]
        self.r[p + 1] = 128
        put(self.r, p + 4, 1)
        put(self.r, p + 8, word(obj, 40))
        put(self.r, p + 10, 31)

    def chaser(self, slot, obj):
        """$8DB0 aims at the ship. $8EEE reverses vertical pursuit at an obstruction."""
        self.enemy_fire(obj)
        escape = word(obj, 0) == 0x8AEE
        age = (word(obj, 32) + 1) & 65535
        put(obj, 32, age)
        if not age & word(obj, 48) and age < 1024:
            up = (word(obj, 8) < word(self.r, 40)) != escape
            left = word(obj, 4) >= word(self.r, 36)
            obj[46] = (1 if up else 2) | (4 if left else 8)
        obj[30] = 2
        for mask, dx, dy in ((1, 0, 24), (2, 0, -24), (4, -24, 0), (8, 24, 0)):
            x, y = word(obj, 4), word(obj, 8)
            if obj[46] & mask and not self.solid(0, self.offsets(x + dx, y + dy)[0]):
                obj[30] -= 1
                player.move(obj, 3 if dx else 7, (dx or dy) * 8)
            elif escape and dy:
                put(obj, 34, 1)
        self.scroll_object(obj)
        base = 0x3C2A if obj[46] & 8 else 0x3C22
        self.draw(obj, self.table(base + ((self.tick & 48) >> 3)))
        if resolve(obj, slot, self.r, self.edges(0x3C56), self.tick, simple=True):
            self.unlink(slot)
            self.release(obj[6])
            self.sound(0x51)
            self.points(0x86F0, obj[6] * 2)
            put(obj, 0, 0xE7BE)
        elif bounds(word(obj, 4), word(obj, 8))[0] or self.r[0x2FC4]:
            self.unlink(slot)
            self.remove(slot)
        elif escape:
            if obj[30] != 2:
                put(obj, 34, word(obj, 34) - 1)
            if obj[30] == 2 or not word(obj, 34):
                put(obj, 0, 0x89B0)
        elif obj[30] == 2:
            put(obj, 0, 0x8AEE)
            put(obj, 34, 1023)
