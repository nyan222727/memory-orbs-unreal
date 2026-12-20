"""X01 (rm -rf) presentation for the campus editor study. BP_MemoryStory owns E and the exit."""
import random
from pathlib import Path
import unreal as ue

ROOT = '/Game/MemoryOrbs/haohao'
GAME = ue.GameplayStatics
CUT = 2.65
DELETE_SECONDS = 2.2
DELETE_END = CUT + DELETE_SECONDS
REVEAL = DELETE_END + 1.5
END_TEXT = REVEAL + 3.0

BOOT_SECONDS = 2.55
LOGIN_TYPE_START = BOOT_SECONDS + 0.35
LOGIN_TYPE_END = LOGIN_TYPE_START + 0.96
LOGIN_ENTER = LOGIN_TYPE_END + 0.14
REBOOT_BLACK = LOGIN_ENTER + 0.16
REBOOT_DONE = REBOOT_BLACK + 0.30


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


def boot_line_count(elapsed):
    """Authentic systemd burst pacing over 32 log lines in BOOT_SECONDS."""
    if elapsed <= 0.:
        return 0.
    if elapsed < 0.45:
        return 1. + (elapsed / 0.45) * 5.
    if elapsed < 0.68:
        # Brief mount pause on /campus/chuming-hall (3DGS).
        return 6.
    if elapsed < 1.75:
        return 6. + ((elapsed - 0.68) / 1.07) * 18.
    t = min(1., (elapsed - 1.75) / max(0.01, BOOT_SECONDS - 1.75))
    return 24. + t * 8.


