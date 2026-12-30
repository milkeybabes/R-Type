"""Export the World Stage 6 distance and timer scripts."""

from pathlib import Path
import sys
import csv
from struct import unpack_from

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from game.rom import Rom
from game.maze_tables import machine_spec, room_events


def events(program):
    for address in range(0x1C067, 0x1C253, 4):
        distance, command = unpack_from("<HH", program, address)
        family = command >> 10
        pc = 0x400 + unpack_from("<H", program, 0x1B92D + family * 2)[0]
        yield address, distance, command, family, pc


def export(program, directory):
    with (directory / "stage6_events.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["rom_hex", "threshold_hex", "command_hex", "family_hex", "entry_hex"])
        for row in events(program):
            writer.writerow([f"{v:04X}" for v in row])
    with (directory / "stage6_room.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["rom_hex", "due_decimal", "command_hex", "x", "y",
                         "heading", "speed_offset", "increment", "mirror"])
        for address, due, command in room_events(program):
            writer.writerow([f"{address:05X}", due, f"{command:04X}",
                             *machine_spec(program, command, room=True)])


if __name__ == "__main__":
    export(Rom(sys.argv[1] if len(sys.argv) > 1 else None).program, Path.cwd())
