"""Check the table readers against isolated runs of the World program."""
import os
import unittest
from unittest.mock import Mock, patch

from game.cabinet import Cabinet
from game.force import put
from game.rom import Rom


class TableBehaviour(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Rom(os.getenv("RTYPE_ROM"))

    def setUp(self):
        self.actors = Cabinet(self.rom).actors

    def test_turret_directions(self):
        a = self.actors
        a.carry_deck = a.deck_draw = a.sound = Mock()
        a.deck_hit = a.sinking = Mock(return_value=False)
        a.boss_part = Mock(return_value=True)
        for mount, expected in enumerate((7, 5, 7, 5, 7, 6)):
            shots = 0
            for direction in range(16):
                o = bytearray(64)
                put(o, 0, 0xDA08 - 0x400)
                put(o, 4, 512)
                put(o, 48, (0x7B4E, 0x7B6E, 0x7B8E, 0x7BAE, 0x7B8E, 0x7BCE)[mount])
                put(o, 50, 0x7C30 + 32 * mount)
                put(o, 52, 127)
                a.aim_at_ship = Mock(return_value=4 * direction)
                a.boss_part.reset_mock()
                a.deck_heavy(0x600, o)
                pointer = a.table(0x7C30 + 32 * mount + 2 * direction)
                if not pointer:
                    a.boss_part.assert_not_called()
                    continue
                shots += 1
                a.boss_part.assert_called_once()
                fields = dict(a.boss_part.call_args.args[2])
                self.assertEqual([fields[i] for i in (48, 50, 52)],
                                 [a.table(pointer + i) for i in (0, 2, 4)])
            self.assertEqual(shots, expected)

    def test_tile_walk(self):
        a = self.actors
        for start in (0x3050, 0x30FC, 0xFE50):
            o = bytearray(64)
            put(o, 32, start)
            put(o, 62, 0x452E)
            writes = []
            a.write = lambda addr, data: writes.append((addr, data))
            for i in range(16):
                self.assertEqual(a.erase_path(o, 62, 1), i == 15)
            expected = [(0xD8000 + ((start + 4 * x) & 255)
                         + (((start >> 8) + y) % 256) * 256, b"\xa0\x0f")
                        for x in range(4) for y in range(4)]
            self.assertEqual(writes, expected)

    @patch("game.works.resolve")
    def test_carrier_burst(self, resolve):
        a = self.actors
        a.blocked = Mock(return_value=True)
        a.scroll_object = a.draw = a.cave_remove = Mock()
        for free in range(21):
            o = bytearray(64)
            put(o, 4, 512)
            put(o, 8, 256)
            o[31] = 200
            a.boss_part = Mock(side_effect=[True] * free + [False])
            a.works_transport(0x600, o)
            calls = a.boss_part.call_args_list
            self.assertEqual(len(calls), min(free + 1, 18))
            for i, call in enumerate(calls[:free]):
                pos = dict(call.args[2])
                x, y = a.table(0x301C + 2 * i), a.table(0x301E + 2 * i)
                self.assertEqual((pos[4] & 65535, pos[8] & 65535),
                                 ((512 + x) & 65535, (256 + y) & 65535))
            if free >= 18:
                self.assertEqual(pos[8] & 65535, 0x8100)
