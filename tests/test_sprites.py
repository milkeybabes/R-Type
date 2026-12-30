"""Independent sprite tests. No archive, renderer or emulator required."""
import unittest
from struct import pack
from game.sprites import submit
from game.frame import clear_tail


class SpriteTests(unittest.TestCase):
    def setUp(self):
        self.ram = bytearray([0xA5] * 1024)
        self.narrow = pack('<bbHH', -3, 1, 0x321, 0x1CFF)
        self.wide = pack('<bbHH', 2, -1, 0x20, 0x4000)

    def write(self, offset, data):
        self.ram[offset:offset+8] = data

    def test_ship(self):
        part = bytes.fromhex('F0 FA 22 00 00 40')
        submit(self.write, 0x3C0, part, 0x1CB, 0x110, 0, fixed=True)
        clear_tail(self.ram, 0xC0)
        self.assertEqual(self.ram[960:968], bytes.fromhex('0A 01 22 00 00 40 BB 01'))

    def test_wrap_and_palette(self):
        result = submit(self.write, 192, self.narrow, 1, 65535, 7)
        self.assertEqual(result.cursor, 200)
        self.assertEqual(self.ram[192:200], pack('<4H', 0, 0x321, 0x1C07, 65534))

    def test_mixed_stride(self):
        result = submit(self.write, 0x3A0, self.narrow+self.wide+self.narrow, 1, 1, 2)
        self.assertTrue(result.complete)
        self.assertEqual(result.positions, [0x3A0, 0x3A8, 0x3B8])
        self.assertEqual(result.cursor, 0x3C0)
        self.assertEqual(self.ram[0x3B0:0x3B8], bytes([0xA5]*8))

    def test_partial(self):
        result = submit(self.write, 0x3B8, self.narrow*2, 0, 0, 0)
        self.assertFalse(result.complete)
        self.assertEqual(result.cursor, 0x3B8)
        self.assertEqual(self.ram[0x3B8:0x3C0], pack('<4H', 1, 0x321, 0x1C00, 65533))
        self.assertEqual(self.ram[0x3C0:], bytes([0xA5]*64))

    def test_reject_first(self):
        result = submit(self.write, 0x3B8, self.wide, 0, 0, 0)
        self.assertFalse(result.complete)
        self.assertEqual(self.ram, bytes([0xA5]*1024))
