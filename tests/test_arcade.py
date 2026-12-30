"""World cabinet traces counted from power-on tick zero."""

from copy import deepcopy
import os
import unittest
from game.arcade import Arcade
from game.rom import Rom
from game.force import word


class ArcadeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))

    def test_rotation_and_gun_counter(self):
        g = Arcade(self.rom)
        starts = {
            674: (4, 0x3980),
            3284: (2, 0x3A00),
            6008: (3, 0x3A80),
            7205: (4, 0x3980),
            9782: (2, 0x3A00),
            12506: (3, 0x3A80),
        }
        ends = []
        for tick in range(14383):
            g.tick(0x81 if word(g.r, 0) == 0xA8B else 0)
            if tick in starts:
                self.assertEqual((g.r[0x2FCD], word(g.r, 0x3088)), starts[tick])
                self.assertEqual(word(g.r, 0x308A), 0)
            if word(g.r, 0) == 0xAE7 and word(g.r, 30) == 32:
                ends.append((tick, word(g.r, 0x308A)))
            if tick in (6296, 12794):
                slot, old, new, end = (
                    (0x940, 212, 4, 1828) if tick == 6296 else (0xAC0, 4, 212, 433)
                )
                self.assertEqual(word(g.r, slot) + 1024, 0xCFEF)
                self.assertEqual(g.r[slot + 16], old)
                experiment = deepcopy(g)
                experiment.r[slot + 16] = new
                for age in range(289, 2049):
                    experiment.tick()
                    if word(experiment.r, 0) != 0xA8B:
                        break
                self.assertEqual(age, end)
        self.assertEqual(
            ends,
            [
                (2520, 1846),
                (5244, 1960),
                (6441, 433),
                (9018, 1813),
                (11742, 1960),
                (14382, 1876),
            ],
        )

    def test_credit_during_display_and_playback(self):
        for coin in (250, 500, 1000, 2620, 4150, 6160):
            g = Arcade(self.rom)
            for tick in range(coin + 570):
                g.tick(
                    panel=(
                        4
                        if coin <= tick < coin + 5
                        else int(coin + 45 <= tick < coin + 50)
                    )
                )
            self.assertFalse(g.waiting)
            self.assertEqual(
                (g.credits, g.r[0x2F32], g.r[0x2FCD], word(g.r, 32)), (0, 3, 1, 0x2027)
            )

    def test_bad_checksum_stops_before_title(self):
        rom = deepcopy(self.rom)
        rom.program = bytearray(rom.program)
        rom.program[0] ^= 1
        g = Arcade(rom)
        for _ in range(250):
            g.tick()
        self.assertEqual(g.video[0x11C70:0x11C88:4], b"ROM\0NG")
        self.assertEqual(word(g.r, 0), 0)
