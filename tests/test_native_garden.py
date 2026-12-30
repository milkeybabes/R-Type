"""Both battleship exits, live plane edits and the formation."""

from copy import deepcopy
import os
import unittest
from game.cabinet import Cabinet, attack_input
from game.rom import Rom
from game.force import word
from game.video import render


class NativeGarden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))
        cls.ship = Cabinet(cls.rom, True, through_four=True)
        while cls.ship.number < 21000:
            cls.ship.cavern_step(21000)

    def test_garden_shortcut_and_restart(self):
        g = deepcopy(self.ship)
        while g.number < 22752:
            g.garden_step()
        self.assertEqual((g.r[0x2FCD], g.score, g.map_start), (4, 74300, [1296, 1440]))
        for ptr in (0xBCF3, 0xBCF7, 0xBCFB, 0xBCFF, 0xBD03):
            self.assertEqual(word(g.r, 0x2EFE), ptr)
            g.tick()
        while g.number < 26000:
            g.tick()
        g.protected = False
        g.r[0x2FC6] = 0
        g.r[87] = 1
        for _ in range(246):
            g.tick()
        self.assertEqual(
            (word(g.r, 0x2F32), word(g.r, 0x2F4B), g.map_start),
            (2, 0x2F40, [1464, 1776]),
        )

    def test_timeout(self):
        g = deepcopy(self.ship)
        while g.number < 27627:
            g.tick()
        self.assertEqual((g.r[0x2FCD], word(g.r, 0x2EFE)), (4, 0xBCFF))
        while g.number < 40501 and not g.completed:
            g.tick()
        self.assertTrue(g.completed)
        self.assertEqual((g.number, g.score), (40501, 61400))

    def test_attack(self):
        g = deepcopy(self.ship)
        block = bytes.fromhex("f6 09 82 00")
        hole = bytes.fromhex("a0 0f 00 00")
        for f in range(21001, 32433):
            g.tick(attack_input(f) if f < 22752 else 128 if f % 12 < 6 else 0)
            if f in (25285, 25286, 25689, 25690):
                self.assertEqual(
                    g.mem_read(0xD1F1C, 4), hole if 25286 <= f < 25690 else block
                )
            if f in (24035, 24036):
                self.assertEqual(
                    g.mem_read(0xD1D3C, 4),
                    bytes.fromhex("a0 0f 81 00") if f == 24035 else block,
                )
            if f in (28124, 30097, 30122, 31910):
                self.assertEqual(
                    word(g.r, 0x18B0), {28124: 0, 30097: 4, 30122: 6, 31910: 7}[f]
                )
        self.assertTrue(g.completed)
        self.assertEqual(
            (g.score, g.actors.calls["built"], g.actors.calls["cut"]),
            (111400, 1332, 187),
        )
        g.tick()
        self.assertTrue(g.waiting)

