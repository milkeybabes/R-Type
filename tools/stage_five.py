"""Export the World Stage 5 event list and individual snake releases."""

from pathlib import Path
import sys
import csv
from struct import unpack_from

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from game.rom import Rom
from game.snake_tables import snake_spec, releases


def events(program):
    for address in range(0x1BF2B, 0x1C067, 4):
        distance, command = unpack_from("<HH", program, address)
        family = command >> 10
        pc = 0x400 + unpack_from("<H", program, 0x1B92D + family * 2)[0]
        yield address, distance, command, family, pc


def export(program, directory):
    with (directory / "stage5_events.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["rom_hex", "threshold_hex", "command_hex", "family_hex", "entry_hex"])
        for row in events(program):
            writer.writerow([f"{v:04X}" for v in row])
    with (directory / "stage5_snakes.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["rom_hex", "command_hex", "x", "y", "path_list_hex",
                         "schedule_hex", "part", "priority_hex", "entry_hex",
                         "ticks_after_head_allocation", "delay_to_next"])
        for address, _, command, family, _ in events(program):
            if family != 7:
                continue
            x, y, priority, route, table = snake_spec(program, command)
            for i, (tick, entry, delay) in enumerate(releases(program, table)):
                kind = {0x7D9C: "head", 0x7E1E: "body", 0x7ED9: "tail"}[entry]
                writer.writerow([f"{address:05X}", f"{command:04X}", x, y,
                                 f"{0x10000 + route:05X}", f"{0x10000 + table:05X}",
                                 kind, f"{priority-i:04X}", f"{entry:04X}", tick, delay])


if __name__ == "__main__":
    export(Rom(sys.argv[1] if len(sys.argv) > 1 else None).program, Path.cwd())
