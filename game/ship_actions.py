"""Complete R-9 dispatch paths for the ordinary Stage 1 flight states."""

from . import beam, player, weapons, object_pool, force
from .force import put, word


class ShipActions:
    def launch(self, slot, obj):
        r = self.r
        # Preview the next record before editing the ship.
        cursor = word(obj, 16)
        if word(r, 0x2F4B) >= self.table(cursor + 8):
            cursor += 8
        if not r[0x2FC4]:
            put(obj, 16, cursor)
        done = r[0x2FC4] or not self.table(cursor + 4)
        if done:
            self.release(obj[12])
            r[0x10] = 1
            put(obj, 0, 0x2027)
            self.flight(slot, obj)
            return
        put(obj, 16, cursor)
        player.move(obj, 3, self.edges(cursor)[1])
        self.draw(obj, self.table(cursor + 4))
        self.draw(
            obj, self.table(cursor + 6) + 6 * ((self.tick >> 2) & 3), palette=obj[12]
        )

    def flight(self, slot, obj):
        r = self.r
        if r[0x2FC3]:
            return False
        rank = 2 if r[0x2F2D] else int(bool(word(r, 0x2044) & 0x800))
        r[0x2F2E] = min(3, rank + (obj[30] >= 2))
        obj[24:27] = bytes(3)
        r[0x98:0x9A] = bytes(2)
        mode = r[0x2FC1]
        buttons = r[0x2F21]
        if mode:
            buttons = player.autopilot(word(obj, 4), word(obj, 8), mode)
            r[0x2F23] = r[0x2F25] = r[0x2F26] = 0
        buttons = player.steer(obj, buttons, self.speeds, mode)
        r[0x2F21] = buttons
        if obj[23]:
            obj[23] -= 1
            obj[30] = min(3, obj[30] + 1)
        obj[20] = player.bank(obj[20], buttons)
        sprite = (
            0x26FE if r[0x2FC6] and not self.tick & 3 else 0x12FA + 6 * (obj[20] // 8)
        )
        self.draw(obj, sprite, fixed=0x3C0)
        self.calls["flight"] += 1
        self.trigger(obj)
        if r[0x2FC2]:
            r[0x2FC0] = 255
            r[16] = 0
            put(obj, 0, 0x2350)
            return
        if self.blocked(word(obj, 4), word(obj, 8)) or obj[55]:
            r[0x98:0x9A] = bytes(2)
            obj[55] = 0
            if not r[0x2FC6] and word(r, 0x2044) & 0x4000:
                x = word(obj, 4)
                put(obj, 4, (x - 24) & 65535)
                self.draw(obj, 0x85E8)
                put(obj, 4, x)
            if not r[0x2FC6] and not word(r, 0x2044) & 0x4000:
                self.release(obj[6])
                obj[6] = self.palette(9)
                self.sound(0)
                self.sound(0x35)
                put(obj, 48, 0x1318)
                put(obj, 50, 3)
                put(obj, 0, 0x22CD)
                r[0x2EEC:0x2EFC] = bytes(16)
                obj[27] = obj[29] = 0

    def trigger(self, ship):
        held, _, press, release = self.r[0x2F21:0x2F25]
        self.calls["charge"] += 1
        level = beam.trigger(ship, held & 128, press & 128, release & 128)
        if level is not None:
            self.write(0xD0060, self.gauges[level])
        if release & 128 and ship[25]:
            flash = object_pool.allocate(self.r, 0xFE00, 0x30B6)
            if flash:
                p = flash[0]
                self.r[p + 6] = self.palette(9)
                self.r[p + 16] = 8
        self.calls["shot"] += 1
        ship[27], ship[26] = beam.request_shot(press & 128, held & 128, ship[27])

    def charging_light(self, slot, obj):
        if word(obj, 0) == 0x2430:
            if self.r[0x3D] < 15:
                return
            obj[6] = self.palette(3)
            self.sound(0x32)
            put(obj, 0, 0x244A)
        else:
            x = (
                word(self.r, 0x64) - 8
                if self.r[0x3F] and not self.r[0x6A]
                else word(self.r, 0x24)
            )
            weapons.place(obj, x, word(self.r, 0x28))
            self.draw(obj, 0x1368 + 6 * ((self.tick >> 2) & 7))
            if not self.r[0x3D]:
                self.release(obj[6])
                self.sound(0x33)
                put(obj, 0, 0x2430)

    def history(self, slot, obj):
        self.calls["history"] += 1
        if not self.tick & 1:
            force.remember(
                memoryview(self.r)[0x60:0xA0],
                memoryview(self.r)[0x1D40:0x1D80],
                word(self.r, 0x24),
                word(self.r, 0x28),
            )
