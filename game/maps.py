"""Native map expansion based on Michael Archer's Rtype1 notes and $EE51..$EFEF."""
import numpy as np
from .video import rgb, rasterize

# End offsets are extraction boundaries, not boss triggers.
FOREGROUND = (0x1c627,0x1c8bb,0x1ca9b,0x1cc7b,0x1ce5b,0x1d03b,0x1d21b,0x1d3fb,0x1d595)
BACKGROUND = (0x1d68f,0x1d9d7,0x1dae5,0x1dd97,0x1e157,0x1e337,0x1e6f7,0x1e85f,0x1eac1)


def expand(program, stage, offsets):
    start, stop = offsets[stage-1:stage+1]
    columns = np.frombuffer(program, '<u2', (stop-start)//2, start).reshape(-1,5)
    blocks = np.frombuffer(program, 'B', 0x9000, 0x30000).reshape(256,6,8,3)
    cells = blocks[columns & 0x3fff]
    for flag, axis in [(0x4000,2), (0x8000,1)]:
        flipped = (columns & flag) != 0
        cells[flipped] = np.flip(cells[flipped], axis)
    cells[:,:,:, :,1] ^= ((columns >> 8) & 192).astype('B')[:,:,None,None]
    cells = cells.transpose(1,2,0,3,4).reshape(30,-1,3)
    return cells[:,:,0].astype('<u2') + 256*cells[:,:,1].astype('<u2'), cells[:,:,2]


class Stage:
    def __init__(self, rom, number):
        self.number = number
        self.layers = []
        for bank, offsets in zip(rom.tiles, (FOREGROUND, BACKGROUND)):
            codes, attrs = expand(rom.program, number, offsets)
            self.layers.append(rasterize(bank, codes, attrs))
        if number == 6:
            # Stage descriptor 11 selects a list of palette rows. $5941 fixes row 15.
            selector = rom.program[0x187FA + 14 * 11 + 10] & 15
            pointer = int.from_bytes(rom.program[0x18C20 + 2*selector:0x18C22 + 2*selector], "little")
            rows = list(rom.program[0x10000 + pointer:0x10000 + pointer + 30:2]) + [0x1F]
            colors = np.concatenate([np.frombuffer(rom.program, "B", 48, 0x3D400 + 48*i)
                                     for i in rows])
        else:
            colors = np.frombuffer(rom.program, "B", 768, 0x3D700 + (number-1)*768)
        self.colors = rgb(colors.reshape(256,3))

    def view(self, positions, visible):
        frame = np.zeros((240,384), 'B')
        for i in (1,0):
            if visible[i]:
                x = positions[i]
                patch = self.layers[i][:, x:x+384]
                np.copyto(frame, patch, where=(patch & 15) != 0 if i == 0 else True)
        return self.colors[frame]
