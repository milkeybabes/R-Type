"""Campaign route into the first ending."""

from copy import deepcopy
import os
import unittest
from game.cabinet import Cabinet, attack_input, bydo_input
from game.rom import Rom
from game.force import word
from game.video import render

ENTRY = 58188


class NativeBydo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))
        cls.entry = Cabinet(cls.rom, True, through_eight=True)
        while cls.entry.number < ENTRY:
            cls.entry.works_step(ENTRY)

    def test_handover(self):
        g = self.entry
        self.assertEqual((g.r[0x2FCD], g.score, g.map_start), (8, 328100, [2832, 3648]))
        self.assertEqual(
            [word(g.r, p) for p in (0x2F38, 0x2EEC, 0x2EF4, 0x2EFE)],
            [0x5400, 128, 128, 0xC51B],
        )

    def test_force(self):
        g = deepcopy(self.entry)
        for t in range(1, 8394):
            g.bydo_step()
            if t == 3072:
                self.assertEqual(
                    [word(g.r, k) for k in (0x2EEC, 0x2EF4, 0x2F4B)], [0, 0, 0x5A00]
                )
            if t in (4148, 4149, 5427, 5428):
                self.assertEqual(word(g.r, 0x8B8), t - 4148)
            if t == 5428:
                self.assertEqual(
                    (word(g.r, 0x880), word(g.r, 0x8B0), g.score), (0xC1EB, 384, 374700)
                )
            if t == 6699:
                self.assertEqual((word(g.r, 0x2EC5), word(g.r, 0x2EBE)), (240, 0))
            if t == 8075:
                self.assertEqual(word(g.r, 0x2EBE), 144)
        self.assertTrue(g.completed)
        self.assertEqual((g.r[0x2FCD], word(g.r, 0x2F38)), (9, 0x6C0))
        g.tick()
        self.assertTrue(g.waiting)

    def test_early_launch(self):
        g = deepcopy(self.entry)
        for t in range(1, 4196):
            g.tick(bydo_input(ENTRY + t, 4100))
        self.assertEqual((word(g.r, 100), word(g.r, 0x8B8)), (570, 0))

    def test_expiry(self):
        g = deepcopy(self.entry)
        for t in range(1, 11222):
            g.tick(128 if (t + ENTRY) % 12 < 6 else 0)
            if t == 8256:
                self.assertEqual((word(g.r, 0x8B8), word(g.r, 0x8B0)), (0, 384))
        self.assertTrue(g.completed)
        self.assertEqual(g.score, 400100)