class VoidMemory:
    def __init__(self, world, pawn, story, orb_class, on_reboot=None):
        self.story = story
        self.pawn = pawn
        self.orb_class = orb_class
        self.on_reboot = on_reboot
        self.door = story.get_editor_property('Door')
        self.orb = spawn_x01(world, orb_class)
        self.memory = self.orb.get_editor_property('Memory')
        self.started = None
        self.delete_started = False
        self.void_entered = False
        self.door_shown = False
        self.muted = False
        self.depth_writers = []
        self.delete_queue = []
        self.deleted_orbs = []
        self.reboot_started = None
        self.reboot_reset_done = False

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
        self.mix.set_editor_property('fade_out_time', .18)

        self.pp = pawn.call_method('AddComponentByClass', (
            ue.PostProcessComponent.static_class(), False, ue.Transform(), False))
        self.pp.unbound = True
        self.pp.priority = 100.
        self.pp.blend_weight = 0.

        sources = Path(__file__).parent / 'Sources'
        self.material = ue.MaterialLibrary.create_dynamic_material_instance(
            pawn, ue.load_asset(ROOT + '/Materials/M_Landmine_Void'))
        self.material.set_texture_parameter_value(
            'Words', ue.RenderingLibrary.import_file_as_texture2d(pawn, str(sources / 'X01.png')))
        self.pp.add_or_update_blendable(self.material, 1.)

        self.after = ue.MaterialLibrary.create_dynamic_material_instance(
            pawn, ue.load_asset(ROOT + '/Materials/M_X01_After'))
        self.after.set_texture_parameter_value(
            'BootLog', ue.RenderingLibrary.import_file_as_texture2d(pawn, str(sources / 'X01_BootLog.png')))
        self.after.set_texture_parameter_value(
            'LoginUI', ue.RenderingLibrary.import_file_as_texture2d(pawn, str(sources / 'X01_LyLogin.png')))
        self.pp.add_or_update_blendable(self.after, 0.)

    def nearby(self):
        if self.reboot_started is not None:
            return False
        return self.orb and ue.SystemLibrary.is_valid(self.orb) and self.orb.get_editor_property('bInside')

    def is_rebooting(self):
        return self.reboot_started is not None

    def start_delete(self):
        GAME.play_sound2d(self.pawn, self.enter)
        self.delete_queue.clear()
        self.deleted_orbs.clear()
        orbs = [
            actor for actor in GAME.get_all_actors_of_class(self.pawn, self.orb_class)
            if not actor.get_editor_property('hidden')
        ]
        rng = random.Random(42)
        others = [a for a in orbs if a != self.orb]
        rng.shuffle(others)
        # Vanish surrounding orbs one-by-one, then X01 itself near the end.
        ordered = others + ([self.orb] if self.orb in orbs else [])
        n = max(1, len(ordered))
        for i, actor in enumerate(ordered):
            threshold = 0.04 + 0.88 * (i / max(1, n - 1)) if n > 1 else 0.5
            self.delete_queue.append((threshold, actor))

    def enter_void(self):
        for _, actor in self.delete_queue:
            if ue.SystemLibrary.is_valid(actor):
                actor.set_actor_hidden_in_game(True)
                self.deleted_orbs.append(actor)
        self.delete_queue.clear()

        # Isolate the exit door in Custom Depth during the blackout.
        for actor in GAME.get_all_actors_of_class(self.pawn, ue.Actor):
            for mesh in actor.get_components_by_class(ue.PrimitiveComponent):
                if mesh != self.door and mesh.get_editor_property('render_custom_depth'):
                    self.depth_writers.append(mesh)
                    mesh.set_render_custom_depth(False)
        for param, v in [('DoorOrigin', self.door.get_world_location()),
                         ('DoorAxis', self.door.get_forward_vector())]:
            self.material.set_vector_parameter_value(param, ue.LinearColor(v.x, v.y, v.z, 1.))
        self.material.set_scalar_parameter_value('DeleteProgress', 1.)
        self.material.set_scalar_parameter_value('Blackout', 1.)
        if not self.muted:
            GAME.push_sound_mix_modifier(self.pawn, self.mix)
            self.muted = True
        # Face the terminal door once while the screen is black. Leave look and movement free.
        cam = GAME.get_player_camera_manager(self.pawn, 0)
        target = self.door.get_world_location() + ue.Vector(0, 0, 110)
        look = ue.MathLibrary.find_look_at_rotation(cam.get_camera_location(), target)
        GAME.get_player_controller(self.pawn, 0).set_control_rotation(look)

    def leave_void(self, now):
        for mesh in self.depth_writers:
            if ue.SystemLibrary.is_valid(mesh):
                mesh.set_render_custom_depth(True)
        self.depth_writers.clear()
        self.started = None
        self.delete_started = False
        self.void_entered = False
        self.door_shown = False

        # Begin GRUB/systemd boot log -> Ly (i3) login -> true campus reboot.
        self.reboot_started = now
        self.reboot_reset_done = False
        self.pp.add_or_update_blendable(self.material, 0.)
        self.pp.add_or_update_blendable(self.after, 1.)
        self.pp.blend_weight = 1.
        self.after.set_scalar_parameter_value('Mode', 1.)
        self.after.set_scalar_parameter_value('Progress', 1.)
        self.after.set_scalar_parameter_value('Cursor', 1.)
        pc = GAME.get_player_controller(self.pawn, 0)
        pc.set_ignore_move_input(True)
        pc.set_ignore_look_input(True)

    def update_reboot(self, now):
        elapsed = now - self.reboot_started
        if elapsed < BOOT_SECONDS:
            self.after.set_scalar_parameter_value('Mode', 1.)
            self.after.set_scalar_parameter_value('Progress', boot_line_count(elapsed))
            return
        if elapsed < REBOOT_BLACK:
            self.after.set_scalar_parameter_value('Mode', 2.)
            if elapsed < LOGIN_TYPE_START:
                typed = 0.
                cursor = 1. if int(elapsed * 2.5) % 2 == 0 else 0.
            elif elapsed < LOGIN_TYPE_END:
                t = (elapsed - LOGIN_TYPE_START) / max(0.01, LOGIN_TYPE_END - LOGIN_TYPE_START)
                typed = min(8., 1. + int(t * 8.))
                cursor = 1.
            else:
                typed = 8.
                cursor = 1. if int(elapsed * 3.0) % 2 == 0 else 0.
            self.after.set_scalar_parameter_value('Progress', typed)
            self.after.set_scalar_parameter_value('Cursor', cursor)
            return
        if not self.reboot_reset_done:
            self.reboot_reset_done = True
            for actor in self.deleted_orbs:
                if ue.SystemLibrary.is_valid(actor):
                    actor.set_actor_hidden_in_game(False)
            self.deleted_orbs.clear()
            if self.on_reboot:
                self.on_reboot()
            if self.muted:
                GAME.pop_sound_mix_modifier(self.pawn, self.mix)
                self.muted = False
        if elapsed < REBOOT_DONE:
            self.after.set_scalar_parameter_value('Mode', 3.)
            return
        self.after.set_scalar_parameter_value('Mode', 0.)
        self.pp.add_or_update_blendable(self.after, 0.)
        self.pp.blend_weight = 0.
        pc = GAME.get_player_controller(self.pawn, 0)
        pc.set_ignore_move_input(False)
        pc.set_ignore_look_input(False)
        self.reboot_started = None

    def update(self, now):
        if self.reboot_started is not None:
            self.update_reboot(now)
            return
        state = self.story.get_editor_property('State')
        active = state == 1 and self.story.get_editor_property('Memory') == self.memory
        if not active:
            if self.started is not None:
                self.leave_void(now)
            return
        if self.started is None:
            self.started = now
            self.delete_started = False
            self.void_entered = False
            self.door_shown = False
            self.material.set_scalar_parameter_value('Blackout', 0.)
            self.material.set_scalar_parameter_value('DeleteProgress', 0.)
            self.material.set_scalar_parameter_value('Cursor', 1.)
            self.pp.add_or_update_blendable(self.after, 0.)
            self.pp.add_or_update_blendable(self.material, 1.)
            self.door.set_visibility(False)
            self.pp.blend_weight = 1.
            GAME.play_sound2d(self.pawn, self.keys)
        age = now - self.started
        if not self.delete_started and age >= CUT:
            self.delete_started = True
            self.start_delete()
        if CUT <= age < DELETE_END:
            t = (age - CUT) / DELETE_SECONDS
            self.material.set_scalar_parameter_value('DeleteProgress', min(1., t ** 1.65))
            while self.delete_queue and self.delete_queue[0][0] <= t:
                _, actor = self.delete_queue.pop(0)
                if ue.SystemLibrary.is_valid(actor):
                    actor.set_actor_hidden_in_game(True)
                    self.deleted_orbs.append(actor)
        if not self.void_entered and age >= DELETE_END:
            self.void_entered = True
            self.enter_void()
        if not self.door_shown and age >= REVEAL:
            self.door_shown = True
            self.door.set_visibility(True)
        if age >= REVEAL:
            self.material.set_scalar_parameter_value('Cursor', 1. if int(age * 2.2) % 2 == 0 else 0.)
        line = 1. if .55 <= age < CUT else 2. if REVEAL <= age < END_TEXT else 0.
        self.material.set_scalar_parameter_value('Line', line)
