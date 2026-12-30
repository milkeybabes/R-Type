"""Stage 5 core and its cloud of independent attackers."""

from .force import put, word
from . import player, object_pool
from .geometry import bounds
from .heavy import elapsed
from .damage import resolve
from .snake_tables import approach


class OrbCloud:
    def cloud_routes(self):
        self.routes.update(
            {
                0xB5FA: self.cloud_setup,
                0xB6DC: self.cloud_core,
                0xB80A: self.cloud_exit,
                0xB873: self.cloud_exit,
                0xB891: self.cloud_sound,
            }
        )
        self.routes.update(
            dict.fromkeys((0xB921, 0xBA45, 0xBAAE, 0xBAC4), self.cloud_orb)
        )

    def cloud_setup(self, slot, o):
        put(o, 56, 0)
        put(o, 4, 608)
        put(o, 8, 96)
        cursor = 0x5F6C
        priority = 0x7D00
        while True:
            priority += 1
            dx, dy = self.table(cursor), self.table(cursor + 2)
            p = self.boss_part(
                priority,
                0xB521,
                (
                    (32, dx),
                    (34, dy),
                    (4, 608 + dx),
                    (8, 96 + dy),
                    (36, 0),
                    (38, 0),
                    (16, slot),
                    (56, 0),
                ),
            )
            if not p:
                break
            put(o, 56, word(o, 56) + 1)
            self.r[p + 47] = 128
            self.r[p + 31] = 0
            put(self.r, p + 18, self.random_word())
            self.r[p + 6] = self.palette(105)
            self.r[p + 60] = self.palette(85)
            self.r[p + 61] = 0
            if self.table(cursor + 4) == 0x8000:
                break
            cursor += 4
        o[6] = self.palette(29)
        o[60] = self.palette(85)
        o[61] = 0
        o[47] = 40
        o[31] = 0
        for k, v in (
            (32, 0),
            (34, 512),
            (36, 64),
            (38, 3200),
            (48, 0),
            (50, 0),
            (52, 0),
            (54, 0),
            (16, self.table(0x5F5C + 2 * self.r[0x2F2E])),
            (18, 256),
            (0, 0xB2DC),
        ):
            put(o, k, v)

    def cloud_hit(self, slot, o, core=False):
        old = o[31]
        resolve(
            o,
            slot,
            self.r,
            self.edges(0x60A6 if core else 0x60AE),
            self.tick,
            force_contact=False,
        )
        if old != o[31]:
            self.sound(87)
            o[61] = 8
        return o[31] >= (40 if core else 14)

    def cloud_core(self, slot, o):
        self.cave_move(o, 32)
        flash = o[60] if o[61] and self.tick & 1 else None
        if o[61]:
            o[61] -= 1
        self.draw(o, 0x6082, 2, palette=flash)
        if elapsed(o, 36):
            while True:
                target = 0x6002 + 4 * (self.random_word() & 31)
                dx = self.table(target) - word(o, 4)
                dy = self.table(target + 2) - word(o, 8)
                if abs(dx) + abs(dy) >= 88:
                    break
            put(o, 32, 2 * dx - (dx >> 1))
            put(o, 34, 2 * dy - (dy >> 1))
            put(o, 36, 204)
        # Commit the winning priority on the tick after the distance scan.
        if word(o, 48):
            put(o, 48, 0)
            if word(o, 50):
                put(o, 52, word(o, 50))
        if elapsed(o, 18):
            put(o, 18, word(o, 16))
            put(o, 48, 65535)
            put(o, 50, 0)
            put(o, 54, 65535)
        if word(o, 56) < 12 and self.cloud_hit(slot, o, True):
            self.unlink(slot)
            self.points(0x8710, 0)
            self.boss_part(0xC000, 0xB491, ((62, 64),))
            self.boss_part(0xC000, 0xE817, ((4, word(o, 4)), (8, word(o, 8))))
            put(o, 62, 256)
            put(o, 0, 0xB40A)
        elif self.r[0x2FC4]:
            self.cloud_exit(slot, o)
        elif elapsed(o, 38):
            put(o, 0, 0xB473)

    def cloud_exit(self, slot, o):
        if self.r[0x2FC4]:
            self.cave_remove(slot, o, 60)
            self.sound(26)
        elif word(o, 0) == 0xB473:
            player.move(o, 3, 1024)
            self.draw(o, 0x6082, 2)
            if word(o, 4) >= 736:
                put(o, 62, 256)
                put(o, 0, 0xB40A)
            return
        else:
            if word(o, 62) == 144:
                self.heart_fade(1)
            if word(o, 62) == 128:
                self.sound(26)
                self.sound(28)
                self.r[0x2FC1] = 255
            if not elapsed(o, 62):
                return
            self.r[0x2FC6] = 1
            self.release(o[6])
            self.release(o[60])
            object_pool.recycle(self.r, slot)
        put(self.r, 0x2EEC, 128)

    def cloud_sound(self, slot, o):
        if not self.r[0x2FC4]:
            if not self.tick & 3:
                self.sound(82 + (self.random_word() & 1))
            if not elapsed(o, 62):
                return
        object_pool.recycle(self.r, slot)

    def draw_cloud_orb(self, o):
        phase = self.tick + word(o, 18)
        flash = o[60] if o[61] and phase & 1 else None
        if o[61]:
            o[61] -= 1
        if flash is not None:
            phase = (
                flash  # $BB33 loads the flash palette into AL before indexing the pose.
            )
        self.draw(o, 0x608E + 6 * ((phase >> 3) & 3), palette=flash)

    def cloud_orb(self, slot, o):
        parent = word(o, 16)
        state = word(o, 0)
        priority = word(o, 24)
        core = word(self.r, parent)

        def destroy():
            put(self.r, parent + 56, word(self.r, parent + 56) - 1)
            self.cave_remove(slot, o, 60, (82, 0x86F0, 0xE7BE))

        def delay():
            put(o, 54, (priority & 63) + 4)
            put(o, 0, 0xB6AE)

        if state == 0xB521:
            for k in (0, 2):
                axis = 4 + 2 * k
                target = word(self.r, parent + axis) + word(o, 32 + k) + word(o, 36 + k)
                put(o, axis, approach(word(o, axis), target))
            self.draw_cloud_orb(o)
            if not self.tick & 7:
                for k in (36, 38):
                    drift = ((self.random_word() >> 1) & 3) - 2
                    put(o, k, max(-4, min(4, self.signed(o, k) + (drift or 2))))
            if word(self.r, parent + 52) == priority:
                put(o, 56, 192)
                put(o, 0, 0xB645)
                put(self.r, parent + 52, 0)
                aim = self.table(0x5F64 + 2 * self.r[0x2F2E]) + self.aim_at_ship(o)
                put(o, 48, self.table(aim))
                put(o, 50, self.table(aim + 2))
                return
            if word(o, 56):
                elapsed(o, 56)
            elif word(self.r, parent + 48):
                distance = abs(word(self.r, 36) - word(o, 4)) + abs(
                    word(self.r, 40) - word(o, 8)
                )
                if distance < word(self.r, parent + 54):
                    put(self.r, parent + 54, distance)
                    put(self.r, parent + 50, priority)
            if not (priority ^ self.tick) & 3 and self.cloud_hit(slot, o):
                destroy()
            elif self.r[0x2FC4]:
                self.cave_remove(slot, o, 60)
            elif core == 0xB40A:
                delay()
            elif core == 0xB473:
                put(o, 0, 0xB6C4)
        elif state == 0xB6AE:
            self.draw_cloud_orb(o)
            if self.r[0x2FC4]:
                self.cave_remove(slot, o, 60)
            elif elapsed(o, 54):
                destroy()
        elif self.r[0x2FC4]:
            self.cave_remove(slot, o, 60)
        elif state == 0xB645:
            self.cave_move(o, 48)
            self.draw_cloud_orb(o)
            if self.cloud_hit(slot, o):
                destroy()
            elif core == 0xE817:
                delay()
            elif core == 0xB473:
                self.cave_remove(slot, o, 60)
            elif not (336 <= word(o, 4) < 688 and 160 <= word(o, 8) < 376):
                put(o, 0, 0xB521)
        else:
            player.move(o, 3, 24 * self.signed(o, 32))
            player.move(o, 7, 24 * self.signed(o, 34))
            self.draw_cloud_orb(o)
            if self.cloud_hit(slot, o):
                destroy()
            elif bounds(word(o, 4), word(o, 8))[0]:
                self.cave_remove(slot, o, 60)
