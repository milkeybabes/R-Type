"""The battleship is plane B. Its fittings are scheduled from the hull origin."""

from .force import word, put
from . import object_pool
from .heavy import elapsed
from .geometry import contact
from .damage import resolve
from .fleet_tables import replace_panel
from .deck_guns import DeckGuns
from .deck_weapons import DeckWeapons
from .ship_core import ShipCore

# Entry point -> panel descriptor and collision parity, $CA56 and $CDA0.
PANEL_LAYOUT = {
    0xCA56: (0x7302, 0),
    0xCA62: (0x7322, 1),
    0xCA6E: (0x7366, 0),
    0xCA7A: (0x737E, 1),
    0xCA86: (0x7398, 0),
    0xCA92: (0x73AC, 1),
    0xCA9E: (0x73C6, 0),
    0xCAAA: (0x73F6, 1),
    0xCAB6: (0x7426, 0),
    0xCAC2: (0x7446, 1),
    0xCACE: (0x7466, 0),
    0xCADA: (0x7486, 1),
    0xCAE6: (0x74A6, 0),
    0xCAF2: (0x74F6, 1),
    0xCAFE: (0x753A, 0),
    0xCB0A: (0x756C, 1),
    0xCB16: (0x75B0, 0),
    0xCB22: (0x75F0, 1),
    0xCB2E: (0x761C, 0),
    0xCB3A: (0x7644, 1),
    0xCB46: (0x766A, 0),
    0xCB52: (0x769A, 1),
    0xCB5E: (0x76D2, 0),
    0xCB6A: (0x76F2, 1),
    0xCB76: (0x7712, 0),
    0xCB82: (0x7738, 1),
    0xCB8E: (0x776A, 0),
    0xCDA0: (0x7890, 1),
    0xCDAC: (0x78B0, 0),
    0xCDB8: (0x78E8, 1),
    0xCDC4: (0x7910, 0),
}


