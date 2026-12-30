"""Stage 7 handover, live tile edits and two endings."""

from copy import deepcopy
import os
import unittest
from game.cabinet import Cabinet, attack_input
from game.rom import Rom
from game.force import word
from game.video import render


class NativeWorks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))
        cls.entry = Cabinet(cls.rom, True, through_seven=True)
        while cls.entry.number < 48650:
            cls.entry.works_step()

    def test_entry(self):
        g = self.entry
        self.assertEqual((g.r[0x2FCD], g.score, g.map_start), (7, 170100, [2448, 3360]))
        self.assertEqual(
            [word(g.r, k) for k in (0x2F38, 0x2EEC, 0x2EF4, 0x2EFE)],
            [0x4980, 128, 96, 0xC257],
        )

    def test_restart(self):
        g = deepcopy(self.entry)
        while g.number < 52000:
            g.works_step(52000)
        lives = g.r[0x2F32]
        g.protected = False
        g.r[0x2FC6] = 0
        g.r[87] = 1
        for _ in range(246):
            g.tick()
        self.assertEqual(
            (g.r[0x2F32], word(g.r, 0x2F4B), g.map_start),
            (lives - 1, 0x4F00, [2624, 3360]),
        )

    def test_timeout(self):
        g = deepcopy(self.entry)
        for f in range(48651, 58188):
            g.tick(128 if f % 12 < 6 else 0)
            if f in (49309, 49325, 49333, 49349):
                self.assertEqual(
                    word(g.r, 0x9C0) + 1024,
                    {49309: 0x9071, 49325: 0x90B1, 49333: 0x90F4, 49349: 0x9131}[f],
                )
            if f == 53899:
                self.assertEqual(
                    [word(g.r, k) for k in (0x2EEC, 0x2EF4, 0x1990)], [0, 0, 736]
                )
            if f == 53931:
                self.assertTrue(all(x & 128 for x in g.mem_read(0xD1000, 512)[2::4]))
            if f == 54058:
                self.assertEqual(
                    [word(g.r, k) for k in (0x1070, 0xA44, 0xA60)],
                    [895, 480, 65536 - 528],
                )
            if f == 57611:
                self.assertEqual((word(g.r, 0x1980), word(g.r, 0x19B2)), (0xB950, 192))
        self.assertTrue(g.completed)
        self.assertEqual(g.score, 328100)
        g.tick()
        self.assertTrue(g.waiting)

    def test_press(self):
        g = deepcopy(self.entry)
        while g.number < 53899:
            g.works_step(53899)
        for f in range(53900, 57850):
            g.press_step()
            if f == 57273:
                self.assertEqual(
                    (g.r[0xE5F], g.r[0x19B1], word(g.r, 0xE40)), (85, 255, 0xBFE8)
                )
                self.assertTrue(all(n < 16 for n in g.mem_read(0xD1000, 8192)[2::4]))
        self.assertTrue(g.completed)
        self.assertEqual(g.score, 313100)

