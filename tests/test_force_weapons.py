"""Exercise both docking sides and both powered rows of the selector."""

import os, unittest
from game.opening import Opening
from game.rom import Rom
from game.weapon_demo import prepare, LAST


class WeaponTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))

    def test_cycle(self):
        game = Opening(self.rom)
        for colour in (6, 0, 2, 6):
            game.cycle_weapon()
            for _ in range(30):
                game.tick()
            self.assertEqual(
                (game.force_status, game.r[60], game.r[62]), ("Front", colour, 3)
            )

    def test_powered(self):
        for rear, level, score in [
            (False, 3, 6800),
            (True, 3, 7000),
            (False, 2, 6600),
            (True, 2, 6800),
        ]:
            with self.subTest(rear=rear, level=level):
                game = Opening(self.rom)
                for f in range(725, LAST + 1):
                    keys = prepare(game.r, f, rear, level, True)
                    game.tick(keys)
                    if f == 800:
                        self.assertEqual(game.force_status, "Rear" if rear else "Front")
                self.assertEqual(game.score, score)
                for kind in ("straight", "diagonal", "yellow", "side_shot", "launch"):
                    self.assertGreater(game.actors.calls[kind], 0)
                self.assertEqual(bool(game.actors.calls["helix"]), level == 3)
