"""World cabinet tests. No V30 runtime or captured game state required."""

import os
import unittest
from game.arcade import Arcade
from game.force import word, put
from game.rom import Rom
from game.switches import configure, scan_coins


class CabinetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))

    def test_switch_banks(self):
        r = bytearray(0x3100)
        for dip in range(4096):
            configure(r, self.rom.program, dip)
            self.assertEqual(r[0x2F14], (3, 2, 4, 5)[dip & 3])
            self.assertEqual(r[0x2F1B], dip >> 9 & 1)
            self.assertEqual(word(r, 0x2F2B), dip)
            if not dip & 1024:
                self.assertEqual(word(r, 0x2F0C), word(r, 0x2F0E))

    def test_coin_contacts(self):
        r = bytearray(0x3100)
        configure(r, self.rom.program, 4)
        c = 0
        for n in [4] * 12 + [0] * 6 + [8] * 12:
            c, _ = scan_coins(r, n, c)
        self.assertEqual(c, 2)
        self.assertEqual(r[0x2F00:0x2F02], bytes([1, 1]))
        for n in [0, 16, 16, 16]:
            c, _ = scan_coins(r, n, c)
        self.assertEqual(c, 3)

    def test_turns_and_checkpoints(self):
        b = Arcade(self.rom)
        for t in range(2184):
            b.tick(
                panel=(
                    4
                    if 200 <= t < 205 or 214 <= t < 219
                    else 2 if 244 <= t < 249 else 0
                )
            )
            if t in (246, 1182, 2183):
                self.assertEqual(b.side, int(t == 1182))
                self.assertEqual(word(b.r, 0x2F32), 3 if t == 246 else 2)
                self.assertEqual(word(b.r, 0x2F3A), 2 if t == 2183 else 3)
                self.assertEqual(word(b.r, 0x2F38), 0x600 if t == 246 else 0x6C0)
                self.assertEqual(word(b.r, 0x2F40), 0x6C0 if t == 2183 else 0x600)

    def test_other_player_has_priority(self):
        b = Arcade(self.rom)
        b.r[0x2F20] = 1
        put(b.r, 0x2F32, 2)
        put(b.r, 0x2F3A, 3)
        b.next_turn()
        self.assertEqual(b.side, 0)
        put(b.r, 0x2F3A, 0)
        b.next_turn()
        self.assertEqual(b.side, 0)

    def test_service_menu(self):
        b = Arcade(self.rom, dip=0x8004)
        for _ in range(130):
            b.tick()
        b.tick(panel=3)
        for i, pc in enumerate((0x38D, 0x3DD, 0x445, 0x465, 0x500)):
            b.tick()
            self.assertEqual(word(b.r, 0x3092), i * 2)
            b.tick(128)
            self.assertEqual(word(b.r, 0x3090), pc)
            b.tick()
            if not i:
                b.tick(0x8941, 4)
                self.assertEqual(b.r[0x3094:0x30A5], b"1000100101000001$")
                self.assertEqual(b.r[0x30B6:0x30C7], b"1000000000000100$")
            if i == 1:
                for _ in range(32):
                    b.tick()
                self.assertEqual(b.sound_commands, [1])
                self.assertEqual(word(b.r, 0x30D9), 512)
            b.tick(panel=3)
            self.assertEqual(word(b.r, 0x3090), 0x323)
            b.tick(4)
        self.assertEqual(word(b.r, 0x3092), 0)
