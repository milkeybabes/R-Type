# R-Type · Irem M72 World

A native Python translation of the World arcade game. Play the eight stages, the harder second loop and alternating two-player games. Leave the cabinet running for the original attract sequence. The map viewer and the [illustrated technical guide](https://milkeybabes.github.io/R-Type/RType_Technical_Guide.html) explore the board behind the game.

## First launch

Extract the project somewhere writable. Python 3.12 with pip is a tested setup. In this folder run

```sh
python -m pip install -r requirements.txt
```

Put your own World parent **rtype.zip** beside **run.py**. Leave it zipped. Double-click **Play.bat** on Windows or run `python run.py`. On macOS and Linux use `python3` if needed.

The first launch imports the data automatically. A merged archive works if the World chips are at the top level. To keep the original archive elsewhere, give the importer its path once.

```sh
python run.py --import-only --rom "D:\Arcade\roms\rtype.zip"
```

After verification, **you can move the original archive away**. Keep `assets/world.dat`. Every launcher, the audio player and the eight stage exporters use the local data. Running `python run.py --import-only` again verifies it without opening the archive.

The game prepares audio separately on the first launch with sound enabled. Press Esc during preparation to skip audio for that session. The cache under `~/.rtype-python/` can be rebuilt from the imported data. Use `--no-audio` for silent play.

## Play

Tap **5** for a credit. At the prompt press **1**. For two people at the same monitor, use **Play_Two_Players.bat** or `python run.py --dip 0204`. Tap **5** twice with a release between taps and press **2**. The default table setting rotates the second player's view.

| Keys | Action |
|---|---|
| Arrows | Fly |
| Left Ctrl, Z or Space | Fire. Hold and release for the beam |
| X or Left Alt | Launch or recall the Force |
| I J K L, U, O | Second seat movement, fire and Force |
| 5, 6, 9 | Coin A, coin B and service credit |
| 1, 2 | Start one or two players |
| F1 | Edit DIP switches. Enter applies and resets, Esc cancels |
| F2, F3 | Toggle service mode and reboot, or reset the current cabinet |
| F4 | Take over a scripted practice replay such as `--bydo-demo` |
| F5, period | Pause and step one tick |
| F6, F7 | Test a Force upgrade or cycle the powered weapons |
| F8, F9 | Toggle music or effects |
| F11, F12 | Fullscreen or save a screenshot |
| Tab | Enter or leave the map viewer |
| F, B, S | Toggle foreground, background and sprites |
| Esc | Exit |

On the name screen choose a character with Left or Right and confirm with fire. Press Start to finish. During the continue offer insert a credit and wait for the Start prompt. Power resets clear the scores. Switch edits last for the session. Save a preferred switch word in your launch command with `--dip`.

**Service.bat** starts diagnostics. After the memory reports hold 1 and 2 together, then release. Move with Up and Down, select with fire and return with both Starts. Down advances the colour test. F2 returns to play.

## Explore the game

| Command | Purpose |
|---|---|
| `python run.py --stage 3 --invincible` | Begin at the battleship with protection. Choose any stage from 1 to 8 |
| `python run.py --map 4` | Inspect the fourth stage. Select maps with 1–8, pan with the arrows and hold Left Shift for speed. Home resets the view. Tab returns to the cabinet |
| `python run.py --bydo-demo` | Watch the timed Force attack from a direct Stage 8 start |
| `python run.py --score-demo` | Practise ranking and name entry with a staged score |
| `python tools/stage_one.py > stage_one.csv` | Export the first stage's event stream |
| `python rtype_audio.py list` | Inspect the command catalogue |
| `python run.py --help` | List the other replay, display and launch options |

Map selection is separate from cabinet controls. While viewing a map, 1–8 select stages. F5, F6, F7 and single-step are inactive until you return to play.

The [guide](https://milkeybabes.github.io/R-Type/RType_Technical_Guide.html) also works offline. Open `docs/RType_Technical_Guide.html` in your browser. JavaScript powers the interactive examples. Try the [switch decoder](https://milkeybabes.github.io/R-Type/RType_Technical_Guide.html#dip35), [two-player score reader](https://milkeybabes.github.io/R-Type/RType_Technical_Guide.html#ledger36), [chip layout](https://milkeybabes.github.io/R-Type/RType_Technical_Guide.html#importdata) and [tile row decoder](https://milkeybabes.github.io/R-Type/RType_Technical_Guide.html#bitplanes).

## Repair and verification

A damaged file produces a diagnostic. To replace it explicitly, restore access to the original archive and run

```sh
python run.py --reimport --import-only --rom "D:\Arcade\roms\rtype.zip"
```

The importer checks all twenty chips and verifies a temporary file before replacing the current one. Keep the original archive as your backup. The two small checkpoint files supplied in assets support the practice modes. Leave those in place.

Run `python -m unittest tests.test_import tests.test_cabinet tests.test_direct tests.test_records tests.test_map_controls tests.test_table_behaviour` after import. The table tests cover all 96 battleship firing choices, the overlapping words in the Stage 7 carrier burst and the tile writer at 0EB82. For a longer check run `python -m tests.test_dual_loops`. It uses protection for most of the flight and lets each pilot lose a ship in the second loop.

Startup tests run in batches and audio commands are mixed separately. The [direct Stage 8 trace](https://milkeybabes.github.io/R-Type/RType_Technical_Guide.html#cpu36) records two one-tick score differences. The guide distinguishes software comparisons from measurements of a physical cabinet.

## Credits and use

R-Type and its original artwork, sound, music and program belong to Irem and the respective rights holders. This independent preservation and programming study includes no original ROM archive or prepared game data file. Supply your own lawfully obtained World set. Keep the generated data file and audio cache private. The data file contains the interleaved program image as well as decoded graphics. Any disputed material will be reviewed promptly and removed or amended at the rights holder’s request.
