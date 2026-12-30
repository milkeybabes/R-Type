"""Export the World Stage 7 commands, panel edits and falling object selectors."""

from pathlib import Path
import sys
import csv
from struct import unpack_from

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from game.rom import Rom
from game.works_tables import panel_spec, panel_tiles


def events(program):
    for address in range(0x1C253, 0x1C517, 4):
        distance, command = unpack_from("<HH", program, address)
        family = command >> 10
        pc = 0x400 + unpack_from("<H", program, 0x1B92D + family * 2)[0]
        yield address, distance, command, family, pc


def export(program, directory):
    with (directory / "stage7_events.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["rom_hex", "threshold_hex", "command_hex", "family_hex", "entry_hex"])
        for row in events(program):
            writer.writerow([f"{v:04X}" for v in row])
    with (directory / "stage7_panels.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["selector", "y", "rom_hex", "delta_hex", "tile_hex"])
        for index in range(6):
            y, cursor = panel_spec(program, index)
            for _, code in panel_tiles(program, cursor, 0):
                delta = unpack_from("<H", program, 0x10000 + cursor)[0]
                writer.writerow([index, y, f"{0x10000+cursor:05X}", f"{delta:04X}", f"{code:04X}"])
                cursor += 4
    with (directory / "stage7_drops.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["random_mask_hex", "rom_hex", "callback_hex"])
        for offset in range(0, 64, 2):
            address = 0x1612C + offset
            callback = 1024 + unpack_from("<H", program, address)[0]
            writer.writerow([f"{offset:02X}", f"{address:05X}", f"{callback:04X}"])


if __name__ == "__main__":
    export(Rom(sys.argv[1] if len(sys.argv) > 1 else None).program, Path.cwd())
