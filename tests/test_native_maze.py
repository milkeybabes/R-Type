"""Stage 6 from the live campaign, including both ways out of the cloud."""

from copy import deepcopy
import os
import unittest
from game.cabinet import Cabinet, attack_input
from game.rom import Rom
from game.force import word, put
from game.video import render
from game.maze_tables import machine_contact


class NativeMaze(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))
        cls.snakes = Cabinet(cls.rom, True, through_six=True)
        while cls.snakes.number < 32433:
            cls.snakes.snake_step()
        cls.entry = deepcopy(cls.snakes)
        while cls.entry.number < 40824:
            cls.entry.maze_step()

    def test_entry(self):
        g = self.entry
        self.assertEqual(
            (g.r[0x2FCD], word(g.r, 0x2F38), g.score, g.map_start),
            (6, 0x3F00, 154600, [2064, 2592]),
        )
        self.assertEqual(
            [word(g.r, p) for p in (0x2EEC, 0x2EF4, 0x2EFE)], [128, 256, 0xC06B]
        )

    def test_armour_in_live_ram(self):
        # Saving a memoryview slice alone would let the armour take damage.
        for x, damage in [(500, 0), (534, 1)]:
            ram = bytearray(0x640)
            o = memoryview(ram)[0x600:]
            put(o, 4, 500)
            put(o, 8, 250)
            o[47] = 10
            ram[0x177] = 1
            for i, v in enumerate((x - 1, x + 1, 249, 251), 1):
                put(ram, 0x176 + 2 * i, v)
            machine_contact(self.rom.program, o, 0x600, ram, 1)
            self.assertEqual((o[31], ram[0x177]), (damage, 0))

    def test_turn_room_and_tally(self):
        g = deepcopy(self.entry)
        for f in range(40825, 48650):
            g.tick(128 if f % 12 < 6 else 0)
            if f in (44992, 44993):
                self.assertEqual(g.r[0x660], int(f == 44993))
            if f == 44993:
                self.assertEqual((word(g.r, 0x644), word(g.r, 0x648)), (640, 344))
                self.assertEqual(
                    [
                        word(g.mem_read(addr, 2), 0) & 4095
                        for addr in (0xD13E0, 0xD14E0, 0xD16E0)
                    ],
                    [4000, 4000, 1000],
                )
            if f in (46192, 46193, 46292, 47692, 48240):
                self.assertEqual(word(g.r, 0xF92), f - 46192)
                self.assertEqual(
                    word(g.r, 0xF90),
                    {
                        46192: 0xC5E3,
                        46193: 0xC5E7,
                        46292: 0xC5EB,
                        47692: 0xC623,
                        48240: 0xC623,
                    }[f],
                )
                self.assertEqual(word(g.r, 0x2F4B), 0x497C)
            if f == 48240:
                self.assertEqual(word(g.r, 0xFB0), 144)
            if f == 48384:
                self.assertEqual(word(g.r, 0x2EEC), 128)
        self.assertTrue(g.completed)
        self.assertEqual(g.score, 170100)
        g.tick()
        self.assertTrue(g.waiting)

    def test_restart(self):
        g = deepcopy(self.entry)
        while g.number < 45000:
            g.maze_step(45000)
        lives = g.r[0x2F32]
        g.protected = False
        g.r[0x2FC6] = 0
        g.r[87] = 1
        for _ in range(246):
            g.tick()
        self.assertEqual(
            (g.r[0x2F32], word(g.r, 0x2F4B), g.map_start),
            (lives - 1, 0x4540, [2264, 2592]),
        )

    def test_cloud_retreat(self):
        g = deepcopy(self.snakes)
        for f in range(32434, 49400):
            g.tick()
            if f == 41574:
                self.assertEqual((g.r[0x2FCD], g.score), (6, 124400))
        self.assertTrue(g.completed)
        self.assertEqual(g.score, 128700)

