"""Native single-player life cycle, beginning on the first launch tick."""

from pathlib import Path
from zlib import decompress
from .opening import Opening, REGIONS
from .force import put, word
from . import object_pool
from .heavy import elapsed


class StageOne(Opening):
    first = 247
    last = float("inf")

    def __init__(self, rom, protected=False):
        self.protected = protected
        super().__init__(rom)
        self.actors.routes.update(
            {
                0xF84E: self.shield,
                0xF877: self.clear_end,
                0x26CD: self.explode_ship,
                0x23C0: self.park_ship,
                0x135C: self.ready,
                0x1379: self.ready,
                0x27C8: self.game_over_sign,
                0x2750: self.retire_after_credits,
            }
        )

    def reset(self):
        super().reset()
        self.game_over = False
        hud = self.video[0x10000:0x10200]
        data = decompress(
            (Path(__file__).resolve().parents[1] / "assets" / "launch.dat").read_bytes()
        )
        for addr, n in REGIONS:
            self.mem_write(addr, data[:n])
            data = data[n:]
        self.video[0x10000:0x10200] = hud
        self.video[0x11000:] = bytes(len(self.video) - 0x11000)
        self.scroll = [0, 1]
        self.columns = [None, None]
        self.tiles(*self.scroll)
        self.playfield = (0, 0, 1, 0)
        self.status = (0, 144, 1, 0)
        self.sprites = self.video[:1024]

    def shield(self, slot, o):
        self.r[0x2FC6] = 1
        if elapsed(o, 16):
            self.r[0x2FC6] = 0
            object_pool.recycle(self.r, slot)

    def clear_end(self, slot, o):
        if elapsed(o, 16):
            self.r[0x2FC4] = 0
            object_pool.recycle(self.r, slot)

    def explode_ship(self, slot, o):
        r = self.r
        p = word(o, 48)
        art = self.actors.table(p)
        if art == 0x1362 and word(r, 0) == 0x10FA:
            if word(o, 50) == 3 and word(r, self.lives_at) == 1:
                self.actors.sound(34)
                self.actors.boss_part(0xFF20, 0x23C8, ((4, 512), (8, 272), (16, 2)), 97)
            if word(o, 50) == 2:
                r[0x2FC0] = 255
                r[16] = 0
        self.actors.draw(o, art, fixed=0x3C0)
        if not elapsed(o, 50):
            return
        delay = self.actors.table(p + 2)
        if delay:
            put(o, 50, delay)
            put(o, 48, p + 4)
            return
        if word(r, 0) != 0x10FA:
            r[16] = 0
        self.actors.sound(
            self.rom.program[0x18C0C + r[0x2FC5]] if r[0x2F44 + self.side] else 32
        )
        r[0x2F44 + self.side] = 1
        self.actors.release(o[6])
        self.blackout()
        put(o, 0, 0x1FC0)

    def blackout(self):
        for bank in range(15):
            self.actors.fade(0x2DF4, bank, 0, 0)

    def park_ship(self, slot, o):
        o[2:32] = bytes(30)
        for fixed in (0x3C0, 0x3C8):
            self.actors.draw(o, 0x26FE, fixed=fixed)
        if word(self.r, 0) not in (0x10FA, 0xA8B) or not self.r[16]:
            return
        o[34:64] = bytes(30)
        self.mem_write(0xD0060, self.actors.gauges[0])
        put(o, 4, 432)
        put(o, 8, 256)
        o[6] = self.actors.palette(2)
        o[20] = 20
        if self.r[16] == 2:
            o[12] = self.actors.palette(9)
            for k, value in ((4, 288), (8, 272), (16, 0x10C2), (0, 0x1F3D)):
                put(o, k, value)
            return
        put(o, 0, 0x2027)
        self.actors.flight(slot, o)

    def ready(self, slot, o):
        if word(o, 0) == 0xF5C:
            o[6] = self.actors.palette(97)
            put(o, 4, 512)
            put(o, 8, 272)
            put(o, 0, 0xF79)
            put(o, 16, 128)
        elif elapsed(o, 16):
            self.actors.remove(slot)
        elif word(o, 16) >= 80 or word(o, 16) < 48:
            self.actors.draw(o, 0xB3E, 2)
            self.actors.draw(o, 0xB4A, 3)

    def retire_after_credits(self, slot, o):
        self.actors.sound(
            self.rom.program[0x18C0C + self.r[0x2FC5]]
            if self.r[0x2F44 + self.side]
            else 32
        )
        self.r[0x2F44 + self.side] = 1
        self.actors.release(o[6])
        self.blackout()
        put(o, 0, 0x1FC0)

    def game_over_sign(self, slot, o):
        for art, n in ((0x1180, 3), (0x1192, 3), (0x11A4, 2)):
            self.actors.draw(o, art, n)
        if elapsed(o, 16):
            self.actors.remove(slot)

    def respawn(self):
        r = self.r
        self.life_icons()
        distance = word(r, self.lives_at + 6)
        ptr = 0xB993
        while self.actors.table(ptr) != distance:
            ptr += 4
        put(r, 0x2EFE, ptr)
        p = 0x87FA + 14 * (self.actors.table(ptr + 2) & 31)
        r[0x2FC0:0x2FC5] = bytes(5)
        r[0x2F4A] = 0
        put(r, 0x2F4B, distance)
        r[0x2F2D] = r[0x2F42 + self.side]
        r[0x2FCD] = (self.actors.table(p + 12) & 255) + 8 * bool(r[0x2F2D])
        r[0x2FC5] = (self.actors.table(p + 10) >> 8) & 15
        self.scroll = [0, 0]
        self.columns = [None, None]
        for i in range(2):
            self.map_start[i] = self.actors.table(p + 2 + 2 * i) // 10 * 8
            put(r, 0x2EEC + 8 * i, self.actors.table(p + 6 + 2 * i))
        self.tiles(0, 0)
        self.actors.sound(self.rom.program[0x18C02 + r[0x2FC5]])
        for priority in (0xFFFE, 256):
            self.actors.boss_part(priority, 0xF44E, ((16, 128),))
        r[0x2FC6] = 1
        r[16] = 1
        put(r, 0, 0x10FA)
        source = self.actors.table(0x8C20 + 2 * (self.actors.table(p + 10) & 15))
        self.load_colours(source)

    def load_colours(self, source):
        """$5941 fades scenery while restoring the status palette immediately."""
        for bank in range(15):
            self.actors.fade(0x2DF4, bank, self.actors.table(source + 2 * bank), 3)
        put(self.r, 0x2EA8, 0x801F)
        put(self.r, 0x2EAC, 0)
        put(self.r, 0x2EB0, 3)

    def lifecycle(self):
        r = self.r
        if self.protected:
            r[0x2FC6] = 1
        state = word(r, 0)
        if state == 0x10FA:
            if not r[16]:
                r[0x2FC3] = r[0x2FC4] = 1
                put(r, 0, 0x11BB)
                put(r, 30, 95 + (192 if word(r, self.lives_at) == 1 else 0))
        elif state == 0x11BB:
            if elapsed(r, 30):
                put(r, 30, 63)
                put(r, 0, 0x11CC)
        elif state == 0x11CC:
            if word(r, 30) == 48:
                self.blackout()
            r[0x2FC0] = 0
            if elapsed(r, 30):
                put(r, 0x2EFE, 0xC5DF)
                self.load_colours(0x8C50)
                self.actors.sound(0)
                r[0x2EC0:0x2ED0] = bytes(16)
                r[0x2EEC:0x2EFC] = bytes(16)
                self.scroll = [0, 0]
                self.video[0x10200:0x14000] = b"\xa0\x0f\0\0" * 3968
                self.video[0x18000:0x1C000] = b"\xa0\x0f\0\0" * 4096
                if elapsed(r, self.lives_at):
                    put(r, 0, 0x124F)
                    put(r, 30, 63)
                else:
                    put(r, 0, 0xF03)
        elif state == 0xF03:
            self.actors.boss_part(0xFF20, 0xF5C)
            put(r, 30, 64)
            put(r, 0, 0xFA1)
        elif state == 0xFA1:
            if elapsed(r, 30):
                put(r, 0, 0xFB0)
        elif state == 0xFB0:
            self.respawn()
        elif state == 0x124F:
            if elapsed(r, 30):
                self.game_over = True
        return not r[0x2FC0]


