"""X01 presentation for the campus editor study. BP_MemoryStory owns E and the exit."""
from pathlib import Path
import unreal as ue

ROOT = '/Game/MemoryOrbs/haohao'
GAME = ue.GameplayStatics
CUT = 2.65
REVEAL = CUT + 2.
END_TEXT = REVEAL + 3.


def spawn_x01(world, orb_class):
    # Keep both demo positions. This right-hand clearing is outside all 20 triggers.
    memory = ue.load_asset('/Game/MemoryOrbs/Data/Orbs/DA_Orb_X01')
    transform = ue.Transform(location=ue.Vector(-720, 275, 210))
    lib = ue.get_default_object(GAME)
    scale = ue.SpawnActorScaleMethod.MULTIPLY_WITH_ROOT
    orb = lib.call_method('BeginDeferredActorSpawnFromClass', (
        world, orb_class, transform, ue.SpawnActorCollisionHandlingMethod.ALWAYS_SPAWN, None, scale))
    orb.set_editor_property('Memory', memory)
    lib.call_method('FinishSpawningActor', (orb, transform, scale))
    orb.get_editor_property('Trigger').set_sphere_radius(190., True)
    orb.get_editor_property('OrbMesh').set_world_scale3d(ue.Vector(.84, .84, .84))
    prompt = orb.get_editor_property('Prompt')
    if prompt:
        prompt.set_visibility(ue.SlateVisibility.COLLAPSED)
    return orb


class VoidMemory:
    def __init__(self, world, pawn, story, orb_class):
        self.story = story
        self.pawn = pawn
        self.door = story.get_editor_property('Door')
        self.orb = spawn_x01(world, orb_class)
        self.memory = self.orb.get_editor_property('Memory')
        self.started = None
        self.muted = False
        self.depth_writers = []
        self.keys = ue.load_asset(ROOT + '/Sounds/S_X01_Keys')
        self.enter = ue.load_asset(ROOT + '/Sounds/S_X01_Enter')
        self.mix = ue.new_object(ue.SoundMix, outer=pawn)
        # UDS weather has its own sound class outside the engine Master tree.
        effects = []
        for path in ('/Engine/EngineSounds/Master', '/Game/UltraDynamicSky/Sound/UDS_Weather'):
            sound_class = ue.load_asset(path)
            if sound_class:
                adjust = ue.SoundClassAdjuster()
                adjust.set_editor_property('sound_class_object', sound_class)
                adjust.set_editor_property('apply_to_children', True)
                adjust.set_editor_property('volume_adjuster', 0.)
                effects.append(adjust)
        self.mix.set_editor_property('sound_class_effects', effects)
        self.mix.set_editor_property('duration', -1.)
        self.mix.set_editor_property('fade_in_time', 0.)
        self.mix.set_editor_property('fade_out_time', .12)

        self.pp = pawn.call_method('AddComponentByClass', (
            ue.PostProcessComponent.static_class(), False, ue.Transform(), False))
        self.pp.unbound = True
        self.pp.priority = 100.
        self.pp.blend_weight = 0.
        self.material = ue.MaterialLibrary.create_dynamic_material_instance(
            pawn, ue.load_asset(ROOT + '/Materials/M_Landmine_Void'))
        texture = ue.RenderingLibrary.import_file_as_texture2d(
            pawn, str(Path(__file__).parent / 'Sources/X01.png'))
        self.material.set_texture_parameter_value('Words', texture)
        self.pp.add_or_update_blendable(self.material, 1.)

    def nearby(self):
        return self.orb and ue.SystemLibrary.is_valid(self.orb) and self.orb.get_editor_property('bInside')

    def cut(self):
        GAME.play_sound2d(self.pawn, self.enter)
        # The study's orb shells also write to custom depth. Isolate the door
        # without hiding the environment, changing collisions or editing the map.
        for actor in GAME.get_all_actors_of_class(self.pawn, ue.Actor):
            for mesh in actor.get_components_by_class(ue.PrimitiveComponent):
                if mesh != self.door and mesh.get_editor_property('render_custom_depth'):
                    self.depth_writers.append(mesh)
                    mesh.set_render_custom_depth(False)
        for param, v in [('DoorOrigin', self.door.get_world_location()),
                         ('DoorAxis', self.door.get_forward_vector())]:
            self.material.set_vector_parameter_value(param, ue.LinearColor(v.x, v.y, v.z, 1.))
        self.material.set_scalar_parameter_value('Blackout', 1.)
        # Face the exit once while the screen is black. Leave look and movement free.
        cam = GAME.get_player_camera_manager(self.pawn, 0)
        target = self.door.get_world_location() + ue.Vector(0, 0, 110)
        look = ue.MathLibrary.find_look_at_rotation(cam.get_camera_location(), target)
        GAME.get_player_controller(self.pawn, 0).set_control_rotation(look)

    def reset(self):
        self.pp.blend_weight = 0.
        if self.muted:
            GAME.pop_sound_mix_modifier(self.pawn, self.mix)
            self.muted = False
        for mesh in self.depth_writers:
            if ue.SystemLibrary.is_valid(mesh):
                mesh.set_render_custom_depth(True)
        self.depth_writers.clear()
        self.started = None

    def update(self, now):
        active = (self.story.get_editor_property('State') == 1
                  and self.story.get_editor_property('Memory') == self.memory)
        if not active:
            if self.started is not None:
                self.reset()
            return
        if self.started is None:
            self.started = now
            self.previous = -1.
            self.material.set_scalar_parameter_value('Blackout', 0.)
            self.door.set_visibility(False)
            self.pp.blend_weight = 1.
            GAME.play_sound2d(self.pawn, self.keys)
        age = now - self.started
        if self.previous < CUT <= age:
            self.cut()
        if not self.muted and age >= CUT + .16:
            GAME.push_sound_mix_modifier(self.pawn, self.mix)
            self.muted = True
        if self.previous < REVEAL <= age:
            self.door.set_visibility(True)
        line = 1. if .55 <= age < CUT else 2. if REVEAL <= age < END_TEXT else 0.
        self.material.set_scalar_parameter_value('Line', line)
        self.previous = age
