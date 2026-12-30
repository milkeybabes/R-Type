"""Stage 4. Builders and cutters alter the collision map in place."""

from . import enemies, player, object_pool
from .force import word, put
from .heavy import elapsed
from .geometry import bounds
from .damage import resolve
from .garden_tables import edit_cell, foreground, square, nozzle, turn_toward
from .formation_four import FormationFour


class Garden(FormationFour):
    def garden_routes(self):
        self.routes.update(
            {0x6DB4: self.builder, 0x9386: self.cutter, 0x94A2: self.cutter}
        )
        self.formation_routes()

    def garden_event(self, handler, cmd):
        if handler == 0xAB1D:
            p = self.boss_part(0x1000, 0xA762)
            if p:
                put(
                    self.r,
                    p + 16,
                    8
                    * ((self.random_word() + word(self.r, 40) + word(self.r, 36)) & 7),
                )
                put(self.r, p + 48, 7)
                self.r[0x2EEC:0x2EF0] = self.r[0x2EF4:0x2EF8] = bytes(4)
                self.sound(25)
            return
        i = cmd & 15
        if handler == 0x935E:
            p = self.boss_part(
                0x8230,
                0x8F86,
                ((4, self.table(0x8DD0 + 4 * i)), (8, self.table(0x8DD2 + 4 * i))),
                46,
            )
            if p:
                self.r[p + 32] = self.program[0x13F76 + i]
            return
        difficulty = self.r[0x2F2E]
        gun = 0x9294 + 6 * difficulty
        path = 0x92AC + 4 * ((cmd >> 4) & 15)
        table = self.table(path)
        p = self.boss_part(
            0x8010,
            0x69B4,
            (
                (4, self.table(0x8DD0 + 4 * i)),
                (8, self.table(0x8DD2 + 4 * i) + 4),
                (42, self.table(gun)),
                (44, self.table(gun + 2)),
                (40, self.table(gun + 4)),
                (18, table),
                (20, self.table(table)),
                (38, 0),
            ),
            42,
        )
        if p:
            self.r[p + 23] = self.table(path + 2) & 255
            self.r[p + 31] = 0
            self.r[p + 47] = self.program[0x12D8C + difficulty]
            self.r[p + 60] = self.palette(85)
            self.r[p + 61] = 0

    def builder(self, slot, o):
        if enemies.path_step(self.program, o):
            self.cave_remove(slot, o, 60)
            return
        self.scroll_object(o)
        self.enemy_fire(o)
        self.cave_flash(o, 0x2DD0 + 6 * o[22], 1)
        dx, dy = nozzle(self.program, o[22])
        cell = foreground(
            (word(o, 4) + dx) & 65535, (word(o, 8) + dy) & 65535, word(self.r, 0x2EC1)
        )
        if edit_cell(self.read, self.write, cell, True):
            self.calls["built"] += 1
        old = o[31]
        resolve(o, slot, self.r, self.edges(0x2E36), self.tick)
        if old != o[31]:
            o[61] = 12
            self.sound(86)
        if o[31] >= o[47]:
            self.cave_remove(slot, o, 60, (81, 0x86F4, 0xE7BE))
        elif self.r[0x2FC4]:
            self.cave_remove(slot, o, 60)

    def cutter(self, slot, o):
        def hit():
            if resolve(o, slot, self.r, self.edges(0x407E), self.tick, simple=True):
                self.cave_remove(slot, o, kill=(81, 0x86EC, 0xE7BE))
                return True
            return False

        if word(o, 0) == 0x8F86:
            if self.r[0x2FC4]:
                self.cave_remove(slot, o)
                return
            if hit():
                return
            d = o[32]
            p = 0x13F86 + 16 * self.r[0x2F2E] + 4 * d
            player.move(o, 3, self.signed(self.program, p))
            y = player.move(o, 7, self.signed(self.program, p + 2))
            self.scroll_object(o)
            x = word(o, 4)
            turn = turn_toward(x, y, word(self.r, 36), word(self.r, 40), d)
            if turn is None:
                self.draw(o, 0x4006 + 24 * d + 6 * ((self.tick >> 2) & 3))
                start = foreground(
                    (x - 4) & 65535, (y + 4) & 65535, word(self.r, 0x2EC1)
                )
                for cell in square(start):
                    if edit_cell(self.read, self.write, cell):
                        self.calls["cut"] += 1
                if bounds(x, y)[0]:
                    self.cave_remove(slot, o)
                return
            o[33] = turn
            put(o, 48, 31)
            put(o, 50, self.table(0x3FC6 + 2 * (4 * d + turn)))
            put(o, 0, 0x90A2)
        self.scroll_object(o)
        if hit():
            return
        self.draw(o, self.table(word(o, 50) + ((o[48] & 16) >> 3)))
        if self.r[0x2FC4]:
            self.cave_remove(slot, o)
        elif elapsed(o, 48):
            o[32] = o[33]
            put(o, 0, 0x8F86)
