"""Stage 6. The same moving machines run under distance and time control."""

from . import enemies, object_pool, player
from .force import word, put
from .heavy import elapsed
from .maze_tables import machine_spec, turn_at_wall, machine_contact, in_bounds
from .geometry import contact
from .garden_tables import foreground
from .damage import resolve


class Maze:
    def maze_routes(self):
        self.routes.update(
            {
                0x633C: self.machine,
                0x76D2: self.rail_gun,
                0x7835: self.rail_round,
                0xB511: self.machine_room,
                0xB5AC: self.room_exit,
            }
        )

    def maze_event(self, handler, cmd):
        if handler == 0x62ED:
            self.start_machine(cmd)
        elif handler == 0xB4E1:
            if self.boss_part(0x1000, 0xB111, ((16, 0xC5E3), (18, 0))):
                for k in (0x2EEC, 0x2EF4):
                    self.r[k : k + 4] = bytes(4)
                self.sound(25)
        else:
            pos = 0x93DC + 4 * (cmd & 15)
            p = self.boss_part(
                0x4020,
                0x72D2,
                ((4, self.table(pos)), (8, self.table(pos + 2)), (32, 0)),
                67,
            )
            if p:
                self.gun(memoryview(self.r)[p : p + 64], cmd)
                self.r[p + 16] = (cmd >> 7) & 2
                self.r[p + 31] = 0
                self.r[p + 47] = 2
                self.r[p + 60] = self.palette(85)
                self.r[p + 61] = 0

    def start_machine(self, cmd, room=False):
        x, y, heading, bank, turn, mirror = machine_spec(self.program, cmd, room)
        p = self.boss_part(0x4030, 0x5F3C, ((4, x), (8, y), (34, bank)))
        if p:
            self.r[p + 32] = heading
            self.r[p + 30] = turn
            self.r[p + 46] = mirror
            self.r[p + 47] = 10
            self.r[p + 31] = 0
            self.r[p + 16] = self.palette(81)
            self.r[p + 17] = 0
            self.r[p + 6] = self.palette(40)

    def maze_wall(self, x, y):
        return self.solid(0, foreground(x, y, word(self.r, 0x2EC1)))

    def machine(self, slot, o):
        if not self.tick & 63:
            self.fade(0x2D34, o[6], 80 if self.tick & 64 else 40, 0)
        if self.r[0x2FC4]:
            self.cave_remove(slot, o, 16)
            return
        speed = 0x12A80 + word(o, 34) + 4 * o[32]
        player.move(o, 3, self.signed(self.program, speed))
        player.move(o, 7, self.signed(self.program, speed + 2))
        self.scroll_object(o)
        phase = self.tick & 24
        # $63A4 uses the half-phase still in AL as a bit mask.
        flash = None
        if o[17] & (phase >> 1):
            o[17] -= 1
            if not o[17] & 4:
                flash = o[16]
        self.draw(
            o, (0x2AF0 if o[46] else 0x2AC0) + phase + phase // 2, 2, palette=flash
        )
        if machine_contact(self.program, o, slot, self.r, self.tick):
            self.sound(86)
            o[17] = 31
        if o[31] >= 10:
            self.cave_remove(slot, o, 16, (83, 0x8708, 0xE817))
        elif not in_bounds(word(o, 4), word(o, 8)):
            self.cave_remove(slot, o, 16)
        else:
            turn_at_wall(self.program, o, self.maze_wall)

    def rail_gun(self, slot, o):
        self.scroll_object(o)
        heading = o[16]
        speed = 0x1329E + 4 * heading
        x = player.move(o, 3, self.signed(self.program, speed))
        y = player.move(o, 7, self.signed(self.program, speed + 2))
        if not self.tick & 7:
            put(o, 32, (word(o, 32) + 6) % 30)
        self.cave_flash(o, self.table(0x32BE + 2 * heading) + word(o, 32), 1)
        if enemies.fire_due(o):
            k = word(o, 40) + self.aim_at_ship(o)
            self.boss_part(
                0xA000,
                0x7435,
                ((4, x), (8, y), (48, self.table(k)), (50, self.table(k + 2)), (32, 8)),
                86,
            )
        # Both reversals are independent. Outside and empty cancel each other.
        px = (x + self.table(0x32AE + 4 * heading)) & 65535
        py = (y + self.table(0x32B0 + 4 * heading)) & 65535
        if not in_bounds(px, py):
            o[16] ^= 1
        if not self.maze_wall(px, py):
            o[16] ^= 1
        old = o[31]
        resolve(o, slot, self.r, self.edges(0x333E), self.tick)
        if old != o[31]:
            o[61] = 12
            self.sound(86)
        if o[31] >= 2:
            self.cave_remove(slot, o, 60, (82, 0x86F0, 0xE7BE))
        elif not in_bounds(x, y) or self.r[0x2FC4]:
            self.cave_remove(slot, o, 60)

    def rail_round(self, slot, o):
        self.cave_move(o, 48)
        self.draw(o, 0x327E + 6 * ((((slot >> 3) + self.tick) & 24) >> 3))
        self.ship_contact(o, 0x3296)
        x, y = word(o, 4), word(o, 8)
        if contact(x, y, self.edges(0x3296), self.r, 0x76)[0]:
            self.stop_bullet(o)
        elif not self.tick & 1:
            if word(o, 32):
                elapsed(o, 32)
            elif self.blocked(x, y):
                self.stop_bullet(o)
                return
            if self.r[0x2FC4] or not in_bounds(x, y):
                self.remove(slot)

    def machine_room(self, slot, o):
        age = word(o, 18) + 1
        put(o, 18, age)
        if self.r[0x2FC4]:
            self.sound(26)
            object_pool.recycle(self.r, slot)
        elif age >= 2048:
            self.r[0x2FC4] = 255
            self.r[0x2FC6] = 1
            self.boss_event(0x5996)
            self.sound(27)
            put(o, 48, 144)
            put(o, 0, 0xB1AC)
        else:
            cursor = word(o, 16)
            if age >= self.table(cursor):
                self.start_machine(self.table(cursor + 2), room=True)
                put(o, 16, cursor + 4)

    def room_exit(self, slot, o):
        if elapsed(o, 48):
            put(self.r, 0x2EEC, 128)
            put(self.r, 0x2EEE, 0)
            object_pool.recycle(self.r, slot)
        elif word(o, 48) == 128:
            self.sound(26)
            self.sound(28)
            self.r[0x2FC1] = 255
