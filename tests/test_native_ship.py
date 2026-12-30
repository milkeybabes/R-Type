"""Stage 2 handover, a restart, a core kill and both timeout traces."""

from copy import deepcopy
import os
import unittest
from game.cabinet import Cabinet, attack_input
from game.rom import Rom
from game.force import word
from game.scoring import decimal
from game.video import render


class NativeShip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))
        cls.entry = Cabinet(cls.rom, True, through_three=True)
        while cls.entry.number < 17259:
            cls.entry.cavern_step(17259)

    def test_handover(self):
        g = self.entry
        self.assertEqual((g.r[0x2FCD], word(g.r, 0x2F38), g.score), (3, 0x1F80, 46600))
        self.assertEqual(g.map_start, [912, 1056])
        self.assertEqual([word(g.r, k) for k in (0x2EEC, 0x2EF4)], [128, 128])
        self.assertEqual([g.r[51], g.r[62]], [1, 2])

    def test_approach_and_restart(self):
        g = deepcopy(self.entry)
        while g.number < 17644:
            g.tick()
        self.assertEqual(word(g.r, 0x13C0 + 48), 0x6CFE)
        self.assertEqual(word(g.r, 0x1380), 0xE2AA)
        self.assertEqual(word(g.r, 0x15C0), 0xE277)
        g.protected = False
        g.r[0x2FC6] = 0
        g.r[87] = 1
        for _ in range(246):
            g.tick()
        self.assertEqual((word(g.r, 0x2F32), word(g.r, 0x2F4B)), (2, 0x1F80))

    def test_attack(self):
        g = deepcopy(self.entry)
        for f in range(17260, 22752):
            g.tick(attack_input(f))
            if f in (21393, 21889, 21919, 21920):
                self.assertEqual(
                    g.r[0x18DF], {21393: 12, 21889: 15, 21919: 19, 21920: 20}[f]
                )
        self.assertTrue(g.completed)
        self.assertEqual((g.score, decimal(g.r, 0x2FE0)), (74300, 27700))
        g.tick()
        self.assertTrue(g.waiting)

    def test_timeout(self):
        g = deepcopy(self.entry)
        for f in range(17260, 27627):
            g.tick()
            if f in (22507, 26795):
                self.assertEqual(word(g.r, 0x2F4B), 0x29C0)
        self.assertTrue(g.completed)
        self.assertEqual(g.score, 50700)

