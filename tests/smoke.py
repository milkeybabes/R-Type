"""Run from project root with python -m tests.smoke --rom PATH."""
import os
os.environ['SDL_VIDEODRIVER']='dummy'
import run
import pygame as pg
keys=iter([pg.K_5,None,pg.K_1,pg.K_F7,pg.K_f,pg.K_b,pg.K_s,pg.K_TAB,pg.K_7,pg.K_TAB,pg.K_F5,pg.K_PERIOD,pg.K_ESCAPE])
def events():
    k=next(keys)
    return [pg.event.Event(pg.KEYDOWN,key=k)] if k else []
pg.event.get=events
run.main()