class TwoStages(StageOne):
    """Shared stage changes and tally distances for both loops."""

    finish_at = 0x1F7F

    @property
    def score_at(self):
        stage = (self.r[0x2FCD] - 1) % 8 + 1
        if stage == 8:
            return 65536
        if stage == 7:
            return 0x53FE
        if stage == 6:
            return 0x497E
        if stage == 5:
            return 0x3EFE
        if stage == 4:
            return 0x347E
        if stage == 3:
            return 0 if self.actors.ship_tally else 65536
        return 0x1F7E if stage == 2 else 0x14FE

    def __init__(self, rom, protected=False):
        super().__init__(rom, protected)
        self.actors.change_stage = self.change_stage
        self.actors.cave_routes()
        self.actors.fleet_routes()
        self.actors.garden_routes()
        self.actors.snake_routes()
        self.actors.maze_routes()
        self.actors.works_routes()
        self.actors.bydo_routes()

    def change_stage(self, index):
        """$F41B sets up the new maps without replacing live player objects."""
        r = self.r
        p = 0x87FA + 14 * index
        table = self.actors.table
        put(r, self.lives_at + 6, table(p))
        put(r, 0x2F4B, table(p))
        r[0x2F4A] = 0
        for i in range(2):
            put(r, 0x2EEC + i * 8, table(p + 6 + 2 * i))
        self.columns = [None, None]
        self.fill_tick = self.number
        self.scroll = [0, 0]
        r[0x2FC1] = r[0x2FBF] = 0
        r[0x2EC0:0x2ED0] = bytes(16)
        for i in range(2):
            self.map_start[i] = table(p + 2 + i * 2) // 10 * 8
            put(r, 0x2EF0 + 8 * i, 0)
        colour = table(p + 10)
        source = table(0x8C20 + 2 * (colour & 15))
        self.load_colours(source)
        r[0x2FC5] = (colour >> 8) & 15
        self.actors.sound(
            self.rom.program[0x18C02 + r[0x2FC5]] if r[0x2F44 + self.side] else 31
        )
        r[0x2FCD] = (table(p + 12) & 255) + 8 * bool(r[0x2F2D])
        self.actors.boss_part(0xFFFE, 0xF44E, ((16, 128),))
        r[0x2FC6] = 1
