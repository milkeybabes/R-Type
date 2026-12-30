"""Worked examples from the movement and terrain chapters."""
import unittest
from struct import pack
from game.geometry import advance_axis, bounds, rectangle, contact
from game.terrain import probe, tile_offset, break_tile


class Geometry(unittest.TestCase):
    def test_fractions(self):
        p = bytearray.fromhex('c0 ff 01')
        advance_axis(p, 0x0080)
        self.assertEqual(p.hex(), '400002')
        advance_axis(p, 0xff80)
        self.assertEqual(p.hex(), 'c0ff01')

    def test_bounds(self):
        for x,y,ok in [(299,124,False),(300,124,True),(723,403,True),
                       (724,403,False),(723,404,False),(300,123,False)]:
            self.assertEqual(not bounds(x,y)[0], ok)

    def test_edges(self):
        box = rectangle(512, 256, (12,12,4,4))
        self.assertEqual(box, (500,524,252,260))
        ram = pack('<2x4H', *box)
        for x in range(490,535):
            for y in range(245,268):
                self.assertEqual(contact(x,y,(-4,4,-2,2),ram,0)[0],
                                 496 <= x < 528 and 250 <= y < 262)

    def test_battleship(self):
        self.assertEqual(tile_offset(508,267,64),0x1e9c)
        self.assertEqual(tile_offset(508,267,345,471),0x1928)

    def test_breakable(self):
        ram = bytearray(0x4000)
        ram[0x1ebc:0x1ec0] = bytes.fromhex('f6 c9 07 00')
        def read(p,n):
            return ram[p-0xd0000:p-0xd0000+n]
        def write(p,data):
            ram[p-0xd0000:p-0xd0000+len(data)] = data
        code, offset = probe(read,0,452,267,186)
        self.assertEqual((code,offset),(0x9f6,0x1ebc))
        self.assertEqual(break_tile(write,offset,255),0)
        self.assertEqual(read(0xd1ebc,4),bytes.fromhex('a0 0f 00 00'))
