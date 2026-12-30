"""Opt-in endurance test. Run directly with python -m tests.test_dual_loops."""

import os
import unittest

from game.arcade import Arcade
from game.rom import Rom
from game.force import word
from game.scoring import decimal


def saved(r, side):
    base = 0x2F32 + 8 * side
    subtotal = 0x2FD8 + 64 * side
    return (
        bytes(r[base : base + 8]),
        r[0x2F42 + side],
        r[0x2F44 + side],
        word(r, 0x2F46 + side * 2),
        r[0x2FCE + side],
        bytes(r[subtotal : subtotal + 64]),
    )


def exercise(rom, dip=0x204, swap=True):
    game = Arcade(rom, True, dip=dip)
    r = game.r
    seen = [[], []]
    exposed = set()
    turns = []
    names = set()
    last = None
    for tick in range(400000):
        side = game.side
        pc = word(r, 0) + 1024
        panel = (
            4
            if 200 <= tick < 205 or 214 <= tick < 219
            else 2 if 244 <= tick < 249 else 0
        )
        if pc in (0x1A60, 0x1BD7, 0x1C78) and tick % 10 == 0:
            panel = 1
            if pc == 0x1A60:
                names.add(side)
        if (
            swap
            and side not in exposed
            and r[0x2FCD] == 9
            and word(r, 0x2F4B) >= 0x810
            and pc == 0x14FA
        ):
            # Remove the test shield and let the enemies or terrain take a life.
            game.protected = False
            r[0x2FC6] = 0
            exposed.add(side)
        if pc == 0x15BB:
            game.protected = True
        before = saved(r, 1 - side) if tick >= 247 else None
        fire = tick > 246 and tick % 12 < 6 and game.protected and pc == 0x14FA
        game.tick((128 if not side or dip & 512 else 32768) if fire else 0, panel)
        if before and r[0x2F1F] and saved(r, 1 - side) != before:
            raise AssertionError(
                (tick, "inactive record changed", side, before, saved(r, 1 - side))
            )
        pc = word(r, 0) + 1024
        if tick > 246 and not r[0x2F1F]:
            break
        if pc in (0x16E2, 0x172A, 0x176E):
            raise AssertionError("Unexpected continue")
        if tick >= 246 and pc == 0x14FA:
            if not turns or turns[-1] != game.side:
                turns.append(game.side)
            visits = seen[game.side]
            if not visits or visits[-1] != r[0x2FCD]:
                visits.append(r[0x2FCD])
        state = (game.side, r[0x2FCD], word(r, 0x2F42), pc)
        if tick >= 246 and last != state:
            print(
                tick,
                game.side + 1,
                r[0x2FCD],
                r[0x2F42],
                r[0x2F43],
                f"{pc:04X}",
                game.score,
                f"{word(r,0x2F4B):04X}",
                flush=True,
            )
        last = state
    else:
        raise AssertionError("Did not return to title")
    print(
        tick,
        turns,
        seen,
        names,
        r[0x2F32:0x2F44].hex(),
        r[0x2F51:0x2F67].hex(),
        r[0x2FD8:0x3058].hex(),
        flush=True,
    )
    assert seen == [list(range(1, 17))] * 2
    assert turns == ([0, 1, 0, 1] if swap else [0, 1])
    assert names == {0, 1}
    assert r[0x2F42:0x2F44] == bytes([2, 2])
    scores = []
    for side in range(2):
        assert word(r, 0x2F32 + 8 * side) == 0
        points = decimal(r, 0x2F34 + 8 * side)
        scores.append(points)
        assert points == sum(decimal(r, 0x2FD8 + 64 * side + 4 * n) for n in range(16))
    assert sorted(scores, reverse=True) == [
        decimal(r, 0x2F51 + i * 11) for i in range(2)
    ]
    assert pc == 0xB6C
    return tick


@unittest.skipUnless(
    __name__ == "__main__" or os.getenv("RTYPE_DUAL") == "1", "long run"
)
class TwoPilots(unittest.TestCase):
    def test_both_loops(self):
        exercise(Rom(os.getenv("RTYPE_ROM")))


if __name__ == "__main__":
    unittest.main()
