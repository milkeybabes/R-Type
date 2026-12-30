"""Export Stage 4 in physical ROM order. Do not sort the delayed $32DE cue."""

import csv
from pathlib import Path
import sys
from struct import unpack_from

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from game.rom import Rom
from game.garden_tables import nozzle


def records(program):
    for address in range(0x1BCFB, 0x1BF2B, 4):
        distance, command = unpack_from("<HH", program, address)
        family = command >> 10
        pc = 0x400 + unpack_from("<H", program, 0x1B92D + family * 2)[0]
        extra = [""] * 4
        if pc == 0x6D6E:
            x, y = unpack_from("<HH", program, 0x18DD0 + (command & 15) * 4)
            path, speed = unpack_from("<HH", program, 0x192AC + ((command >> 4) & 15) * 4)
            extra = [x, y + 4, f"{0x10000 + path:05X}", speed & 255]
        yield [f"{address:05X}", f"{distance:04X}", f"{command:04X}",
               f"{family:02X}", f"{pc:04X}", *extra]


def export(program, directory):
    with (directory / "stage4_events.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["offset_hex", "threshold_hex", "command_hex", "family_hex",
                         "handler_hex", "builder_x", "builder_y", "path_list_hex", "steps"])
        writer.writerows(records(program))
    with (directory / "stage4_offsets.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["pose", "dx", "dy", "offset_hex"])
        for pose in range(16):
            writer.writerow([pose, *nozzle(program, pose), f"{0x12D90 + pose * 4:05X}"])


if __name__ == "__main__":
    export(Rom(sys.argv[1] if len(sys.argv) > 1 else None).program, Path.cwd())
