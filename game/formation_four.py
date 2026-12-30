"""Stage 4 formation. The controller releases all surviving members together."""

from . import object_pool, player
from .force import word, put
from .heavy import elapsed
from .geometry import bounds, contact
from .damage import resolve
from .garden_tables import rendezvous, load_leg

BODIES = (0xAE0F, 0xAF62, 0xB0E7)
MOUNTS = (
    (),
    ((0x4011, -32, -40, 48), (0x4012, -24, -64, 64)),
    ((0x4012, -72, 24, 48),),
)
HULLS = ((0x5A26, 0x5A2E, 0x5A36), (0x5A6A, 0x5A72), (0x5A9A, 0x5AA2, 0x5AAA))


class FormationFour:
    def formation_routes(self):
        self.routes.update(
            {
                0xAB62: self.form_up,
                0xAD82: self.coordinate,
                0xADC1: self.coordinate,
                0xB04C: self.mount,
                0xB2FB: self.formation_arc,
                0xB36F: self.formation_arc,
                0xB473: self.break_up,
            }
        )
        for pc in BODIES:
            self.routes[pc] = self.member

    def form_up(self, slot, o):
        for i, pc in enumerate(BODIES):
            p = self.boss_part(0x4020 - 16 * i, pc - 1024)
            if not p:
                break
            o[48] &= 7 ^ (1 << i)
            ptr = self.table(0x5ABA + word(o, 16) + 2 * i)
            leg = self.table(ptr)
            b = memoryview(self.r)[p : p + 64]
            for k, v in (
                (16, ptr),
                (18, leg),
                (4, 256),
                (8, 264),
                (48, slot),
                (50, 0),
                (40, 0),
            ):
                put(b, k, v)
            for k in (0, 2, 4):
                put(b, 56 + k, self.table(leg + k))
            b[47] = 40
            b[31] = 0
            b[13] = self.palette(83)
            b[6] = self.palette(65)
            if i != 1:
                delay = self.program[0x15844 + self.r[0x2F2E]]
                put(b, 32, delay)
                put(b, 34, delay)
            for priority, x, y, cmd in MOUNTS[i]:
                q = self.boss_part(
                    priority,
                    0xAC4C,
                    ((18, p), (34, pc - 1024), (16, slot), (48, x), (50, y)),
                )
                if q:
                    self.gun(memoryview(self.r)[q : q + 64], cmd)
                    self.r[q + 13] = self.palette(83)
                    self.r[q + 6] = self.palette(66)
        put(o, 50, 0)
        put(o, 52, 0)
        put(o, 0, 0xA982)

    def coordinate(self, slot, o):
        if self.r[0x2FC4]:
            self.sound(26)
        elif word(o, 0) == 0xA982:
            if rendezvous(o):
                self.r[0x2FC6] = 1
            return
        else:
            if word(o, 54) == 128:
                self.sound(26)
                self.sound(28)
                self.r[0x2FC1] = 255
            if word(o, 54) == 176:
                self.heart_fade(1)
                self.sound(27)
            if not elapsed(o, 54):
                return
            put(self.r, 0x2EEC, 128)
            put(self.r, 0x2EEE, 0)
        object_pool.recycle(self.r, slot)

    def member(self, slot, o):
        i = BODIES.index(word(o, 0) + 1024)
        leader = word(o, 48)
        bit = 1 << i
        if not self.r[0x2FC4]:
            if i == 0:
                self.side_gun(o, False)
            if not self.tick & 31:
                self.fade(0x2D34, o[6], 82 if self.tick & 32 else 65, 0)
            if word(o, 60):
                elapsed(o, 60)
                self.cave_move(o, 56)
            else:
                self.r[leader + 50] |= bit
                if word(self.r, leader + 52) and not load_leg(self.program, o):
                    self.r[leader + 48] |= bit
            flash = word(o, 50)
            if flash:
                elapsed(o, 50)
            bank = o[13] if flash and self.tick & 4 else o[6]
            art = (0x5A02, 0x5A46, 0x5A82)[i]
            self.draw(o, art, 3, palette=bank)
            self.draw(o, art + 18, 1 if i == 2 else 3, palette=bank)
            if word(o, 40):
                if word(o, 40) == 128:
                    for bank in (o[6], o[13]):
                        self.fade(0x2D34, bank, 0, 0)
                return
            if i == 2:
                self.side_gun(o, True)
                put(o, 52, word(o, 52) + 1 if word(o, 8) < 184 else 0)
                if word(o, 52) in (16, 32, 48):
                    self.launch_pair(o)
            old = o[31]
            resolve(
                o,
                slot,
                self.r,
                self.edges((0x5A3E, 0x5A7A, 0x5AB2)[i]),
                self.tick,
                force_contact=False,
            )
            if old != o[31]:
                self.sound(86)
                put(o, 50, 31)
            # Hull contacts consume shots but only the core keeps its damage.
            saved = word(o, 30)
            for box in HULLS[i]:
                resolve(
                    o, slot, self.r, self.edges(box), self.tick, force_contact=False
                )
            put(o, 30, saved)
            if o[31] < o[47]:
                return
        self.r[leader + 48] |= bit
        self.unlink(slot)
        self.release(o[6])
        self.release(o[13])
        if self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)
            return
        self.points(0x8714, 0)
        path = (0x58EE, 0x594E, 0x59A6)[i]
        put(o, 0, 0xB073)
        put(o, 16, path)
        put(o, 18, path)
        put(o, 32, 64)

    def side_gun(self, o, rear):
        if word(self.r, 36) < word(o, 4) or (
            word(self.r, 40) + 16 - word(o, 8)
        ) & 65535 >= (48 if rear else 80):
            return
        if not elapsed(o, 34):
            return
        put(o, 34, word(o, 32))
        p = self.boss_part(0x3FFF if rear else 0x401F, 0xE6AB)
        if p:
            put(self.r, p + 4, word(o, 4) + (16 if rear else 80))
            put(
                self.r,
                p + 8,
                word(o, 8)
                + self.table((0x5860 if rear else 0x5850) + (self.random_word() & 14)),
            )
            put(self.r, p + 48, self.table(0x5848 + 2 * self.r[0x2F2E]))
            self.sound(89)

    def mount(self, slot, o):
        if word(o, 22):
            self.enemy_fire(o)
        p = word(o, 18)
        for k in (4, 8):
            put(o, k, word(self.r, p + k) + word(o, 48 if k == 4 else 50))
        a = 0x5870 + self.aim_at_ship(o)
        put(o, 22, self.table(a))
        put(o, 20, self.table(a + 2))
        self.draw(
            o,
            word(o, 20),
            palette=o[13] if word(self.r, p + 50) and self.tick & 4 else o[6],
        )
        lost = word(self.r, p) != word(o, 34)
        if lost or self.r[0x2FC4]:
            self.release(o[13])
            self.release(o[6])
            self.unlink(slot)
            if lost:
                put(o, 0, 0xE7BE)
            else:
                object_pool.recycle(self.r, slot)

    def launch_pair(self, o):
        for dx in (8, 40):
            p = self.boss_part(
                0xC000, 0xAEFB, ((4, word(o, 4) - dx), (8, word(o, 8) + 56)), 86
            )
            if not p:
                return
            a = self.random_word()
            vx = (a >> 8) + 128
            put(self.r, p + 48, -vx if a & 32 else vx)
            a = self.random_word()
            put(self.r, p + 32, (a >> 8) + ((a & 1) << 8) + 640)
        self.sound(93)

    def formation_arc(self, slot, o):
        x = player.move(o, 3, self.signed(o, 48))
        y = player.move(o, 7, self.signed(o, 32))
        rising = word(o, 0) == 0xAEFB
        if not rising:
            put(o, 32, word(o, 32) - 16)
        self.draw(o, 0x58CE + 6 * ((slot >> 6) & 3))
        if self.blocked(x, y) or bounds(x, y)[0]:
            self.remove(slot)
            return
        box = self.edges(0x58E6)
        if rising:
            if any(contact(x, y, box, self.r, p)[0] for p in (0x76, 0x136, 0x156)):
                self.remove(slot)
                return
            self.ship_contact(o, 0x58E6)
            if word(o, 32) < 16:
                put(o, 32, 0)
                put(o, 0, 0xAF6F)
                return
            put(o, 32, word(o, 32) - 16)
        elif resolve(o, slot, self.r, box, self.tick, simple=True):
            self.remove(slot)
            return
        if self.r[0x2FC4]:
            self.remove(slot)

    def break_up(self, slot, o):
        if not self.tick & 1:
            if not self.tick & 3:
                self.sound(82 + ((self.random_word() >> 3) & 1))
            k = word(o, 16)
            p = self.boss_part(
                0xF000,
                0xE7B6,
                ((4, word(o, 4) + self.table(k)), (8, word(o, 8) + self.table(k + 2))),
            )
            if p:
                if not self.random_word() & 6:
                    put(self.r, p, 0xE817)
                put(o, 16, word(o, 18) if self.table(k + 4) == 0x8000 else k + 4)
        if self.r[0x2FC4] or elapsed(o, 32):
            object_pool.recycle(self.r, slot)
