"""Stage eight. Rear-plane guns, the timed mouth and accumulated Force contact."""

from struct import pack
from . import enemies, object_pool, player
from .force import word, put
from .geometry import bounds
from .damage import resolve
from .heavy import elapsed
from .bydo_tables import gun_spec, core_contact, patch_cells
from .ending import Ending

FLIGHTS = {0x9B58: 0xA872, 0x9B8D: 0xA90C, 0x9BC7: 0xA96C, 0x9C01: 0xA9F6}
MOUTHS = {
    0xC70A: 0x64BC,
    0xC715: 0x64BC,
    0xC71B: 0x65BC,
    0xC726: 0x66BC,
    0xC72C: 0x67BC,
    0xC732: 0x68BC,
}


class Bydo(Ending):
    def bydo_routes(self):
        self.routes.update(
            {
                0x9A74: self.rear_gun,
                0x9AE9: self.rear_round,
                0x9C3B: self.bydo_satellite,
                0x9CA8: self.bydo_satellite,
                0xC4CA: self.bydo,
                0xC79C: self.inner_mouth,
                0xC7EE: self.inner_mouth,
                0xC684: self.blast_field,
                0xFF53: self.formation_ship,
            }
        )
        for pc in (0xC5EB, 0xC638, 0xC675):
            self.routes[pc] = self.escape
        for pc in (0xF2B5, 0xF309, 0xF31E, 0xF383, 0xF397, 0xF3B8, 0xF412, 0xF23C):
            self.routes[pc] = self.credits

    def bydo_event(self, handler, cmd):
        if handler == 0x9A60:
            x, y, rate = gun_spec(self.program, cmd)
            p = self.boss_part(0x2000, 0x9674, ((4, x), (8, y), (32, rate)))
            if p:
                put(self.r, p + 34, self.random_word() & (rate - 1))
        elif handler == 0xC4A9:
            self.boss_part(
                0xC800, 0xC0CA, ((52, 0x6416), (48, 0), (50, 0), (54, 0), (56, 0))
            )
        else:
            self.ending_event(handler)

    def rear_gun(self, slot, o):
        self.scroll_object(o, 1)
        x, y = word(o, 4), word(o, 8)
        if elapsed(o, 34):
            put(o, 34, word(o, 32))
            a = self.aim_at_ship(o)
            v = self.table(0x4284 + 2 * self.r[0x2F2E]) + a
            self.boss_part(
                0x2010,
                0x96E9,
                (
                    (4, x),
                    (8, y),
                    (48, self.table(v)),
                    (50, self.table(v + 2)),
                    (52, self.table(0x428C + a // 2)),
                ),
                96,
            )
        if x < 320 or self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)

    def rear_round(self, slot, o):
        for i in (0, 1):
            player.move(o, 3 + 4 * i, self.signed(o, 48 + 2 * i))
        self.draw(o, word(o, 52) + (6 if self.tick & 8 else 0))
        hit = resolve(o, slot, self.r, self.edges(0x436C), self.tick, simple=True)
        if not (hit or self.r[0x2FC4] or bounds(word(o, 4), word(o, 8))[0]):
            return
        self.unlink(slot)
        if hit:
            self.points(0x86EC, o[6] * 2)
            self.sound(82)
            self.release(o[6])
            put(o, 14, 0x8530)
            o[13] = 2
            o[6] = self.palette(107)
            put(o, 0, 0xE7D4)
            self.explosion(slot, o)
        else:
            self.remove(slot)

    def bydo_satellite(self, slot, o):
        following = word(o, 0) == 0x98A8
        if following:
            if self.r[0x2FC4]:
                return self.remove(slot)
            put(o, 34, word(o, 34) + 1)
            v = (0x8F90 if word(o, 34) < 128 else 0x9090) + self.aim_at_ship(o)
            for i in (0, 1):
                player.move(
                    o, 3 + 4 * i, self.signed(self.program, 0x10000 + v + 2 * i)
                )
        elif enemies.path_step(self.program, o) and o[23] >= 4:
            o[23] -= 1
        self.draw(o, self.table(0x4374 + 2 * o[32]))
        o[32] = (o[32] + 1) % 3
        self.ship_contact(o, 0x438C)
        if following:
            return
        parent = word(o, 48)
        if self.r[0x2FC4]:
            self.remove(slot)
        elif self.r[parent + 50]:
            self.release(o[6])
            put(o, 0, 0xE7BE)
        elif self.r[parent + 51]:
            put(o, 34, 0)
            put(o, 0, 0x98A8)

    def patch_bydo(self, o, source, mouth):
        dest = self.offsets(word(o, 4), word(o, 8))[1]
        for offset, tile, attr in patch_cells(self.program, source, dest, mouth):
            self.write(0xD8000 + offset, pack("<HH", tile, attr))

    def bydo_command(self, slot, o, pc):
        if pc in FLIGHTS:
            ptr = FLIGHTS[pc]
            first = pc == 0x9B58
            p = self.boss_part(
                0x8040,
                0x983B,
                (
                    (18, ptr),
                    (20, self.table(ptr)),
                    (4, 632 if first else 672),
                    (8, 144 if first else 264),
                    (48, slot),
                ),
                106,
            )
            if p:
                self.r[p + 23] = 3 if first else 8
                self.r[p + 32] = 0
                if not first:
                    self.sound(100)
        elif pc in MOUTHS:
            if pc == 0xC71B:
                self.sound(104)
            put(o, 4, 708 if pc == 0xC70A else 644)
            put(o, 8, 292)
            self.patch_bydo(o, MOUTHS[pc], True)
        elif pc == 0xC77F:
            self.boss_part(0x1D00, 0xC39C, ((4, 708), (8, 284), (48, slot)))
        elif pc == 0xF766:
            self.stage_cue()
        elif pc == 0xC6F6:
            for p in (0x2EEC, 0x2EF4):
                self.r[p : p + 4] = bytes(4)
        elif pc == 0xC6F0:
            self.sound(25)
        elif pc == 0xC77A:
            o[54] = 255
        elif pc == 0xC705:
            o[51] = 255
        else:
            raise ValueError(hex(pc))

    def inner_mouth(self, slot, o):
        parent = word(o, 48)
        if word(self.r, parent + 50):
            return object_pool.recycle(self.r, slot)
        phase = word(o, 32)
        if word(o, 0) == 0xC39C and not phase & 63 and self.r[parent + 54]:
            phase = 127
            put(o, 0, 0xC3EE)
        self.scroll_object(o, 1)
        retract = word(o, 0) == 0xC3EE
        if not retract:
            phase = (phase + 1) & 65535
        if not phase & 7:
            address = (
                0x69CC + ((phase & 120) >> 2)
                if retract
                else 0x69BC + ((phase & 56) >> 2)
            )
            self.patch_bydo(o, self.table(address), False)
        if retract:
            phase -= 1
        put(o, 32, phase)
        if retract and phase == 0:
            self.r[parent + 54] = 0
            put(o, 0, 0xC39C)
        elif self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)

    def bydo(self, slot, o):
        age = word(o, 48) + 1
        put(o, 48, age)
        cursor = word(o, 52)
        # Only one call is consumed per tick, even when the next date is overdue.
        if age >= self.table(cursor):
            self.bydo_command(slot, o, self.table(cursor + 2) + 1024)
            put(o, 52, cursor + 4)
        if age >= 0xBC0:
            if core_contact(self.program, o, self.r[0x76:0x80]):
                # Rear plane address, front plane write. The Force lodges against this strip.
                start = self.offsets(620, 284)[1]
                for row in range(8):
                    self.write(0xD0000 + start + row * 256, b"\xe8\x03")
                if word(o, 56) >= 1280:
                    return self.collapse_bydo(o)
            o[31] = 0
            o[47] = 160
            resolve(o, slot, self.r, self.edges(0x64B4), self.tick, lock=False)
            if o[31]:
                self.sound(87)
                self.boss_part(
                    0xF800, 0xFC20, ((16, 16), (32, 3), (48, 138), (50, 130), (52, 2))
                )
        if age >= 8192:
            self.collapse_bydo(o)
        elif self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)
