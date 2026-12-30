"""Play both loops from coin-in with the World program and no CPU dependency."""

from copy import deepcopy
import os
import unittest
from game.cabinet import Cabinet, bonus_input
from game.rom import Rom
from game.force import word


class SecondLoop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))
        cls.start = Cabinet(cls.rom, True, second_loop=True)
        while cls.start.waiting or cls.start.number < 66581:
            cls.start.bonus_step()

    def test_handover(self):
        g = deepcopy(self.start)
        self.assertFalse(g.completed)
        self.assertEqual(
            (g.score, g.r[0x2FCD], word(g.r, 0x2F4B), g.r[0x2F42]), (374700, 9, 1728, 1)
        )
        for _ in range(4):
            g.tick()
        self.assertEqual(g.r[0x2F2E], 2)
        self.assertEqual(g.mem_read(0xD012C, 16), self.rom.program[0x18734:0x18744])

    def test_rank(self):
        for loop, dip, power, rank in [
            (0, 0, 0, 0),
            (0, 1, 0, 1),
            (0, 1, 2, 2),
            (1, 0, 0, 2),
            (1, 1, 1, 2),
            (1, 0, 2, 3),
            (1, 1, 3, 3),
        ]:
            g = deepcopy(self.start)
            g.r[0x2F2D] = loop
            g.r[0x2045] = dip * 8
            g.r[62] = power
            g.tick()
            self.assertEqual(g.r[0x2F2E], rank)
            o = bytearray(64)
            g.actors.gun(o, 0x30)
            self.assertEqual(
                (word(o, 42), word(o, 44)),
                [(128, 192), (64, 128), (48, 88), (40, 72)][rank],
            )

    def test_life(self):
        g = deepcopy(self.start)
        for _ in range(800):
            g.tick()
        lives = g.r[0x2F32]
        g.protected = False
        g.r[0x2FC6] = 0
        g.r[87] = 1
        for _ in range(246):
            g.tick()
        self.assertEqual(
            (g.r[0x2F32], g.r[0x2FCD], g.r[0x2F2D], word(g.r, 0x2F4B)),
            (lives - 1, 9, 1, 0x6C0),
        )

    def test_game_over(self):
        g = deepcopy(self.start)
        stages = {
            10891: 10,
            19334: 11,
            29702: 12,
            41730: 13,
            49543: 14,
            57369: 15,
            66907: 16,
        }
        for t in range(1, 78515):
            g.tick(bonus_input(g.number + 1))
            if t in stages:
                self.assertEqual(g.r[0x2FCD], stages[t])
            if t == 78098:
                self.assertEqual((g.r[0x2F42], g.r[0x2F32]), (2, 1))
            if t == 78099:
                self.assertEqual(g.r[0x2FC2], 255)
        self.assertTrue(g.game_over)
        self.assertEqual((g.number, g.score), (145095, 806100))
        g.tick()
        self.assertTrue(g.waiting)
        g.tick(0, 4)
        g.tick(0, 1)
        self.assertEqual((g.r[0x2F2D], g.score), (0, 0))
