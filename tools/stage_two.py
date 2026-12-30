"""Export the World intermission and Stage 2 through the next stage-change request."""

import csv
from pathlib import Path
from struct import unpack_from
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from game.rom import Rom
from game.cave_tables import cave_profile


def events(program):
    for address in range(0x1BC0B, 0x1BCBF, 4):
        distance, command = unpack_from("<HH", program, address)
        family = command >> 10
        handler = 1024 + unpack_from("<H", program, 0x1B92D + 2 * family)[0]
        yield address, distance, command, family, handler


if __name__ == "__main__":
    program = Rom(sys.argv[1] if len(sys.argv) > 1 else None).program
    output = csv.writer(sys.stdout)
    output.writerow(
        [
            "offset_hex",
            "distance_hex",
            "command_hex",
            "family_hex",
            "handler_hex",
            "y",
            "vx_fast",
            "vy_fast",
            "vx_slow",
            "vy_slow",
            "frame_offset",
            "aim_offset",
            "delay_or_65535",
        ]
    )
    for row in events(program):
        profile = cave_profile(program, row[2]) if row[3] == 13 else [""] * 8
        output.writerow([f"{v:04X}" for v in row] + list(profile))
