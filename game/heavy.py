"""Stage 1 landing, march and second flight, $64BA–$6D6D."""

from . import object_pool, player
from .force import word, put
from .geometry import bounds
from .damage import resolve


def elapsed(obj, field):
    put(obj, field, word(obj, field) - 1)
    return not word(obj, field)


class Heavy:
    def spawn_heavy(self, cmd):
        new = object_pool.allocate(self.r, 0x8020, 0x610D)
        if not new:
            return
        p = new[0]
        obj = memoryview(self.r)[p : p + 64]
        start = 0x8DD0 + 4 * (cmd & 15)
        put(obj, 4, self.table(start))
        put(obj, 8, self.table(start + 2))
        put(obj, 40, self.random_word() & 31)
        obj[6], obj[60], obj[61] = self.palette(33), self.palette(85), 0
        put(obj, 12, self.table(0x2B40 + 2 * self.r[0x2F2E]))
        put(obj, 14, 0)
        self.random_word()  # $64FE consumes another value, then discards it.
        obj[31], obj[47] = 0, 30

    def heavy(self, slot, obj):
        state = word(obj, 0) + 1024
        self.calls["heavy"] += 1
        if state in (0x650D, 0x6859):
            obj[46] = int(word(self.r, 36) >= word(obj, 4))
            player.move(obj, 3, -128 if state == 0x650D else 128)
            player.move(obj, 7, -256)
        elif state in (0x6774, 0x6780, 0x678C, 0x6792):
            if state in (0x6774, 0x6780) and word(obj, 48) == 16:
                self.salvo(obj)
            if state == 0x678C:
                player.move(obj, 3, self.signed(obj, 52))
            player.move(obj, 7, self.signed(obj, 54))
            obj[46] = int(word(self.r, 36) >= word(obj, 4))
        else:
            if state == 0x66BD and word(obj, 58) == 16:
                self.salvo(obj)
            if state == 0x697C:
                if not self.tick & 127:
                    self.salvo(obj)
                obj[46] = int(word(self.r, 36) >= word(obj, 4))
            self.scroll_object(obj)
            if state == 0x6643:
                player.move(obj, 3, -256)
        phase = self.tick + word(obj, 40)
        if state in (0x65E3, 0x692F, 0x671B):
            timer = word(obj, 48 if state == 0x671B else 32)
            art = self.table(word(obj, 34) + ((timer & 12) >> 1))
        elif state == 0x6643:
            art = self.table(0x2B70 + ((phase & 56) >> 2))
        elif state == 0x66BD:
            art = 0x2BE0 if obj[46] else 0x2B80
        elif state == 0x697C:
            art = 0x2C60 if obj[46] else 0x2C48
        else:
            art = (0x2C28 if obj[46] else 0x2BC8) + 12 * bool(phase & 4)
        self.draw_armoured(obj, art, 2)
        if state != 0x671B:
            self.heavy_gun(obj)
        dead = self.armour_hit(slot, obj, 0x2C40, 12)
        if (
            dead
            or self.r[0x2FC4]
            or (state == 0x697C and bounds(word(obj, 4), word(obj, 8))[0])
        ):
            self.retire_armoured(slot, obj, dead, 0x8704)
            return
        self.heavy_phase(obj, state)

    def heavy_phase(self, obj, state):
        x, y = word(obj, 4), word(obj, 8)
        if state in (0x650D, 0x6859):
            side = -1 if state == 0x650D else 1
            if not any(
                self.solid(0, self.offsets(x + side * d, y - 24)[0]) for d in (4, 24)
            ):
                return
            put(obj, 8, (y + 7) & ~7)
            put(obj, 32, 15)
            put(obj, 4, x + (8 if obj[46] else -8))
            put(obj, 34, 0x2B68 if obj[46] else 0x2B60)
            put(obj, 0, 0x61E3 if side < 0 else 0x652F)
        elif state in (0x65E3, 0x692F):
            if not elapsed(obj, 32):
                return
            if state == 0x692F:
                put(obj, 0, 0x657C)
                return
            obj[46] = 0
            put(obj, 56, 0x6243)
            put(obj, 58, 64)
            put(obj, 48, 80)
            put(obj, 0, 0x62BD)
        elif state == 0x66BD:
            if elapsed(obj, 58):
                put(obj, 0, word(obj, 56))
                if word(obj, 56) == 0x631B:
                    self.sound(0x61)
        elif state == 0x6643:
            if elapsed(obj, 48):
                put(obj, 0, 0x62BD)
                put(obj, 58, 64)
                put(obj, 56, 0x631B)
                put(obj, 48, 15)
                put(obj, 34, 0x2B68 if word(self.r, 36) >= x else 0x2B60)
        elif state != 0x697C and elapsed(obj, 48):
            if state == 0x6780:
                put(obj, 0, 0x6459)
                return
            # Callback offset, duration and signed 8.8 velocities.
            target, duration, dx, dy = {
                0x671B: (0x6392, 72, 0, 256),
                0x6792: (0x6374, 64, 0, 0),
                0x6774: (0x638C, 128, 256, 0),
                0x678C: (0x6380, 64, 0, 0),
            }[state]
            for offset, value in ((0, target), (48, duration), (52, dx), (54, dy)):
                put(obj, offset, value)

    def heavy_gun(self, obj):
        put(obj, 14, word(obj, 14) + 1)
        if word(obj, 14) < word(obj, 12):
            return
        put(obj, 14, 0)
        x, y = word(obj, 4), word(obj, 8)
        right = x < word(self.r, 36)
        if not y - 24 < word(self.r, 40) <= y + 32 or right != bool(obj[46]):
            return
        new = object_pool.allocate(self.r, 0x6000, 0x66C8)
        if not new:
            return
        p = new[0]
        put(self.r, p + 4, x)
        put(self.r, p + 8, y + 10)
        put(self.r, p + 31, 1)
        self.r[p + 6] = self.palette(33)
        rank = 2 * self.r[0x2F2E]
        put(
            self.r,
            p + 48,
            self.table(0x2B48 + rank) if right else -self.table(0x2B50 + rank),
        )
        self.sound(0x5D)

    def salvo(self, obj):
        put(obj, 36, self.table(0x2B58 + 2 * self.r[0x2F2E]))
        right = word(obj, 4) < word(self.r, 36)
        for row in ((0, 2, 3) if right else (0, 1, 2, 3)):
            new = object_pool.allocate(self.r, 0x5000, 0x67D5)
            if not new:
                break
            p = new[0]
            data = 0x2C94 + 8 * row
            dx = self.table(data)
            for off, val in (
                (48, -dx if right else dx),
                (50, self.table(data + 2)),
                (32, 32),
                (4, word(obj, 4)),
                (8, word(obj, 8)),
                (36, word(obj, 36)),
                (22, self.table(data + (6 if right else 4))),
            ):
                put(self.r, p + off, val)
            self.r[p + 6] = self.palette(60)
        self.sound(0x5D)

    def heavy_round(self, slot, obj):
        state = word(obj, 0) + 1024
        guided = state == 0x6C7D
        bolt = state == 0x6AC8
        if guided:
            # $066B passes the successor offset in AX, then $6C7D tests it against +$22.
            if slot & word(obj, 34):
                elapsed(obj, 34)
                if elapsed(obj, 32):
                    delta = self.aim_at_ship(obj) // 4 - obj[22]
                    obj[22] = (
                        obj[22] + (1 if 0 <= delta < 8 or delta <= -8 else -1)
                    ) & 15
                    p = self.table(0x2C8C + 2 * self.r[0x2F2E]) + 4 * obj[22]
                    put(obj, 48, self.table(p))
                    put(obj, 50, self.table(p + 2))
                    put(obj, 32, word(obj, 36))
            elif bounds(word(obj, 4), word(obj, 8))[0]:
                self.unlink(slot)
                self.remove(slot)
                return
        player.move(obj, 3, self.signed(obj, 48))
        if not bolt:
            player.move(obj, 7, self.signed(obj, 50))
        x, y = word(obj, 4), word(obj, 8)
        if bolt:
            self.draw(obj, 0x2C78 if obj[49] & 128 else 0x2C7E)
        else:
            self.draw(obj, 0x2CB4 + 6 * obj[22])
            p = 0x2D14 + 4 * obj[22]
            put(obj, 4, x + self.table(p))
            put(obj, 8, y + self.table(p + 2))
            self.draw(obj, 0x2D54 + 6 * (self.tick & 7))
            put(obj, 4, x)
            put(obj, 8, y)
        hit = resolve(
            obj,
            slot,
            self.r,
            self.edges(0x2C84 if bolt else 0x2D84),
            self.tick,
            simple=True,
        )
        if hit or (
            (not guided or self.tick & 1) and self.solid(0, self.offsets(x, y)[0])
        ):
            self.unlink(slot)
            self.release(obj[6])
            self.sound(0x50)
            put(obj, 0, 0xE7AE)
        elif state == 0x6BD5 and elapsed(obj, 32):
            put(obj, 32, 1)
            put(obj, 34, 2048)
            put(obj, 0, 0x687D)
        elif (not bolt and self.r[0x2FC4]) or bounds(x, y)[0]:
            self.unlink(slot)
            self.remove(slot)
