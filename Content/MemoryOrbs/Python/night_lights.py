"""Editor-play night for the haohao levels.

Lvl_ThirdPerson drives MPC_Night from its level Blueprint. The haohao levels have no such
Blueprint (orb_study.py adds M_PP_NightLights_Ground at weight 0), so this does the same job:
every frame NightAmount follows Curve_NightAmount at the Ultra Dynamic Sky time of day, and the
night-light post process is switched on while it is above zero.
"""
import builtins
import unreal as ue

LEVELS = {'L_OrbStudy', 'L_OrbStudy_B08', 'L_OrbExplore'}
GAME = ue.GameplayStatics
EDITOR = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
MPC = ue.load_asset('/Game/MPC_Night')
CURVE = ue.load_asset('/Game/Curve_NightAmount')
SHADER = ue.load_asset('/Game/MemoryOrbs/Materials/M_PP_NightLights_Ground')
SKY_CLASS = '/Game/UltraDynamicSky/Blueprints/Ultra_Dynamic_Sky.Ultra_Dynamic_Sky_C'
RECEIVER_CLASS = '/Game/MemoryOrbs/Blueprints/BP_MemoryReceiver.BP_MemoryReceiver_C'


class Night:
    def __init__(self):
        self.world = None
        self.sky = self.post = None  # tick runs before the first world change too

    def tick(self, delta):
        world = EDITOR.get_game_world()
        if world != self.world:
            self.world = world
            self.sky = self.post = None
            self.weight = None
            if not world or GAME.get_current_level_name(world) not in LEVELS:
                return
            self.sky = GAME.get_actor_of_class(world, ue.load_class(None, SKY_CLASS))
            receiver = GAME.get_actor_of_class(world, ue.load_class(None, RECEIVER_CLASS))
            self.post = receiver.get_component_by_class(ue.PostProcessComponent) if receiver else None
        if not self.sky or not self.post:
            return
        night = max(0., CURVE.get_float_value(self.sky.get_editor_property('Time of Day')))
        ue.MaterialLibrary.set_scalar_parameter_value(world, MPC, 'NightAmount', night)
        weight = 1. if night > 0. else 0.
        if weight != self.weight:
            # orb_study.py adds the blendable at weight 0 on the first frame; this keeps it in step.
            self.post.add_or_update_blendable(SHADER, weight)
            self.weight = weight


old = getattr(builtins, '_memory_orbs_night_handle', None)
if old is not None:
    ue.unregister_slate_post_tick_callback(old)
night = Night()
builtins._memory_orbs_night = night
builtins._memory_orbs_night_handle = ue.register_slate_post_tick_callback(night.tick)
