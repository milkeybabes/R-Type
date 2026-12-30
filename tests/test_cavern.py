"""Standalone cavern checks."""

import os
import unittest
from copy import deepcopy

from game.cabinet import Cabinet
from game.force import word
from game.rom import Rom
from game.scoring import decimal
from game.video import render


class CavernTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))
        cls.entry = Cabinet(cls.rom, True, through_two=True)
        while cls.entry.number < 8820:
            cls.entry.cavern_step()

    def test_handover(self):
        g = self.entry
        self.assertEqual((g.number, g.r[0x2FCD], g.score), (8820, 2, 28800))
        self.assertEqual((word(g.r, 0x2F38), word(g.r, 0x2EFE)), (0x1500, 0xBC17))
        self.assertEqual((word(g.r, 0x2EEC), word(g.r, 0x2EF4)), (128, 64))
        self.assertEqual((g.r[51], g.r[62], word(g.r, 0x2F32)), (1, 2, 3))
        self.assertEqual(g.map_start, [528, 672])

    def test_bit_and_subtotal(self):
        g = deepcopy(self.entry)
        hits = []
        for f in range(8821, 17259):
            g.tick()
            if 14068 <= f <= 16488 and g.r[0x1BDF] > len(hits):
                hits.append(f)
            if f == 16488:
                self.assertEqual(g.score, 38600)
        self.assertEqual(hits, list(range(14553, 16474, 240)))
        self.assertEqual([decimal(g.r, k) for k in (0x2FD8, 0x2FDC)], [28800, 17800])
        self.assertEqual(g.score, 46600)
        self.assertTrue(g.completed)
        g.tick()
        self.assertTrue(g.waiting)

    def test_checkpoint(self):
        g = deepcopy(self.entry)
        while g.number < 12750:
            g.tick()
        g.protected = False
        g.r[0x2FC6] = 0
        g.r[87] = 1
        for _ in range(246):
            g.tick()
        self.assertEqual(word(g.r, 0x2F38), 0x1A40)
        self.assertEqual(word(g.r, 0x2F32), 2)
        self.assertEqual(g.map_start, [696, 840])
        self.assertEqual(word(g.r, 0), 0x10FA)

    def test_escape(self):
        g = deepcopy(self.entry)
        for f in range(8821, 20470):
            g.tick(4 if f < 8900 else 0)
        self.assertTrue(g.completed)
        self.assertEqual(g.r[0x2FCD], 2)
        self.assertEqual(g.calls[0xA923], 0)

