"""Native Stage 5 regression from a coin start and an optional independent V30 run."""

from copy import deepcopy
import os
import unittest
from game.cabinet import Cabinet, attack_input
from game.rom import Rom
from game.force import word
from game.video import render


class NativeSnakes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))
        cls.entry = Cabinet(cls.rom, True, through_five=True)
        while cls.entry.number < 32433:
            cls.entry.snake_step()

    def test_entry(self):
        g = self.entry
        self.assertEqual(
            (g.r[0x2FCD], word(g.r, 0x2F38), g.score, g.map_start),
            (5, 0x3480, 111400, [1680, 2208]),
        )
        self.assertEqual(word(g.r, 0x2EFE), 0xBF2F)

    def test_chain_and_core(self):
        g = deepcopy(self.entry)
        checks = {
            32612: (0x1800, 0x799C),
            32622: (0x6C0, 0x7A1E),
            32704: (0x1340, 0x7AD9),
            32810: (0x1800, 0xE7BE),
            32811: (0x6C0, 0x7CD3),
            32941: (0x840, 0xE7BE),
            32942: (0x1840 + 36, 4),
            32943: (0x16C0 + 36, 8),
            32946: (0x1840, 0x7BFC),
            33016: (0x14C0, 0x7BBB),
            37802: (0x738, 37),
            38058: (0x732, 0x7D04),
            38059: (0x10C0, 0xB645),
            39435: (0x738, 12),
            39483: (0x738, 11),
            40302: (0x700, 0xB40A),
        }
        for f in range(32434, 40824):
            g.tick(128 if f % 12 < 6 else 0)
            if f in checks:
                addr, v = checks[f]
                self.assertEqual(word(g.r, addr), v, f"Tick {f}")
        self.assertTrue(g.completed)
        self.assertEqual(g.score, 154600)
        g.tick()
        self.assertTrue(g.waiting)

    def test_restart(self):
        g = deepcopy(self.entry)
        for f in range(32434, 36001):
            g.tick(128 if f % 12 < 6 else 0)
        lives = g.r[0x2F32]
        g.protected = False
        g.r[0x2FC6] = 0
        g.r[87] = 1
        for _ in range(246):
            g.tick()
        self.assertEqual(
            (g.r[0x2F32], word(g.r, 0x2F4B), g.map_start),
            (lives - 1, 0x3AC0, [1880, 2208]),
        )

    def test_retreat(self):
        g = deepcopy(self.entry)
        for f in range(32434, 41574):
            g.tick()
            if f == 41002:
                self.assertEqual(word(g.r, 0x1BC0), 0xB473)
        self.assertTrue(g.completed)
        self.assertEqual(g.score, 124400)

