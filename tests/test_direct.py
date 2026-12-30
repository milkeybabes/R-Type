"""Fresh-game stage selectors and the timed Force replay, without a V30."""

import os
import unittest

from game.arcade import Arcade, START_MARKERS
from game.bydo_tables import demo_input
from game.force import word
from game.rom import Rom


class DirectStarts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))

    def test_markers(self):
        for stage, marker in enumerate(START_MARKERS, 1):
            with self.subTest(stage=stage):
                b = Arcade(self.rom, start_stage=stage)
                for t in range(251):
                    b.tick(
                        panel=(
                            4
                            if 200 <= t < 205 or 214 <= t < 219
                            else 2 if t == 244 else 0
                        )
                    )
                self.assertEqual(b.r[0x2FCD], stage)
                self.assertEqual(word(b.r, 0x2F38), marker)
                self.assertEqual(word(b.r, 0x2F40), marker)
                self.assertEqual(word(b.r, 0x2F4B), marker + 2)

    def test_core(self):
        b = Arcade(self.rom, True, start_stage=8)
        for t in range(9598):
            b.tick(*(demo_input(t) if t >= 185 else (0, 0)))
            if t == 5353:
                (core,) = [
                    i for i in range(0x540, 0x1D40, 64) if word(b.r, i) == 0xC0CA
                ]
                self.assertEqual(word(b.r, core + 56), 1)
            if t == 6632:
                self.assertEqual(word(b.r, core + 56), 1280)
                self.assertEqual(word(b.r, core), 0xC1EB)
            if t < 9597:
                self.assertNotEqual(b.r[0x2FCD], 9)
        self.assertEqual((b.r[0x2FCD], b.score), (9, 34200))