class Fleet(DeckGuns, DeckWeapons, ShipCore):
    ship_tally = False

    def fleet_routes(self):
        for fn, pcs in [
            (self.ship_core, (0xE0C0, 0xE0E6, 0xE125, 0xE18A, 0xE1F4, 0xE344, 0xE395)),
            (self.core_shrapnel, (0xE460, 0xE4D9)),
            (self.deck_collapse, (0xE2C9,)),
            (self.deck_battery, (0xD79E, 0xD7C9, 0xD8CD, 0xD918, 0xEAAB, 0xEAC0)),
            (
                self.deck_hatch,
                (0xDCB7, 0xDCC4, 0xDCD1, 0xDCDE, 0xDD0E, 0xDE49, 0xDEC8, 0xDF02),
            ),
            (
                self.deck_heavy,
                (
                    *range(0xD996, 0xD9D8, 13),
                    0xDA08,
                    0xDB1D,
                    0xDB89,
                    0xDBB9,
                    0xDC07,
                    0xDC92,
                ),
            ),
            (self.deck_mount, (0xD3E9, 0xD495, 0xD4FF, 0xD588, 0xD644, 0xD68F)),
            (self.sail, (0xC8BC, 0xC97D, 0xC9E8)),
            (
                self.deck_laser,
                (
                    0xCFEF,
                    0xD01B,
                    0xD1ED,
                    0xD29F,
                    0xD2EA,
                    0xD36C,
                    0xD37C,
                    0xD38C,
                    0xD39C,
                ),
            ),
            (
                self.deck_gun,
                (
                    0xE66A,
                    0xE677,
                    0xE6AA,
                    0xE529,
                    0xE557,
                    0xDF63,
                    0xDF70,
                    0xDF7D,
                    0xDF8A,
                    0xDFB5,
                ),
            ),
            (
                self.armour_panel,
                (
                    *range(0xCA56, 0xCB8F, 12),
                    0xCBC3,
                    0xCC46,
                    0xCCD6,
                    0xCD28,
                    0xCDA0,
                    0xCDAC,
                    0xCDB8,
                    0xCDC4,
                    0xCDF9,
                    0xCE84,
                    0xCF14,
                    0xCF66,
                ),
            ),
        ]:
            self.routes.update(dict.fromkeys(pcs, fn))

    def start_fleet(self):
        """$C86E. The origin uses inverted Y, centred at 240."""
        dy, dx, n = self.program[0x16F8A:0x16F8D]
        p = self.boss_part(
            0xFF00,
            0xC4BC,
            (
                (4, 0),
                (8, 240),
                (34, dy),
                (32, dx),
                (20, n),
                (18, 0x6F8D),
                (50, 0),
                (62, 0),
                (48, 0x6CE0),
            ),
        )
        if p:
            self.r[p + 3] = self.r[p + 7] = 0

    def carry_deck(self, o):
        self.scroll_object(o, 1)
        put(o, 8, word(o, 8) + word(self.r, 0x2ED6))

    def sail(self, slot, o):
        """Move with the last latched delta, then set rates for the next tick."""
        r = self.r
        if word(o, 0) == 0xC5E8:
            # $C9E8 calls the descriptor directly. Leave the event reader
            # intact so it consumes any outstanding stop records in order.
            if elapsed(o, 48):
                self.ship_tally = False
                self.change_stage(7)
                object_pool.recycle(r, slot)
            elif word(o, 48) == 1 and not getattr(self, "through_four", False):
                self.ship_tally = 2
            return
        leaving = word(o, 0) == 0xC57D
        if not leaving:
            age = word(o, 50) + 1
            put(o, 50, age)
            if age == 0x1180:
                self.stage_cue()
            if age == 0x12C0:
                self.sound(25)
            self.carry_deck(o)
            for k, p in ((32, 0x2EF4), (34, 0x2EF8)):
                v = ((o[k] ^ 128) - 128) * 16
                r[p : p + 3] = v.to_bytes(3, "little", signed=True)
            # A single release is allowed even if several entries are already due.
            ptr = word(o, 48)
            distance = (-word(o, 4)) & 65535
            # $C9FB only replaces AL. Preserve the high byte left by $CA1F.
            high = distance & 0xFF00
            if distance >= self.table(ptr):
                y = word(o, 8) + self.table(ptr + 4)
                if self.boss_part(
                    self.table(ptr + 8),
                    self.table(ptr + 6),
                    ((4, self.table(ptr + 2)), (8, y), (62, slot)),
                ):
                    high = y & 0xFF00
                    put(o, 48, ptr + 10)
            done = o[62]
            if done:
                self.deck_priority(0x9D02, 256)
            elif elapsed(o, 20):
                p = word(o, 18)
                dy, dx, n = self.program[65536 + p : 65539 + p]
                put(o, 34, high + dy)
                put(o, 32, high + dx)
                done = n == 128
                if not done:
                    put(o, 20, n)
                    put(o, 18, p + 3)
            if done:
                r[0x2FC6] = 1
                r[0x2EEC:0x2EF0] = bytes(4)
                self.stage_cue()
                self.sound(27)
                put(o, 0, 0xC57D)
                put(o, 52, 384)
                return
        if r[0x2FC4]:
            self.sound(
                self.program[0x18C0C + r[0x2FC5]] if r[0x2F44 + bool(r[0x2F20])] else 32
            )
            r[0x2F44 + bool(r[0x2F20])] = 1
            self.sound(26)
            r[0x2EEC:0x2EFC] = bytes(16)
            object_pool.recycle(r, slot)
            return
        if leaving:
            r[0x2EF4:0x2EFC] = bytes(4) + (-64).to_bytes(4, "little", signed=True)
            if elapsed(o, 52):
                self.ship_tally = 1
                put(o, 48, 448)
                self.enter_score()
                put(o, 0, 0xC5E8)
            elif word(o, 52) == 112:
                self.heart_fade(3)
            elif word(o, 52) == 64:
                self.sound(self.program[0x18C0C + r[0x2FC5]])
                self.sound(26)
                self.sound(28)
                r[0x2FC1] = 255

    def deck_priority(self, start, count):
        for p in range(start, start + 4 * count, 4):
            self.write(0xD0000 + p, bytes([self.read(0xD0000 + p, 1)[0] & 15, 0]))

    def deck_init(self, o, life, colour, state):
        o[31] = 0
        o[47] = life
        o[6] = self.palette(colour)
        o[60] = self.palette(85)
        o[61] = 0
        put(o, 0, state)

    def deck_draw(self, o, art, n=1):
        flash = None
        if o[61]:
            o[61] -= 1
            if self.tick & 1:
                flash = o[60]
        self.draw(o, art, n, palette=flash)

    def deck_hit(self, slot, o, edges, lock=True):
        old = o[31]
        resolve(o, slot, self.r, self.edges(edges), self.tick, lock=lock)
        if o[31] != old:
            o[61] = 5
            self.sound(86)
        return o[31] >= o[47]

    def sinking(self, o):
        return word(self.r, word(o, 62) + 62) != 0

    def armour_panel(self, slot, o):
        """Test alternating panels and patch the hull after four delayed bursts."""
        pc = word(o, 0) + 1024
        if pc in (0xCD28, 0xCF66):
            self.carry_deck(o)
            if elapsed(o, 16):
                put(o, 0, 0xE7B6)
            return
        if pc in (0xCC46, 0xCE84):
            for dx, dy, delay in ((4, 0, 2), (24, -32, 3), (24, -3, 6), (6, -29, 9)):
                if not self.boss_part(
                    0xF000,
                    0xC928 if pc == 0xCC46 else 0xCB66,
                    ((4, word(o, 4) + dx), (8, word(o, 8) + dy), (16, delay)),
                ):
                    break
            put(o, 20, 10)
            put(o, 0, 0xC8D6 if pc == 0xCC46 else 0xCB14)
            return
        self.carry_deck(o)
        if pc in (0xCCD6, 0xCF14):
            if elapsed(o, 20):
                self.sound(82)
                replace_panel(
                    self.write,
                    self.program,
                    65536 + word(o, 16),
                    self.offsets(word(o, 4), word(o, 8))[1],
                )
                self.points(0x86FC, 0)
                object_pool.recycle(self.r, slot)
            return
        hatch = pc >= 0xCDA0
        if pc not in (0xCBC3, 0xCDF9):
            p, o[60] = PANEL_LAYOUT[pc]
            put(o, 18, self.table(p))
            put(o, 56, self.table(p + 2))
            put(o, 58, self.table(p + 4))
            put(o, 16, p + 6)
            o[31] = o[61] = 0
            o[47] = 12
            put(o, 0, 0xC9F9 if hatch else 0xC7C3)
        if self.tick & 1 == o[60]:
            resolve(
                o,
                slot,
                self.r,
                self.edges(word(o, 18)),
                self.tick,
                lock=False,
                ship=False,
                panel="hatch" if hatch else "armour",
            )
        if o[31] >= 12 or self.sinking(o):
            if hatch:
                put(self.r, word(o, 32) + 38, 1)
            put(o, 20, 16)
            put(o, 0, 0xCA84 if hatch else 0xC846)
            return
        if o[31] != o[61]:
            o[61] = o[31]
            p = self.boss_part(0xF000, 0xE7BE)
            if p:
                put(self.r, p + 4, word(o, 4) + word(o, 56) + (self.random_word() & 15))
                put(self.r, p + 8, word(o, 8) + word(o, 58) - (self.random_word() & 15))
        if self.r[0x2FC4] or word(o, 4) < (320 if hatch else 272):
            object_pool.recycle(self.r, slot)

    def ship_contact(self, o, table, value=1):
        if (
            not self.r[87]
            and contact(word(o, 4), word(o, 8), self.edges(table), self.r, 86)[0]
        ):
            self.r[87] = value
