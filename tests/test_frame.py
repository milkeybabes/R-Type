"""Small frame fixtures with no asset dependencies."""
import unittest
from struct import pack_into, unpack_from
from game.frame import vertical_blank, objects, dequeue, input_edges, clear_tail, service_panel


class Memory:
    def __init__(self):
        self.data = bytearray(0x4000)

    def byte(self, offset):
        return self.data[offset]

    def word(self, offset):
        return unpack_from('<H', self.data, offset)[0]

    def store(self, offset, value):
        self.data[offset] = value

    def put(self, offset, value):
        pack_into('<H', self.data, offset, value)

    def read(self, offset, size):
        return self.data[offset:offset+size]

    def increment(self, offset):
        self.put(offset, (self.word(offset) + 1) & 65535)
        return self.word(offset)

    def handler(self, offset):
        return ('slot', offset)

    def count(self, value):
        self.remaining = value

    def finish_sprites(self):
        self.cleared = True

    def latch_inputs_and_sprites(self):
        self.latched = True


class FrameTests(unittest.TestCase):
    def test_nested_interrupt(self):
        bus = Memory()
        bus.put(0x2EB4, 65534)
        bus.put(0x2044, 0x2000)
        bus.store(0x2042, 2)  # pause outer update after housekeeping
        outer = vertical_blank(bus)
        self.assertEqual(next(outer), 0x843)
        self.assertTrue(bus.latched)
        bus.latched = False
        self.assertEqual(list(vertical_blank(bus)), [0x843, 0x81B, 0x95E, 0x9F5])
        self.assertFalse(bus.latched)
        self.assertEqual(bus.word(0x2EB4), 0)
        self.assertEqual(bus.byte(0x2F18), 1)
        self.assertEqual(bus.word(0x2EB6), 0)
        self.assertEqual(list(outer)[-3:], [0x6AE, 0x6CE, 0x5701])
        self.assertEqual(bus.byte(0x2F18), 0)

    def test_queue_wrap(self):
        bus = Memory()
        self.assertIsNone(dequeue(bus))
        bus.put(0x2ED8, 504)
        pack_into('<HHH', bus.data, 0x1E20+504, 0xEA51, 123, 456)
        self.assertEqual(dequeue(bus), (0xEA51, 123, 456))
        self.assertIsNone(dequeue(bus))

    def test_live_link(self):
        bus = Memory()
        walk = objects(bus)
        self.assertEqual(next(walk), ('slot', 0))
        self.assertEqual(next(walk), 0x867)
        for i in range(1,41):
            self.assertEqual(next(walk), ('slot', i*32))
        self.assertEqual(next(walk), ('slot', 0x540))
        bus.put(0x55C, 0x780)
        self.assertEqual(next(walk), ('slot', 0x780))
        bus.put(0x79C, 65535)
        self.assertEqual(list(walk), [])
        self.assertTrue(bus.cleared)

    def test_main_can_skip_list(self):
        bus = Memory()
        walk = objects(bus)
        next(walk)
        bus.store(0x2FC0, 1)
        self.assertEqual(list(walk), [])
        self.assertEqual(bus.word(0x2EFC), 192)

    def test_high_byte_and_direction(self):
        ram = Memory().data
        ram[0x2041] = 0x82
        ram[0x2F20] = 1
        ram[0x2F22] = 4
        input_edges(ram)
        self.assertEqual(ram[0x2F21:0x2F27], bytes([130,130,130,4,2,2]))
        input_edges(ram)
        self.assertEqual(ram[0x2F23:0x2F27], bytes([0,0,2,0]))

    def test_tail(self):
        buf = bytearray([255]*1024)
        clear_tail(buf, 0x3B8)
        self.assertEqual(buf[0x3B8:0x3C1], bytes([255]*4 + [0]*4 + [255]))

    def test_panel(self):
        bus = Memory()
        bus.put(0x2044, 0x2000)
        for button, paused in [(2, True), (0, True), (1, False), (0, False)]:
            bus.store(0x2042, button)
            self.assertEqual(service_panel(bus), paused)
