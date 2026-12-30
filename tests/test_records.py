"""World single-player postgame checks."""

from copy import deepcopy
import os
import unittest
from game.arcade import Arcade
from game.rom import Rom
from game.force import put, word
from game.records import insert_score, TABLE, STRIDE


def bcd(value):
    return bytes.fromhex(f"{value:08d}")[::-1]


def advance(game, pc, limit=4000):
    for _ in range(limit):
        if word(game.r, 0) + 1024 == pc:
            return
        game.tick()
    raise AssertionError(f"Expected {pc:04X}, got {word(game.r,0)+1024:04X}")


class RecordsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))
        cls.entry = Arcade(cls.rom)
        cls.entry.score_demo()
        advance(cls.entry, 0x1A60)

    def setUp(self):
        self.g = deepcopy(self.entry)
        self.r = self.g.r

    def test_insertions(self):
        for score, rank in ((0, 0), (75000, 0), (75001, 10), (174500, 2), (9999999, 1)):
            g = Arcade(self.rom)
            g.seed()
            r = g.r
            old = r[TABLE : TABLE + 110]
            r[0x2F34:0x2F38] = bcd(score)
            neighbors = r[TABLE - 1], r[TABLE + 110]
            self.assertEqual(insert_score(r), rank)
            p = 11 * (rank - 1)
            expected = (old[:p] + bcd(score) + b" " * 7 + old[p:99]) if rank else old
            self.assertEqual(r[TABLE : TABLE + 110], expected)
            self.assertEqual((r[TABLE - 1], r[TABLE + 110]), neighbors)

    def test_edit_and_resume(self):
        g, r = self.g, self.r
        self.assertEqual((g.number, word(r, 8)), (1934, 4))
        # B, backspace, heart, space, end.
        for buttons in (
            1,
            0,
            128,
            0,
            2,
            0,
            2,
            0,
            64,
            0,
            2,
            0,
            2,
            0,
            2,
            0,
            2,
            0,
            2,
            0,
            2,
            0,
            128,
            0,
            2,
            0,
            2,
            0,
            2,
            0,
            128,
            0,
            2,
            0,
            128,
            0,
        ):
            g.tick(buttons)
        self.assertEqual(r[0x2F76:0x2F7D], b">      ")
        advance(g, 0x1C78)
        g.tick(panel=1)
        advance(g, 0x172A)
        g.tick(panel=4)
        g.tick(panel=4)
        g.tick()
        self.assertEqual(g.credits, 1)
        advance(g, 0x176E)
        while word(r, 20) == 18:
            g.tick()
        checkpoint = word(r, 0x2F38)
        g.tick(panel=1)
        self.assertEqual((g.credits, g.score, word(r, 0x2F32)), (0, 0, 4))
        self.assertEqual(r[0x2FD8:0x3018], bytes(64))
        g.tick()
        self.assertEqual(word(r, 0x2F32), 3)
        advance(g, 0x14FA)
        self.assertEqual(word(r, 0x2F4B), checkpoint)
        self.assertEqual(r[0x2F76:0x2F7D], b">      ")

    def test_repeat_and_seventh_letter(self):
        g, r = self.g, self.r
        for _ in range(12):
            g.tick(1)
        self.assertEqual(word(r, 14), 1)
        g.tick(1)
        self.assertEqual(word(r, 14), 2)
        for _ in range(7):
            g.tick(128)
            g.tick()
        self.assertEqual(r[0x2F76:0x2F7D], b"CAAAAAA")
        self.assertEqual(word(r, 0) + 1024, 0x1BD7)

    def test_timeout_and_second_credit(self):
        g, r = self.g, self.r
        advance(g, 0x1BD7)
        self.assertEqual(g.number, 1934 + 2048)
        advance(g, 0x172A)
        start = g.number
        advance(g, 0xB6C)
        self.assertEqual(g.number - start, 668)
        self.assertTrue(g.waiting)
        g.tick(panel=4)
        g.tick(panel=4)
        advance(g, 0x11E0)
        g.tick(panel=1)
        advance(g, 0x14FA)
        self.assertEqual((g.score, word(r, 0x2F32)), (0, 3))
        self.assertEqual(r[0x2F72:0x2F76], bcd(123450))

    def test_end_of_second_loop_and_no_continue_switch(self):
        for offset, value in ((0x2F42, 2), (0x2F2C, 16)):
            g = deepcopy(self.g)
            g.r[offset] = value
            g.tick(panel=1)
            advance(g, 0x1C78)
            g.tick(panel=1)
            self.assertEqual(word(g.r, 0) + 1024, 0x1658)
            g.tick()
            self.assertTrue(g.waiting)

    def test_continue_without_ranking(self):
        g, r = self.g, self.r
        r[0x2F34:0x2F38] = bytes(4)
        g.state(0x164F, 1)
        g.tick()
        self.assertEqual((word(r, 0) + 1024, word(r, 8)), (0x16E2, 0))
