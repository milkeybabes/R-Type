"""Direct Python object dispatch. No register state or CPU library required."""

from .actor_memory import ActorMemory
from .ship_actions import ShipActions
from .shot_actions import ShotActions
from .enemy_actions import EnemyActions
from .opening_events import OpeningEvents
from .walker import Walker
from .force import word
from .carrier import Carrier
from .stage_clear import StageClear
from .heavy import Heavy
from .dobkeratops import Dobkeratops
from .rotor import Rotor
from .missiles import Missiles
from .satellites import Satellites
from .lobber import Lobber
from .pursuer import Pursuer
from .force_actions import ForceActions
from .force_weapons import ForceWeapons


from .fleet import Fleet
from .garden import Garden
from .snakes import Snakes
from .maze import Maze
from .works import Works
from .bydo import Bydo
from .cavern import Cavern


class Actors(
    Bydo,
    Works,
    Maze,
    Snakes,
    Garden,
    Fleet,
    Cavern,
    ShipActions,
    ShotActions,
    EnemyActions,
    OpeningEvents,
    Walker,
    Carrier,
    Rotor,
    Heavy,
    Dobkeratops,
    StageClear,
    Missiles,
    Satellites,
    ForceActions,
    ForceWeapons,
    Pursuer,
    Lobber,
    ActorMemory,
):
    def __init__(self, program, ram, read, write, calls, speeds, gauges):
        super().__init__(program, ram, read, write, calls)
        self.speeds = speeds
        self.gauges = gauges
        self.routes = {
            0x9D15: self.boss_setup,
            0x9E80: self.boss_control,
            0x9EC8: self.boss_control,
            0x9F26: self.jaws,
            0x9F39: self.jaws,
            0x9F9B: self.core,
            0xA033: self.core,
            0xA070: self.core,
            0xA130: self.core_burst,
            **{pc: self.spit for pc in (0xA207, 0xA278, 0xA2C0, 0xA318)},
            **{pc: self.anchor for pc in (0xA363, 0xA384, 0xA3E9)},
            **{pc: self.tail for pc in (0xA435, 0xA507, 0xA533, 0xA5A3)},
            0x10020: self.core_flash,
            0xEB00: self.tile_burst,
            0xEB1C: self.tile_burst,
            0xEBB6: self.explosion,
            0xF7C1: self.delayed_cue,
            **{
                pc: self.heavy
                for pc in (
                    0x650D,
                    0x65E3,
                    0x6643,
                    0x66BD,
                    0x671B,
                    0x6774,
                    0x6780,
                    0x678C,
                    0x6792,
                    0x6859,
                    0x692F,
                    0x697C,
                )
            },
            **{pc: self.heavy_round for pc in (0x6AC8, 0x6BD5, 0x6C7D)},
            0x3150: self.satellite,
            0x3311: self.satellite,
            0x6ECB: self.rotor_setup,
            0x6F4F: self.rotor_control,
            0x7037: self.rotor_link,
            0x7115: self.rotor_link,
            0x7227: self.rotor_bullet,
            **{
                pc: self.delay_ray
                for pc in (0x46B1, 0x46DD, 0x488E, 0x48BA, 0x4B63, 0x4B9B)
            },
            **{pc: self.ray for pc in (0x4711, 0x48EE, 0x4BC9)},
            **{pc: self.ray_impact for pc in (0x4867, 0x496A, 0x4D00, 0x5288)},
            0x4DCF: self.helix,
            0x506A: self.helix,
            0x520F: self.side_ray,
            0x5242: self.side_ray,
            0x8DB0: self.chaser,
            0x8EEE: self.chaser,
            **{
                pc: self.lobber
                for pc in (0x7A07, 0x7902, 0x799F, 0x7A54, 0x7AAC, 0x7B19)
            },
            0x7C0E: self.arc,
            0x7C91: self.arc,
            0xEBAE: self.explosion,
            0x8538: self.pursuer,
            0x86D6: self.pursuer,
            0x87DF: self.pursuer_flash,
            0x882C: self.pursuer_bolt,
            0xEC17: self.explosion,
            0xEC2D: self.explosion,
            **{pc: self.carrier for pc in (0x5A29, 0x5A20, 0x5AC0, 0x5B04, 0x5BB1)},
            0x5C6A: self.pickup,
            0x5D14: self.speed_flash,
            # The first two gaps are 38 bytes, subsequent gaps are 40.
            **{
                pc: self.selector for pc in (0x3D5A, 0x3D80, *range(0x3DA6, 0x40EF, 40))
            },
            0x1FA7: self.event,
            0x61FE: self.formation,
            0xE8A5: self.star_source,
            0xE968: self.star,
            **{
                pc: self.walker
                for pc in (0x5E2B, 0x5EE9, 0x5F4D, 0x5F9F, 0x5FA4, 0x603E, 0x60A6)
            },
            0x233D: self.launch,
            0x2427: self.flight,
            0x2830: self.charging_light,
            0x284A: self.charging_light,
            0x28CE: self.orb,
            0x2981: self.orb,
            0x2A14: self.orb,
            0x2BCC: self.launch_flash,
            0x3470: self.history,
            0x34FF: self.standby,
            0x36FB: self.standby,
            0x3704: self.arm_missile,
            0x376D: self.arm_missile,
            0x37A1: self.missile,
            0x3912: self.missile,
            0x3A6D: self.missile,
            0x3BDC: self.missile,
            0x3A0A: self.missile_burst,
            0x3CD4: self.missile_burst,
            0x3764: self.standby,
            0x30E5: self.bit_standby,
            0x32A6: self.bit_standby,
            0x52D8: self.arm,
            0x52AF: self.flash,
            0x5340: self.pellet,
            0x4157: self.spark,
            0x42A7: self.forward,
            0x42C4: self.forward,
            0x34B6: self.wave_flash,
            0x35D9: self.wave,
            0x36C3: self.wave_impact,
            0xE9CD: self.drift,
            0xFFED: self.blink,
            0xEA01: self.bullet,
            0xEA91: self.bullet_fade,
            0x5DA2: self.flyer,
            0x628E: self.flyer,
            0x8AEA: self.turret,
            0x8AD3: self.turret,
            0xA48B: self.segment,
            0xEBBE: self.explosion,
            0xEBD4: self.explosion,
        }

    def dispatch(self, slot, target):
        if target in (0x1FA6, 0x4116):
            return True
        fn = self.routes.get(target)
        if fn is None:
            return False
        obj = memoryview(self.r)[slot : slot + (128 if slot == 32 else 64)]
        return fn(slot, obj) is not False
