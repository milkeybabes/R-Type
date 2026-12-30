"""Host-side switch bank editor. The original service display is in service.py."""

import pygame as pg
from .switches import configure
from .force import word


def settings(program, dip):
    r = bytearray(0x3100)
    configure(r, program, dip)

    def price(k):
        return f"{r[k+1]}C / {r[k]}CR" if r[k] else "Free play"

    rows = [
        ("A1-2", "Lives", 0, 2, str(r[0x2F14])),
        ("A3", "Demo audio", 2, 1, "On" if dip & 4 else "Off"),
        ("A4", "First extra life", 3, 1, "50,000" if dip & 8 else "100,000"),
    ]
    if dip & 1024:
        rows.extend(
            [
                ("A5-6", "Coin A", 4, 2, price(0x2F0C)),
                ("A7-8", "Coin B", 6, 2, price(0x2F0E)),
            ]
        )
    else:
        rows.append(("A5-8", "Coin A and B", 4, 4, price(0x2F0C)))
    for bit, (label, off, on) in enumerate(
        [
            ("Screen", "Normal", "Rotated"),
            ("Controls", "Separate / table", "Shared / upright"),
            ("Coin mode", "Common", "Independent"),
            ("Difficulty", "Normal", "Hard"),
            ("Continue", "Allowed", "Disabled"),
            ("Stop controls", "Off", "On"),
            ("Invulnerability", "Off", "On"),
            ("Service at boot", "Off", "On"),
        ]
    ):
        rows.append((f"B{bit+1}", label, 8 + bit, 1, on if dip & (256 << bit) else off))
    return rows


def edit(screen, program, value):
    pg.font.init()
    font = pg.font.Font(None, 17)
    title = pg.font.Font(None, 21)
    layer = pg.Surface((384, 256))
    index = 0
    clock = pg.time.Clock()
    while True:
        rows = settings(program, value)
        layer.fill("#071725")

        def line(x, y, text, ink="#d7edef", face=font):
            layer.blit(face.render(text, True, ink), (x, y))

        line(12, 7, "WORLD   /   DIP SWITCHES", "#72e6db", title)
        line(286, 8, f"Word   {value:04X}")
        for i, (switch, label, shift, width, setting) in enumerate(rows):
            y = 31 + 14 * i
            if i == index:
                pg.draw.rect(layer, "#1e5268", (6, y - 2, 372, 14))
            line(13, y, switch, "#86ccd8")
            line(68, y, label)
            line(208, y, setting, "#ffdc95" if index == i else "#d7edef")
            line(342, y, format((value >> shift) & ((1 << width) - 1), f"0{width}b"))
        line(
            12, 219, "Up / Down select    Left / Right change    D defaults", "#86ccd8"
        )
        line(12, 236, "Enter resets cabinet and scores    Esc cancels", "#ffdc95")
        screen.fill("black")
        area = layer.get_rect().fit(screen.get_rect())
        screen.blit(pg.transform.scale(layer, area.size), area)
        pg.display.flip()
        for event in pg.event.get():
            if event.type == pg.QUIT:
                pg.event.post(event)
                return None
            if event.type != pg.KEYDOWN:
                continue
            key = event.key
            if key in (pg.K_ESCAPE, pg.K_F1):
                return None
            if key == pg.K_RETURN:
                return value
            if key == pg.K_d:
                value, index = 4, 0
            if key in (pg.K_UP, pg.K_DOWN):
                index = (index + (1 if key == pg.K_DOWN else -1)) % len(rows)
            if key in (pg.K_LEFT, pg.K_RIGHT):
                switch, _, shift, width, _ = rows[index]
                mask = ((1 << width) - 1) << shift
                value = (value & ~mask) | (
                    (value + ((1 if key == pg.K_RIGHT else -1) << shift)) & mask
                )
                if switch == "B3":
                    index = next(
                        i
                        for i, row in enumerate(settings(program, value))
                        if row[0] == "B3"
                    )
            rows = settings(program, value)
        clock.tick(45)
