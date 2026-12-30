"""Check map shortcuts with a fresh board and a suspended game."""
import os
import sys
import unittest
from unittest.mock import patch

import pygame as pg

import run
from game.arcade import Arcade


class MapControls(unittest.TestCase):
    def exercise(self, direct):
        args = ["run.py", "--no-audio", "--scale", "1"]
        if direct:
            args += ["--map", "4"]
        events = [] if direct else [pg.K_TAB]
        events += [pg.K_F6, pg.K_F7, pg.K_F5, pg.K_5, pg.K_1, pg.K_TAB,
                   pg.K_ESCAPE]
        panels = []
        tick = Arcade.tick

        def record(board, buttons=0, panel=0):
            panels.append(panel)
            return tick(board, buttons, panel)

        def read_events():
            return [pg.event.Event(pg.KEYDOWN, key=events.pop(0))]

        self.addCleanup(pg.display.quit)
        with patch.dict(os.environ, SDL_VIDEODRIVER="dummy"), patch.object(
            sys, "argv", args
        ), patch.object(pg.event, "get", read_events), patch.object(
            Arcade, "tick", record
        ), patch.object(Arcade, "cycle_weapon", side_effect=AssertionError("F7 leaked")):
            run.main()
        self.assertEqual(panels, [0])

    def test_direct_map(self):
        self.exercise(True)

    def test_map_from_cabinet(self):
        self.exercise(False)
