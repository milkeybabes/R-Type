"""Stage 7 scrolling machinery and foreground demolition."""

from struct import pack
from .force import word, put
from . import object_pool, player
from .heavy import elapsed
from .damage import resolve
from .garden_tables import foreground
from .works_tables import panel_spec, panel_tiles
from .disposal import Disposal

PANEL_STEPS = {
    0x902E: (-4, 14, 16, 0x9071),
    0x9071: (16, 0, 8, 0x90B1),
    0x90B1: (-4, -4, 16, 0x90F4),
}


class Works(Disposal):
    def works_routes(self):
        self.routes.update(
            dict.fromkeys((*PANEL_STEPS, 0x90F4, 0x9131), self.panel_sequence)
        )
        self.routes.update(
            {
                0xEC0C: self.explosion,
                0x72C4: self.works_transport,
                0x8890: self.works_skimmer,
            }
        )
        self.disposal_routes()

    def works_event(self, handler, cmd):
        if handler == 0x9012:
            y, pattern = panel_spec(self.program, cmd)
            p = self.boss_part(0xDFFF, 0x8C2E, ((4, 704), (8, y), (48, pattern)))
            if p:
                put(self.r, p + 16, 2 * (self.random_word() & 255))
        elif handler == 0x729B:
            p = self.boss_part(0xA000, 0x6EC4, ((4, 272), (8, 264)), 84)
            if p:
                self.r[p + 31] = 0
                self.r[p + 47] = 200
        elif handler == 0x8869:
            p = self.boss_part(
                0x8020,
                0x8490,
                (
                    (4, 712),
                    (8, self.table(0x8DB0 + 2 * (cmd & 15))),
                    (32, -512),
                    (34, 0),
                ),
                24,
            )
            if p:
                self.gun(memoryview(self.r)[p : p + 64], cmd)
        else:
            self.boss_part(0xA200, 0xB805)

    def panel_sequence(self, slot, o):
        self.scroll_object(o)
        pc = word(o, 0) + 1024
        if elapsed(o, 16):
            x, y = word(o, 4), word(o, 8)
            if pc in PANEL_STEPS:
                dx, dy, delay, nxt = PANEL_STEPS[pc]
                self.sound(82)
                self.boss_part(
                    0xE001 + tuple(PANEL_STEPS).index(pc),
                    0xE7BE,
                    ((4, x + dx), (8, y + dy)),
                )
                put(o, 16, delay)
                put(o, 0, nxt - 1024)
            elif pc == 0x90F4:
                self.sound(83)
                self.boss_part(0xE000, 0xE80C, ((4, x), (8, y)))
                start = foreground(x, y, word(self.r, 0x2EC1))
                for address, tile in panel_tiles(self.program, word(o, 48), start):
                    self.write(0xD0000 + address, pack("<HH", tile, 10))
                put(o, 16, 32)
                put(o, 0, 0x8D31)
            else:
                object_pool.recycle(self.r, slot)
            return
        if pc == 0x9131:
            self.ship_contact(o, 0x3EDE)
        if self.r[0x2FC4]:
            object_pool.recycle(self.r, slot)

    def works_transport(self, slot, o):
        self.scroll_object(o)
        x, y = word(o, 4), word(o, 8)
        if x >= 640 or not self.blocked(x + 64, y):
            player.move(o, 3, 192)
        for art in range(0x3042, 0x3072, 12):
            self.draw(o, art, 2)
        old = o[31]
        resolve(o, slot, self.r, self.edges(0x3072), self.tick)
        if old != o[31]:
            self.sound(86)
        if o[31] >= 200:
            self.cave_remove(slot, o, kill=(83, 0x870C, 0xE817))
            k = 0x301C
            while self.table(k) != 0x8000:
                if not self.boss_part(
                    0xF000,
                    0xE7B6,
                    ((4, word(o, 4) + self.table(k)), (8, y + self.table(k + 2))),
                ):
                    break
                k += 2
        elif self.r[0x2FC4] or not 264 <= word(o, 4) < 768:
            self.cave_remove(slot, o)

    def works_skimmer(self, slot, o):
        self.scroll_object(o)
        self.cave_move(o, 32)
        self.draw(o, 0x39A6)
        self.enemy_fire(o)
        x, y, vy = word(o, 4), word(o, 8), word(o, 34)
        if resolve(o, slot, self.r, self.edges(0x39AC), self.tick, simple=True):
            self.cave_remove(slot, o, kill=(80, 0x86EC, 0xE7BE))
        elif x < 320 or self.r[0x2FC4]:
            self.cave_remove(slot, o)
        elif self.maze_wall(x - 32, y):
            if not vy:
                put(o, 32, 0)
                put(o, 34, 256 if self.tick & 1 else -256)
                put(o, 50, 8)
            elif self.maze_wall(x, y + (-24 if vy & 32768 else 24)):
                put(o, 34, -vy)
        elif word(o, 50):
            elapsed(o, 50)
        else:
            put(o, 32, -512)
            put(o, 34, 0)
