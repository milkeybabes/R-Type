"""Pixel indices 0..255 are scenery, 256..511 are objects."""
import numpy as np
import struct


def rgb(values):
    return (values << 3) | (values >> 2)


def palette(cpu, base):
    channels = [np.frombuffer(cpu.mem_read(base + i*1024, 512), np.uint8)[::2]
                for i in range(3)]
    return rgb(np.stack(channels, axis=1) & 31)


def rasterize(bank, codes, attrs):
    tiles = bank[codes & 4095]
    for bit, axis in [(0x4000, -1), (0x8000, -2)]:
        mask = (codes & bit) != 0
        tiles[mask] = np.flip(tiles[mask], axis)
    tiles |= ((attrs & 15) << 4).astype('B')[..., None, None]
    h, w = codes.shape
    return tiles.transpose(0, 2, 1, 3).reshape(h*8, w*8)


def plane(bank, ram, x, y, height):
    # Visible raster starts at hardware X=64, Y=128.
    x += 64
    y += 128
    rows = (np.arange((height+14)//8) + y//8) % 64
    cols = (np.arange(49) + x//8) % 64
    cells = ram[rows[:, None], cols]
    attrs = cells[:,:,1]
    pixels = rasterize(bank, cells[:,:,0], attrs)
    group = ((attrs >> 6) & 3).repeat(8, 0).repeat(8, 1)
    crop = np.s_[y%8:y%8+height, x%8:x%8+384]
    pens = pixels[crop]
    priority = group[crop]
    front = ((priority >= 2) & ((pens & 15) != 0)) | ((priority == 1) & ((pens & 8) != 0))
    return pens, front


def draw_objects(frame, bank, ram):
    offset = 0
    while offset < len(ram):
        raw_y, code, attr, raw_x = struct.unpack_from('<4H', ram, offset)
        width = 1 << (attr >> 14)
        height = 1 << ((attr >> 12) & 3)
        offset += width * 8
        left = (raw_x & 1023) - 320
        top = 384 - (raw_y & 511) - 16*height
        if left >= 384 or left <= -16*width or top >= 256 or top <= -16*height:
            continue
        for col in range(width):
            for row in range(height):
                tile = bank[(code + 8*col + row) & 4095]
                x, y = left + 16*col, top + 16*row
                if attr & 0x800:
                    x = left + 16*(width-1-col)
                    tile = tile[:, ::-1]
                if attr & 0x400:
                    y = top + 16*(height-1-row)
                    tile = tile[::-1]
                if -16 < x < 384 and -16 < y < 256:
                    target = frame[max(0,y):y+16, max(0,x):x+16]
                    src = tile[max(0,-y):min(16,256-y), max(0,-x):min(16,384-x)]
                    np.copyto(target, src.astype('H') + 256 + (attr & 15)*16, where=src != 0)


def render(rom, board, visible=(True, True, True)):
    cpu = board.cpu
    colors = np.vstack([palette(cpu, 0xcc000), palette(cpu, 0xc8000)])
    maps = [np.frombuffer(cpu.mem_read(a, 16384), '<u2').reshape(64,64,2)
            for a in (0xd0000, 0xd8000)]
    frame = np.zeros((256,384), 'H')
    protected = np.zeros(frame.shape, bool)
    for start, end, scroll in [(0, board.split, board.playfield), (board.split,256,board.status)]:
        if start >= end:
            continue
        fx, fy, bx, by = scroll
        fg, fp = plane(rom.tiles[0], maps[0], fx, fy+start, end-start)
        bg, bp = plane(rom.tiles[1], maps[1], bx, by+start, end-start)
        if not visible[0]:
            fg, fp = 0, False
        if not visible[1]:
            bg, bp = 0, False
        frame[start:end] = np.where(((fg & 15) != 0) & (~np.asarray(bp) | fp), fg, bg)
        protected[start:end] = bp | fp
    if visible[2]:
        objects = frame.copy()
        draw_objects(objects, rom.sprites, board.sprites)
        np.copyto(frame, objects, where=~protected)
    if board.ports.get(2, 0) & 8:
        return np.zeros((256,384,3), 'B')
    return colors[frame]
