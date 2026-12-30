"""Independent tests with a credit, three ships and a complete encounter."""

import os, unittest
from game.cabinet import Cabinet
from game.force import word


class CampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from game.rom import Rom

        cls.rom = Rom(os.getenv("RTYPE_ROM"))

    def test_credit_and_three_lives(self):
        game = Cabinet(self.rom)
        game.tick(0, 1)
        self.assertTrue(game.waiting)
        game.tick(0, 4)
        game.tick(0, 1)
        self.assertFalse(game.waiting)
        for f in range(248, 2722):
            game.tick()
            if f in (1003, 1645, 2287):
                self.assertEqual(word(game.r, 32), 0x22CD)
            if f in (1248, 1890):
                self.assertEqual(word(game.r, 0x2F4B), 0x6C0)
                self.assertEqual(word(game.r, 0x2F32), 2 if f == 1248 else 1)
        game.tick()
        self.assertTrue(game.waiting)

    def test_launch_and_boss(self):
        game = Cabinet(self.rom)
        game.tick(0, 4)
        game.tick(0, 1)
        for f in range(248, 8820):
            if f == 610:
                game.protected = True
            game.tick(128 if f >= 725 and f % 10 < 5 else 0)
            if f == 7224:
                self.assertEqual(game.calls[0x9D15], 1)
                self.assertEqual(game.calls[0xA435], 18)
            if f == 8133:
                self.assertEqual(game.score, 28800)
        self.assertTrue(game.completed)
        self.assertEqual(game.score, 28800)
        game.tick()
        self.assertTrue(game.waiting)
