"""Exercise the mixer without requiring speakers or installing a sound server."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pygame as pg
from game.audio import Audio, cached


class AudioTests(unittest.TestCase):
    def test_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'test.pcm'
            samples = np.arange(32, dtype='<i2').reshape(-1, 2)
            path.write_bytes(b'short')
            cached(path, lambda: (samples, 3))
            restored, index = cached(path, lambda: self.fail('cache miss'))
            np.testing.assert_array_equal(restored, samples)
            self.assertEqual(index, 3)

    def test_mixer(self):
        if pg.mixer.get_init():
            self.skipTest('mixer in use')
        with patch.dict(os.environ, SDL_AUDIODRIVER='dummy'):
            pg.mixer.init(48000, -16, 2)
            self.addCleanup(pg.mixer.quit)
            sample = pg.sndarray.make_sound(np.zeros((48000, 2), dtype=np.int16))
            bank = {19: (sample, sample), 31: (sample, sample), 50: (sample, sample), 48: (sample, None)}
            a = Audio(bank, {19, 31}, {20: (19, 25), 51: (50, 25)})
            a.update([31, 50, 48])
            self.assertEqual(a.active, {31, 50, 48})
            self.assertIs(a.channels[50].get_queue(), sample)
            a.update([51])
            a.update(paused=True)
            a.update(paused=False)
            a.last -= 30
            a.update()
            self.assertNotIn(50, a.active)
            self.assertFalse(a.channels[50].get_busy())
            self.assertIn(31, a.active)
            a.toggle(True)
            self.assertEqual(a.channels[31].get_volume(), 0)
            self.assertGreater(a.channels[48].get_volume(), 0)
            a.reset()
            self.assertFalse(pg.mixer.get_busy())
            a.checkpoint = 7
            a.update([31])
            self.assertEqual(a.song, 19)
            a.update([32])
            a.last -= 40
            a.update()
            self.assertIsNone(a.song)
            self.assertFalse(pg.mixer.get_busy())
