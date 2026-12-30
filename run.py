"""R-Type · Irem M72 World. Play the game or explore the stage maps."""

import argparse
from pathlib import Path
import time
import pygame as pg
from game.rom import Rom
from game.maps import Stage
from game.weapons import NAMES
from game.timing import ARCADE_HZ, FrameClock

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, help="World ZIP for first import")
    parser.add_argument(
        "--import-only", action="store_true", help="Import or verify assets and exit"
    )
    parser.add_argument(
        "--reimport", action="store_true", help="Rebuild assets from the archive"
    )
    parser.add_argument(
        "--stage",
        type=int,
        choices=(1, 2, 3, 4, 5, 6, 7, 8),
        default=1,
        help="New-game checkpoint (default 1)",
    )
    parser.add_argument(
        "--invincible",
        action="store_true",
        help="Keep the protection flag on during play",
    )
    parser.add_argument("--map", type=int, choices=range(1, 9))
    parser.add_argument("--scale", type=int, default=3, choices=range(1, 6))
    parser.add_argument(
        "--hz",
        type=float,
        default=ARCADE_HZ,
        help="Presentation and game tick rate. 60 speeds gameplay up by about 9 percent.",
    )
    parser.add_argument(
        "--no-audio", action="store_true", help="Skip the mixer and audio cache"
    )
    parser.add_argument(
        "--bydo-demo",
        action="store_true",
        help="Protected Stage 8 input replay. F4 takes over.",
    )
    parser.add_argument(
        "--native-opening",
        action="store_true",
        help="Play a protected, silent Stage 1 loop in Python",
    )
    parser.add_argument(
        "--force-demo",
        action="store_true",
        help="Watch the native carrier pickup and Force launch. F4 takes over.",
    )
    parser.add_argument(
        "--weapon-demo",
        action="store_true",
        help="Watch powered Force weapons. F4 takes over.",
    )
    parser.add_argument(
        "--ground-demo",
        action="store_true",
        help="Fast-forward to the two landing machines. F4 takes over.",
    )
    parser.add_argument(
        "--native-stage1",
        action="store_true",
        help="One player, from the credit screen to the end of Stage 1 in Python",
    )
    parser.add_argument(
        "--boss-demo",
        action="store_true",
        help="Fast-forward to Dobkeratops and attack the core. F4 takes over.",
    )
    parser.add_argument(
        "--native-stage2",
        action="store_true",
        help="One player, Stages 1 and 2 in Python",
    )
    parser.add_argument(
        "--cavern-demo",
        action="store_true",
        help="Protected silent fast-forward to the Stage 2 handover, then take control",
    )
    parser.add_argument(
        "--native-stage3",
        action="store_true",
        help="One player from Stage 1 through the battleship, in Python",
    )
    parser.add_argument(
        "--battleship-demo",
        action="store_true",
        help="Protected silent approach to Stage 3 with automatic takeover",
    )
    parser.add_argument(
        "--attack-demo",
        action="store_true",
        help="Watch the core attack. Press F4 to take over",
    )
    parser.add_argument(
        "--native-stage4",
        action="store_true",
        help="Play through the regenerating scenery and fourth tally",
    )
    parser.add_argument(
        "--garden-demo",
        action="store_true",
        help="Fast-forward to the Stage 4 handover",
    )
    parser.add_argument(
        "--native-stage5",
        action="store_true",
        help="Play through the snakes and fifth tally",
    )
    parser.add_argument(
        "--snake-demo", action="store_true", help="Fast-forward to the Stage 5 handover"
    )
    parser.add_argument(
        "--native-stage6",
        action="store_true",
        help="Play through the maze and sixth tally",
    )
    parser.add_argument(
        "--maze-demo", action="store_true", help="Fast-forward to the Stage 6 handover"
    )
    parser.add_argument(
        "--room-demo",
        action="store_true",
        help="Fast-forward to the timed machine room",
    )
    parser.add_argument(
        "--native-stage7",
        action="store_true",
        help="Play through the disposal room and seventh tally",
    )
    parser.add_argument(
        "--works-demo", action="store_true", help="Fast-forward to the Stage 7 handover"
    )
    parser.add_argument(
        "--disposal-demo",
        action="store_true",
        help="Take control as the disposal room stops",
    )
    parser.add_argument(
        "--press-demo",
        action="store_true",
        help="Watch the side press being destroyed. F4 takes over",
    )
    parser.add_argument(
        "--native-stage8",
        action="store_true",
        help="All eight stages through the first ending, in Python",
    )
    parser.add_argument(
        "--final-demo",
        action="store_true",
        help="Take control at the Stage 7 to 8 handover",
    )
    parser.add_argument(
        "--core-demo",
        action="store_true",
        help="Take control when Stage 8 scrolling stops",
    )
    parser.add_argument(
        "--ending-demo",
        action="store_true",
        help="Watch the Force launch and the first ending. F4 takes over",
    )
    parser.add_argument(
        "--native-loops",
        action="store_true",
        help="Play both loops from coin-in through the second ending in Python",
    )
    parser.add_argument(
        "--bonus-demo",
        action="store_true",
        help="Play from the start of the second loop with protection",
    )
    parser.add_argument(
        "--last-ending-demo",
        action="store_true",
        help="Watch the second Bydo timeout, credits and Game Over. F4 takes over",
    )
    parser.add_argument(
        "--native-arcade",
        action="store_true",
        help="Power on, watch the World demos and play both loops in Python",
    )
    parser.add_argument(
        "--score-demo",
        action="store_true",
        help="Test initials and continue with a staged 123,450-point score",
    )
    parser.add_argument(
        "--dip",
        type=lambda v: int(v, 16),
        help="Native active-high DIP word in hex, default 0004",
    )
    parser.add_argument(
        "--service",
        action="store_true",
        help="Boot native diagnostics. Press 1 and 2 together for the menu",
    )
    args = parser.parse_args()
    if not any(
        value
        for key, value in vars(args).items()
        if key.startswith("native_") or (key.endswith("_demo") and key != "bydo_demo")
    ):
        args.native_arcade = True
    if args.dip is not None or args.service:
        if args.score_demo:
            parser.error("The ranking test has fixed settings")
        args.native_arcade = True
    dip = args.dip if args.dip is not None else 4
    if not 0 <= dip <= 65535:
        parser.error("DIP word must be 0000 to FFFF")
    if args.service:
        dip |= 0x8000
    if args.score_demo:
        if args.invincible or args.native_arcade or args.stage != 1 or args.bydo_demo:
            parser.error(
                "Use --score-demo by itself without --native-arcade or --invincible"
            )
        args.native_arcade = True
    bonus_demo = args.bonus_demo or args.last_ending_demo
    second_loop = args.native_loops or args.native_arcade or bonus_demo
    bonus_target = 141400 if args.last_ending_demo else 66581
    final_demo = args.final_demo or args.core_demo or args.ending_demo
    through_eight = second_loop or args.native_stage8 or final_demo
    works_demo = (
        bonus_demo
        or final_demo
        or args.works_demo
        or args.disposal_demo
        or args.press_demo
    )
    works_target = (
        (58188 if args.final_demo else 61260)
        if final_demo
        else 48650 if args.works_demo else 53899
    )
    through_seven = through_eight or args.native_stage7 or works_demo
    maze_demo = args.maze_demo or args.room_demo
    maze_target = 46192 if args.room_demo else 40824
    through_six = through_seven or args.native_stage6 or maze_demo
    through_five = through_six or args.native_stage5 or args.snake_demo
    through_four = through_five or args.native_stage4 or args.garden_demo
    cavern_demo = (
        args.cavern_demo
        or args.battleship_demo
        or args.attack_demo
        or args.garden_demo
        or args.snake_demo
        or maze_demo
        or works_demo
    )
    through_three = (
        through_four or args.native_stage3 or args.battleship_demo or args.attack_demo
    )
    if (
        sum(
            (
                args.native_stage1,
                args.native_stage2,
                args.native_stage3,
                args.native_stage4,
                args.native_stage5,
                args.native_stage6,
                args.native_stage7,
                args.native_stage8,
                args.native_loops,
                args.native_arcade,
                args.bonus_demo,
                args.last_ending_demo,
                args.final_demo,
                args.core_demo,
                args.ending_demo,
                args.works_demo,
                args.disposal_demo,
                args.press_demo,
                args.maze_demo,
                args.room_demo,
                args.snake_demo,
                args.garden_demo,
                args.cavern_demo,
                args.battleship_demo,
                args.attack_demo,
            )
        )
        > 1
    ):
        parser.error("Select one native campaign")
    last_stage = 3 + sum(
        (through_four, through_five, through_six, through_seven, through_eight)
    )
    if cavern_demo:
        args.invincible = args.no_audio = True
    native_campaign = (
        args.native_stage1 or args.native_stage2 or through_three or cavern_demo
    )
    boss_demo = args.boss_demo
    ground_demo = args.ground_demo
    weapon_demo = args.weapon_demo
    if sum((weapon_demo, ground_demo, args.force_demo, boss_demo, native_campaign)) > 1:
        parser.error("Select one demo")
    if weapon_demo or ground_demo or boss_demo:
        args.native_opening = True
    force_demo = args.force_demo
    if force_demo:
        args.native_opening = True
    if native_campaign and args.native_opening:
        parser.error("Select one native mode")
    if args.native_opening or native_campaign:
        if not args.native_arcade and (args.map or args.stage != 1 or args.bydo_demo):
            parser.error("Native campaigns and demos use their own starting point")
        if args.native_opening:
            args.no_audio = True
    if args.bydo_demo:
        from game.bydo_tables import demo_input

        args.stage = 8
        args.invincible = True
    demo = args.bydo_demo
    replay_tick = 185
    if not 50 <= args.hz <= 65:
        parser.error("--hz must be between 50 and 65")
    try:
        rom = Rom(args.rom, rebuild=args.reimport)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.import_only:
        print(f"Verified {rom.path}. You can now move the source archive.")
        return
    pg.display.init()
    size = (384 * args.scale, 256 * args.scale)
    screen = pg.display.set_mode(size)
    pg.display.set_caption("R-Type | Initialising")

    def new_game():
        if args.native_arcade:
            from game.arcade import Arcade

            game = Arcade(rom, args.invincible, dip=dip, start_stage=args.stage)
            if args.bydo_demo:
                for _ in range(185):
                    game.tick()
            if args.score_demo:
                game.score_demo()
            return game
        if native_campaign:
            from game.cabinet import Cabinet

            return Cabinet(
                rom,
                args.invincible,
                through_two=not args.native_stage1,
                through_three=through_three,
                through_four=through_four,
                through_five=through_five,
                through_six=through_six,
                through_seven=through_seven,
                through_eight=through_eight,
                second_loop=second_loop,
            )
        from game.opening import Opening

        return Opening(rom)

    stage = Stage(rom, args.map) if args.map else None
    board = None if stage else new_game()
    from game.audio import initialise

    audio = None if args.no_audio or stage else initialise(rom.sound, screen)
    visible = [True] * 3
    positions = [0, 0]
    paused = fullscreen = False
    pulses = {pg.K_6: 0, pg.K_9: 0, pg.K_5: 0, pg.K_1: 0, pg.K_2: 0}
    clock = FrameClock(args.hz)
    last_title = None
    target = None
    native = None
    pg.mouse.set_visible(False)
    while True:
        step = capture = False
        for event in pg.event.get():
            if event.type == pg.QUIT:
                return
            if event.type != pg.KEYDOWN:
                continue
            key = event.key
            if (
                args.native_arcade
                and not args.score_demo
                and not stage
                and key in (pg.K_F1, pg.K_F2)
            ):
                from game.operator_panel import edit

                if audio:
                    audio.update([], True)
                choice = (
                    edit(screen, rom.program, dip) if key == pg.K_F1 else dip ^ 0x8000
                )
                if choice is not None:
                    dip = choice
                    board = new_game()
                    paused = False
                    for k in pulses:
                        pulses[k] = 0
                    if audio:
                        audio.reset()
                target = None
                continue
            if key == pg.K_ESCAPE:
                return
            # Map numbers select stages, never cabinet inputs.
            if stage is not None:
                if pg.K_1 <= key <= pg.K_8:
                    stage = Stage(rom, key - pg.K_0)
                    positions = [0, 0]
                    continue
                if key not in (pg.K_TAB, pg.K_f, pg.K_b, pg.K_s, pg.K_F8, pg.K_F9,
                               pg.K_F11, pg.K_F12):
                    continue
            if key in pulses:
                pulses[key] = 5
            if key in (pg.K_f, pg.K_b, pg.K_s):
                i = (pg.K_f, pg.K_b, pg.K_s).index(key)
                visible[i] = not visible[i]
            if key == pg.K_TAB:
                stage = None if stage else Stage(rom, 1)
                positions = [0, 0]
                if not stage and board is None:
                    board = new_game()
                    if not args.no_audio:
                        audio = initialise(rom.sound, screen)
                        target = None
            if key == pg.K_F3 and not stage:
                board = new_game()
                paused = False
                cavern_demo = (
                    args.cavern_demo
                    or args.battleship_demo
                    or args.attack_demo
                    or args.garden_demo
                    or args.snake_demo
                    or maze_demo
                    or works_demo
                )
                boss_demo = args.boss_demo
                ground_demo = args.ground_demo
                weapon_demo = args.weapon_demo
                force_demo = args.force_demo
                demo = args.bydo_demo
                replay_tick = 185
                if audio:
                    audio.reset()
            if key in (pg.K_F8, pg.K_F9) and audio:
                audio.toggle(key == pg.K_F8)
            if key == pg.K_F4 and not stage:
                demo = cavern_demo = force_demo = weapon_demo = ground_demo = (
                    boss_demo
                ) = False
            if (
                (native_campaign or args.native_opening)
                and not getattr(board, "waiting", False)
                and not demo
                and not getattr(board, "panel_hint", "")
                and key in (pg.K_F6, pg.K_F7)
            ):
                cavern_demo = weapon_demo = force_demo = ground_demo = boss_demo = False
                if key == pg.K_F6:
                    board.r[0x37] = 1
                else:
                    board.cycle_weapon()
            if key == pg.K_F5:
                paused = not paused
            if key == pg.K_PERIOD:
                step = True
            if key == pg.K_F11:
                target = None
                fullscreen = not fullscreen
                screen = pg.display.set_mode(
                    (0, 0) if fullscreen else size, pg.FULLSCREEN if fullscreen else 0
                )
            if key == pg.K_F12:
                capture = True
        keys = pg.key.get_pressed()
        commands = ()
        if stage:
            for i, layer in enumerate(stage.layers):
                if (i == 0 and keys[pg.K_LCTRL]) or (i == 1 and keys[pg.K_LALT]):
                    continue
                speed = 16 if keys[pg.K_LSHIFT] else 2
                limit = layer.shape[1] - 384
                x = positions[i] + speed * (keys[pg.K_RIGHT] - keys[pg.K_LEFT])
                positions[i] = 0 if keys[pg.K_HOME] else min(limit, max(0, x))
            pixels = stage.view(positions, visible)
            title = f"Map {stage.number} | X {positions} | 1-8 stage | arrows pan"
        else:
            from game.video import render

            if not paused or step:
                buttons = (
                    keys[pg.K_RIGHT]
                    + 2 * keys[pg.K_LEFT]
                    + 4 * keys[pg.K_DOWN]
                    + 8 * keys[pg.K_UP]
                    + 64 * (keys[pg.K_x] or keys[pg.K_LALT])
                    + 128 * (keys[pg.K_z] or keys[pg.K_LCTRL] or keys[pg.K_SPACE])
                )
                panel = 0
                for key, bit in [
                    (pg.K_5, 4),
                    (pg.K_6, 8),
                    (pg.K_9, 16),
                    (pg.K_1, 1),
                    (pg.K_2, 2),
                ]:
                    if pulses[key] or (args.native_arcade and keys[key]):
                        panel |= bit
                        pulses[key] = max(0, pulses[key] - 1)
                if args.native_arcade:
                    other = (
                        keys[pg.K_l]
                        + 2 * keys[pg.K_j]
                        + 4 * keys[pg.K_k]
                        + 8 * keys[pg.K_i]
                        + 64 * keys[pg.K_o]
                        + 128 * keys[pg.K_u]
                    )
                    if not board.service and board.side:
                        if dip & 512:
                            buttons |= other
                        elif not other:
                            other = buttons
                    buttons |= other << 8
                if demo:
                    buttons, panel = demo_input(replay_tick)
                    replay_tick += 1
                if cavern_demo:
                    if bonus_demo:
                        if board.number < bonus_target:
                            board.bonus_step(bonus_target)
                        elif args.last_ending_demo:
                            from game.cabinet import bonus_input

                            board.tick(bonus_input(board.number + 1))
                        cavern_demo = board.number < bonus_target or (
                            args.last_ending_demo and not board.game_over
                        )
                    elif works_demo:
                        if board.number < works_target:
                            board.works_step(works_target)
                        elif args.ending_demo:
                            board.bydo_step()
                        elif args.press_demo:
                            board.press_step()
                        cavern_demo = board.number < works_target or (
                            (args.press_demo or args.ending_demo)
                            and not board.completed
                        )
                    elif maze_demo:
                        board.maze_step(maze_target)
                        cavern_demo = board.number < maze_target
                    elif args.snake_demo:
                        board.snake_step()
                        cavern_demo = board.number < 32433
                    elif args.garden_demo:
                        board.garden_step()
                        cavern_demo = board.number < 22752
                    elif args.attack_demo:
                        board.battleship_step()
                        cavern_demo = not board.completed
                    else:
                        target_tick = 17259 if args.battleship_demo else 8820
                        board.cavern_step(target_tick)
                        cavern_demo = board.number < target_tick
                elif boss_demo:
                    board.boss_step()
                elif ground_demo:
                    board.ground_step()
                elif weapon_demo:
                    from game.weapon_demo import step as weapon_step

                    weapon_step(board)
                elif force_demo:
                    board.demo_step()
                else:
                    board.tick(buttons, panel)
                commands = board.sound_commands
                if demo and board.r[0x2FCD] == 9:
                    demo = False
            pixels = render(rom, board, visible)
            if args.native_arcade and not board.service and board.r[0x2F1A]:
                pixels = pixels[::-1, ::-1]
            title = "R-Type"
            if native_campaign:
                if cavern_demo:
                    destination = next(
                        name
                        for active, name in (
                            (args.last_ending_demo, "Second ending"),
                            (args.bonus_demo, "Bonus game"),
                            (args.ending_demo, "Force attack"),
                            (args.core_demo, "Bydo core"),
                            (args.final_demo, "Stage 8"),
                            (args.press_demo, "Press attack"),
                            (args.disposal_demo, "Disposal room"),
                            (args.works_demo, "Works"),
                            (args.room_demo, "Machine room"),
                            (args.maze_demo, "Maze"),
                            (args.snake_demo, "Snakes"),
                            (args.attack_demo, "Core attack"),
                            (args.garden_demo, "Garden"),
                            (through_three, "Battleship"),
                            (True, "Cavern"),
                        )
                        if active
                    )
                    title = f"{destination} | Tick {board.number} | F4 take over"
                elif args.native_arcade and board.panel_hint:
                    title = board.panel_hint
                elif board.waiting:
                    title = (
                        "Native · both loops | 5 coin  1 start"
                        if second_loop
                        else (
                            "Native Stage 1 | 5 coin  1 start"
                            if args.native_stage1
                            else (
                                f"Native Stages 1–{last_stage} | 5 coin  1 start"
                                if through_three
                                else "Native Stages 1 + 2 | 5 coin  1 start"
                            )
                        )
                    )
                else:
                    mode = (
                        "Protected"
                        if args.invincible
                        else f"{board.r[board.lives_at]} lives"
                    )
                    label = NAMES.get(board.r[60], "?") if board.r[62] >= 2 else "Basic"
                    stage_number = board.r[0x2FCD] or 1
                    location = (
                        f"Loop 2 · Stage {stage_number-8}"
                        if stage_number > 8
                        else f"Stage {stage_number}"
                    )
                    title = f"Native {location} | {mode} | {board.score:07d} | F7 {label} | {board.force_status} | Tick {board.number}"
            elif args.native_opening:
                mode = (
                    "Force demo | F4 take over"
                    if force_demo
                    else "Native Stage 1 | X launch/recall"
                )
                if ground_demo:
                    mode = (
                        "Fast-forward to ground enemy"
                        if board.number < 6060
                        else "Ground enemy | F4 take over"
                    )
                if weapon_demo:
                    mode = "Weapons | F4 take over"
                if boss_demo:
                    mode = (
                        "Fast-forward to Dobkeratops"
                        if board.number < 7180
                        else "Dobkeratops | F4 take over"
                    )
                power = board.r[62]
                label = NAMES.get(board.r[60], "?") if power >= 2 else "Basic"
                title = f"{mode} | F7 {label} L{power} | {board.force_status} | Tick {board.number} | {board.score:07d} | Protected loop"
            elif args.invincible:
                title += " | Protected"
            if args.native_arcade and not args.score_demo:
                if board.service:
                    title = "Service | 1+2 menu | Up/Down select | Ctrl enter | F2 exit"
                elif board.waiting:
                    title = "World | 5/6 coin   1/2 start   F1 DIP   F2 service"
                elif board.r[0x2F1F]:
                    title = f"P{board.side+1} | " + title
            if demo:
                title = f"Bydo demo | Tick {replay_tick-1} | F4 take control"
            if paused:
                title += f" | A {board.playfield[:2]} B {board.playfield[2:]}"
            if paused:
                title += " | PAUSED"
        if audio:
            audio.checkpoint = args.stage
            audio.update(commands, paused or stage is not None)
            if not audio.music_on:
                title += " | Music off"
            if not audio.effects_on:
                title += " | SFX off"
        layers = "".join(label for label, on in zip("FBS", visible) if on)
        caption = f"R-Type | {title} | {layers} | Tab switch"
        if caption != last_title:
            pg.display.set_caption(caption)
            last_title = caption
        if native is None or native.get_height() != len(pixels):
            native = pg.Surface((384, len(pixels))).convert()
            target = None
        if target is None:
            screen.fill("black")
            rect = native.get_rect().fit(screen.get_rect())
            target = screen.subsurface(rect)
        pg.surfarray.blit_array(native, pixels.swapaxes(0, 1))
        if capture:
            folder = ROOT / "screenshots"
            folder.mkdir(exist_ok=True)
            pg.image.save(native, str(folder / f"rtype_{time.time_ns()}.png"))
        pg.transform.scale(native, target.get_size(), target)
        clock.wait()
        pg.display.flip()


if __name__ == "__main__":
    try:
        main()
    finally:
        pg.quit()
