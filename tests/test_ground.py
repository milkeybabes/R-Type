"""Stage 1 landing and launch regression from the protected no-fire trace."""

import os, unittest
from game.opening import Opening
from game.rom import Rom
from game.force import word


class GroundTests(unittest.TestCase):
    def test_two_landings(self):
        game = Opening(Rom(os.getenv("RTYPE_ROM")))
        while game.number < 6060:
            game.ground_step()
        self.assertEqual(game.number, 6060)
        checkpoints = {
            6091: (0x650D, 712, 216),
            6124: (0x65E3, 687, 184),
            6203: (0x6643, 648, 184),
            6283: (0x66BD, 528, 184),
            6362: (0x6792, 488, 184),
            6434: (0x6774, 488, 256),
            6498: (0x678C, 488, 256),
            6626: (0x6780, 616, 256),
            6690: (0x6859, 616, 256),
            6763: (0x692F, 645, 184),
            6778: (0x697C, 637, 184),
        }

        def pose(p):
            return word(game.r, p) + 1024, word(game.r, p + 4), word(game.r, p + 8)

        for f in range(6061, 7223):
            game.ground_step()
            if f in checkpoints:
                self.assertEqual(pose(0x1840), checkpoints[f], f)
            if f == 6221:
                # $6C7D tests the slot against $0800. Only three missiles turn.
                for p, mask, heading in [
                    (0x880, 2047, 13),
                    (0x9C0, 2047, 0),
                    (0x1240, 2048, 13),
                    (0x1900, 2047, 14),
                ]:
                    self.assertEqual(
                        (word(game.r, p + 34), game.r[p + 22]), (mask, heading)
                    )
            if f == 6497:
                self.assertEqual(pose(0x1600), (0x650D, 712, 256))
            if f == 7192:
                self.assertEqual(pose(0x1600), (0x697C, 601, 216))
        self.assertEqual(word(game.r, 0x2F4B), 0x139F)
        self.assertEqual(
            game.actors.table(
                0xB92D
                + 2 * (word(game.rom.program, 0x10000 + word(game.r, 0x2EFE) + 2) >> 10)
            )
            + 1024,
            0x9CFD,
        )
        game.ground_step()
        self.assertEqual(game.number, 7223)
