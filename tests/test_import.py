"""Import and recovery tests. Run after installing the World data."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from zlib import crc32
from game.rom import Rom, LOCAL, SIZE


class ImportedData(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.file = Path(work.name) / "world.dat"
        self.source = Path(work.name) / "rtype.zip"
        self.file.write_bytes(LOCAL.read_bytes())

    def test_local_only(self):
        with patch("game.rom.ZipFile", side_effect=AssertionError("Archive opened")):
            game = Rom(self.source, destination=self.file)
        self.assertEqual(self.file.stat().st_size, SIZE)
        self.assertEqual(game.tiles[0].shape, (4096, 8, 8))
        self.assertEqual(game.sprites.shape, (4096, 16, 16))
        self.assertEqual(crc32(game.program[0x20000::2]), 0x0DF3573D)
        self.assertEqual(len(game.sound), 32768)

    def test_failed_replacement(self):
        original = self.file.read_bytes()
        with ZipFile(self.source, "w") as archive:
            archive.writestr("rt_b-a0.ic20", b"wrong set")
        with self.assertRaisesRegex(ValueError, "Incorrect World chip"):
            Rom(self.source, destination=self.file, rebuild=True)
        self.assertEqual(self.file.read_bytes(), original)

    def test_damage(self):
        data = bytearray(self.file.read_bytes())
        for pos in (0, 0x40000, 0x80000, 0xC0000):
            data[pos] ^= 1
            self.file.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "--reimport"):
                Rom(destination=self.file)
            data[pos] ^= 1
        self.file.write_bytes(data[:-1])
        with self.assertRaisesRegex(ValueError, "length"):
            Rom(destination=self.file)
