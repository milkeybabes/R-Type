"""Opening checkpoint, beam and Force tests."""

import os, unittest
from game.rom import Rom
from game.opening import Opening, force_demo_input
from game.force import word


def controls(case, f):
    if case == 5:
        return force_demo_input(f)
    if case == 4:
        return (128 if f % 12 < 4 else 0) | (64 if f in (880, 910, 1200, 1220) else 0)
    if case == 3:
        return controls(2, f) | (64 if f in (2042, 2054, 2220, 2231) else 0)
    if case == 0:
        return 0
    if case == 1:
        return 128 if f % 10 < 5 else 0
    return (128 if f % 122 < 85 else 0) | (1, 8, 2, 4)[(f // 32) % 4]


class OpeningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))

    def test_loop(self):
        game = Opening(self.rom)
        game.tick()
        state = bytes(game.r), bytes(game.video)
        for f in range(726, 8820):
            game.tick(controls(1, f))
            if f in range(809, 813):
                self.assertEqual(word(game.r, 0x1CA0), max(811 - f, 0))
        self.assertEqual(game.score, 28800)
        self.assertGreater(game.calls[0x5340], 0)
        game.tick()
        self.assertEqual((game.r, game.video), state)

    def test_beam(self):
        game = Opening(self.rom)
        for f in range(725, 10520):
            game.tick(controls(2, f))
        self.assertGreater(game.calls[0x35D9], 0)
        self.assertEqual(game.score, 29800)

    def test_carrier_and_force(self):
        game = Opening(self.rom)
        game.demo_step()
        self.assertEqual(game.number, 1641)
        for f in range(1642, 2424):
            game.demo_step()
            if f == 1663:
                self.assertEqual(word(game.r, 0x1880), 0x5629)
            if f == 1690:
                self.assertEqual(word(game.r, 0x1880), 0x586A)
            if f == 1744:
                self.assertEqual((game.r[55], game.r[62]), (1, 0))
            if f == 1745:
                self.assertEqual((game.r[55], game.r[62]), (0, 1))
            states = {
                1960: "Returning",
                2069: "Front",
                2200: "Launched",
                2227: "Free",
                2230: "Returning",
                2422: "Front",
            }
            if f in states:
                self.assertEqual(game.force_status, states[f])

    def test_rear_launch(self):
        game = Opening(self.rom)
        for f in range(725, 2055):
            game.tick(controls(3, f))
            if f == 2027:
                self.assertEqual(game.force_status, "Rear")
            if f == 2042:
                self.assertEqual(word(game.r, 0x90), 0xF700)

