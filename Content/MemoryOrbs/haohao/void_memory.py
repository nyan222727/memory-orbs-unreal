"""X01 (rm -rf) presentation aligned with the teammate's narrative style.

Flow:
  1. Disguised as a normal orb; pressing E starts typing audio + bottom typewriter subtitle.
  2. Waits for the player to press Enter (subtle [ Enter ] cue).
  3. Breathing-room progressive deletion: 1-2 orbs & sparse 3D chunks vanish, half-beat pause,
     then accelerating erasure of orbs + 3DGS world + soft audio fade to silence.
  4. Pitch-black void -> pure luminous terminal-green light door + bottom typewriter subtitle.
  5. Walking through door -> soft green-to-black portal flash -> systemd [ OK ] boot scroll ->
     Ly 1.4.1 (i3) login screen awaiting the player's second Enter.
  6. Second Enter -> true reboot (spawn, DA_Base, all orbs restored) -> smooth fade-in from
     black + gentle wake-up look-around + bottom typewriter subtitle ("……還好，都還在。").
"""
import json
import math
import random
from pathlib import Path
import unreal as ue

ROOT = '/Game/MemoryOrbs/haohao'
GAME = ue.GameplayStatics

DELETE_SECONDS = 2.60
VOID_DARK_HOLD = 1.40
PORTAL_FLASH_SECONDS = 0.48
BOOT_SECONDS = 2.55
LY_TYPE_START = 0.35
LY_TYPE_END = 1.25
WAKE_BLACK = 0.30
WAKE_FADE_END = 1.35
WAKE_LOOK_START = 0.55
WAKE_LOOK_END = 2.15
WAKE_SUB_START = 0.85
WAKE_SUB_TYPE_END = 1.95
WAKE_SUB_FADE_START = 3.20
WAKE_DONE = 3.85


def smooth(x):
    x = min(1., max(0., x))
    return x * x * (3. - 2. * x)


def delete_curve(t):
    """Breathing-room deletion: brief initial shock, eerie half-beat hold, then cascade."""
    t = min(1., max(0., t))
    if t < 0.22:
        return 0.08 * smooth(t / 0.22)
    if t < 0.33:
        return 0.08
    u = (t - 0.33) / 0.67
    return 0.08 + 0.92 * (u ** 1.65)


def boot_line_count(elapsed):
    """Authentic systemd burst pacing over 32 log lines in BOOT_SECONDS."""
    if elapsed <= 0.:
        return 0.
    if elapsed < 0.45:
        return 1. + (elapsed / 0.45) * 5.
    if elapsed < 0.68:
        return 6.
    if elapsed < 1.75:
        return 6. + ((elapsed - 0.68) / 1.07) * 18.
    t = min(1., (elapsed - 1.75) / max(0.01, BOOT_SECONDS - 1.75))
    return 24. + t * 8.


def wake_yaw_offset(elapsed):
    """Gentle natural left-right-center look-around matching the teammate's wake-up motion."""
    if elapsed <= WAKE_LOOK_START or elapsed >= WAKE_LOOK_END:
        return 0.
    u = (elapsed - WAKE_LOOK_START) / (WAKE_LOOK_END - WAKE_LOOK_START)
    if u < 0.36:
        return -13. * smooth(u / 0.36)
    if u < 0.76:
        return -13. + 24. * smooth((u - 0.36) / 0.40)
    return 11. * (1. - smooth((u - 0.76) / 0.24))


def find_or_spawn_x01(world, orb_class, allow_spawn=True):
    """Reuse an X01 orb already placed in the map (e.g. Lvl_HSS_Merged), or spawn in L_OrbExplore."""
    memory = ue.load_asset('/Game/MemoryOrbs/Data/Orbs/DA_Orb_X01')
    for actor in GAME.get_all_actors_of_class(world, orb_class):
        if actor.get_editor_property('Memory') == memory:
            return actor, False
    if not allow_spawn:
        return None, False
    # Keep both demo positions. This right-hand clearing is outside all 20 triggers.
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
    return orb, True


class VoidMemory:
    def __init__(self, world, pawn, story, orb_class, on_reboot=None, allow_spawn=True):
        self.story = story
        self.pawn = pawn
        self.orb_class = orb_class
        self.on_reboot = on_reboot
        self.door = story.get_editor_property('Door')
        self.orb, self.spawned = find_or_spawn_x01(world, orb_class, allow_spawn=allow_spawn)
        self.memory = ue.load_asset('/Game/MemoryOrbs/Data/Orbs/DA_Orb_X01')

        self.phase = 'idle'
        self.phase_start = 0.
        self.muted = False
        self.depth_writers = []
        self.delete_queue = []
        self.deleted_orbs = []
        self.door_shown = False
        self.reboot_reset_done = False
        self.input_locked = False
        self.wake_base_rot = None
        self.forced_enter = False

        self.enter_keys = []
        for kname in ('Enter', 'NumPadEnter'):
            k = ue.Key()
            k.set_editor_property('key_name', kname)
            self.enter_keys.append(k)

        sources = Path(__file__).parent / 'Sources'
        self.spans = json.loads((sources / 'X01_spans.json').read_text(encoding='utf-8'))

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
        self.mix.set_editor_property('fade_in_time', .45)
        self.mix.set_editor_property('fade_out_time', .55)

        self.pp = pawn.call_method('AddComponentByClass', (
            ue.PostProcessComponent.static_class(), False, ue.Transform(), False))
        self.pp.unbound = True
        self.pp.priority = 100.
        self.pp.blend_weight = 0.

        words_tex = ue.RenderingLibrary.import_file_as_texture2d(pawn, str(sources / 'X01.png'))
        self.material = ue.MaterialLibrary.create_dynamic_material_instance(
            pawn, ue.load_asset(ROOT + '/Materials/M_Landmine_Void'))
        self.material.set_texture_parameter_value('Words', words_tex)
        self.pp.add_or_update_blendable(self.material, 1.)

        self.after = ue.MaterialLibrary.create_dynamic_material_instance(
            pawn, ue.load_asset(ROOT + '/Materials/M_X01_After'))
        self.after.set_texture_parameter_value(
            'BootLog', ue.RenderingLibrary.import_file_as_texture2d(pawn, str(sources / 'X01_BootLog.png')))
        self.after.set_texture_parameter_value(
            'LoginUI', ue.RenderingLibrary.import_file_as_texture2d(pawn, str(sources / 'X01_LyLogin.png')))
        self.after.set_texture_parameter_value('Words', words_tex)
        self.pp.add_or_update_blendable(self.after, 0.)

    def _enter_pressed(self):
        if self.forced_enter:
            self.forced_enter = False
            return True
        pc = GAME.get_player_controller(self.pawn, 0)
        for key in self.enter_keys:
            if pc.was_input_key_just_pressed(key):
                return True
        return False

    def trigger_enter(self):
        """Programmatic Enter hook for automated MCP PIE verification."""
        self.forced_enter = True

    def _set_input_lock(self, locked):
        if locked == self.input_locked:
            return
        pc = GAME.get_player_controller(self.pawn, 0)
        pc.set_ignore_move_input(locked)
        pc.set_ignore_look_input(locked)
        self.input_locked = locked

    def _set_subtitle(self, mat, line, progress, alpha):
        mat.set_scalar_parameter_value('Line', float(line))
        if line >= 1:
            left, right = self.spans[line - 1]
            reveal = left + (right - left) * min(1., max(0., progress))
        else:
            reveal = 0.
        mat.set_scalar_parameter_value('Reveal', reveal)
        mat.set_scalar_parameter_value('SubAlpha', min(1., max(0., alpha)))

    def nearby(self):
        if self.phase != 'idle':
            return False
        return self.orb and ue.SystemLibrary.is_valid(self.orb) and self.orb.get_editor_property('bInside')

    def is_overlay_active(self):
        return self.phase in ('portal_flash', 'boot_log', 'ly_login', 'wake_up')

    def start_delete(self, now):
        GAME.play_sound2d(self.pawn, self.enter)
        self.phase = 'deleting'
        self.phase_start = now
        self.delete_queue.clear()
        self.deleted_orbs.clear()
        orbs = [
            actor for actor in GAME.get_all_actors_of_class(self.pawn, self.orb_class)
            if not actor.get_editor_property('hidden')
        ]
        rng = random.Random(42)
        others = [a for a in orbs if a != self.orb]
        rng.shuffle(others)
        ordered = others + ([self.orb] if self.orb in orbs else [])
        n = len(ordered)
        for i, actor in enumerate(ordered):
            # First 2 orbs vanish early before the half-beat pause; rest cascade after.
            if i < 2:
                threshold = 0.05 + 0.12 * i
            else:
                frac = (i - 2) / max(1, n - 3)
                threshold = 0.35 + 0.57 * frac
            self.delete_queue.append((threshold, actor))

    def enter_void(self, now):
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
        self.material.set_scalar_parameter_value('EnterHint', 0.)
        self._set_subtitle(self.material, 0, 0., 0.)
        if not self.muted:
            GAME.push_sound_mix_modifier(self.pawn, self.mix)
            self.muted = True
        cam = GAME.get_player_camera_manager(self.pawn, 0)
        target = self.door.get_world_location() + ue.Vector(0, 0, 110)
        look = ue.MathLibrary.find_look_at_rotation(cam.get_camera_location(), target)
        GAME.get_player_controller(self.pawn, 0).set_control_rotation(look)
        self.phase = 'void'
        self.phase_start = now
        self.door_shown = False

    def leave_void(self, now):
        for mesh in self.depth_writers:
            if ue.SystemLibrary.is_valid(mesh):
                mesh.set_render_custom_depth(True)
        self.depth_writers.clear()
        self.door_shown = False
        self.reboot_reset_done = False

        # Soft green portal engulf -> black -> systemd [OK] scroll -> Ly (i3) login.
        self.phase = 'portal_flash'
        self.phase_start = now
        self.pp.add_or_update_blendable(self.material, 0.)
        self.pp.add_or_update_blendable(self.after, 1.)
        self.pp.blend_weight = 1.
        self.after.set_scalar_parameter_value('Mode', 1.)
        self.after.set_scalar_parameter_value('Progress', 0.)
        self.after.set_scalar_parameter_value('EnterHint', 0.)
        self._set_subtitle(self.after, 0, 0., 0.)
        self._set_input_lock(True)

    def _update_post_door(self, now):
        elapsed = now - self.phase_start
        if self.phase == 'portal_flash':
            p = min(1., elapsed / PORTAL_FLASH_SECONDS)
            self.after.set_scalar_parameter_value('Mode', 1.)
            self.after.set_scalar_parameter_value('Progress', p)
            if elapsed >= PORTAL_FLASH_SECONDS:
                self.phase = 'boot_log'
                self.phase_start = now
                self.after.set_scalar_parameter_value('Mode', 2.)
                self.after.set_scalar_parameter_value('Progress', 1.)
            return

        if self.phase == 'boot_log':
            self.after.set_scalar_parameter_value('Mode', 2.)
            self.after.set_scalar_parameter_value('Progress', boot_line_count(elapsed))
            if elapsed >= BOOT_SECONDS:
                self.phase = 'ly_login'
                self.phase_start = now
                self.forced_enter = False
                self.after.set_scalar_parameter_value('Mode', 3.)
                self.after.set_scalar_parameter_value('Progress', 0.)
                self.after.set_scalar_parameter_value('Cursor', 1.)
                self.after.set_scalar_parameter_value('EnterHint', 0.)
            return

        if self.phase == 'ly_login':
            self.after.set_scalar_parameter_value('Mode', 3.)
            if elapsed < LY_TYPE_START:
                typed = 0.
                cursor = 1. if int(elapsed * 2.5) % 2 == 0 else 0.
                hint = 0.
            elif elapsed < LY_TYPE_END:
                t = (elapsed - LY_TYPE_START) / max(0.01, LY_TYPE_END - LY_TYPE_START)
                typed = min(8., 1. + int(t * 8.))
                cursor = 1.
                hint = 0.
            else:
                typed = 8.
                cursor = 1. if int(elapsed * 2.4) % 2 == 0 else 0.
                hint = smooth((elapsed - LY_TYPE_END) / 0.45) * (0.72 + 0.28 * math.sin(elapsed * 3.4))
                if self._enter_pressed():
                    if self.muted:
                        GAME.pop_sound_mix_modifier(self.pawn, self.mix)
                        self.muted = False
                    GAME.play_sound2d(self.pawn, self.enter)
                    self.phase = 'wake_up'
                    self.phase_start = now
                    self.reboot_reset_done = False
                    self.after.set_scalar_parameter_value('Mode', 4.)
                    self.after.set_scalar_parameter_value('Fade', 1.)
                    self._set_subtitle(self.after, 0, 0., 0.)
                    return
            self.after.set_scalar_parameter_value('Progress', typed)
            self.after.set_scalar_parameter_value('Cursor', cursor)
            self.after.set_scalar_parameter_value('EnterHint', hint)
            return

        if self.phase == 'wake_up':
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
                self.wake_base_rot = GAME.get_player_controller(self.pawn, 0).get_control_rotation()

            self.after.set_scalar_parameter_value('Mode', 4.)
            if elapsed < WAKE_BLACK:
                fade = 1.
            else:
                fade = 1. - smooth((elapsed - WAKE_BLACK) / max(0.01, WAKE_FADE_END - WAKE_BLACK))
            self.after.set_scalar_parameter_value('Fade', fade)

            # Gentle teammate-style wake-up head look-around before returning full control.
            if elapsed < WAKE_LOOK_END and self.wake_base_rot is not None:
                yaw = self.wake_base_rot.yaw + wake_yaw_offset(elapsed)
                pc = GAME.get_player_controller(self.pawn, 0)
                pc.set_control_rotation(ue.Rotator(self.wake_base_rot.roll, self.wake_base_rot.pitch, yaw))
            else:
                self._set_input_lock(False)

            # Bottom typewriter subtitle: "……還好，都還在。"
            if WAKE_SUB_START <= elapsed < WAKE_DONE:
                prog = (elapsed - WAKE_SUB_START) / max(0.01, WAKE_SUB_TYPE_END - WAKE_SUB_START)
                alpha = 1. - smooth((elapsed - WAKE_SUB_FADE_START) / max(0.01, WAKE_DONE - WAKE_SUB_FADE_START))
                self._set_subtitle(self.after, 3, prog, alpha)
            else:
                self._set_subtitle(self.after, 0, 0., 0.)

            if elapsed >= WAKE_DONE:
                self._set_input_lock(False)
                self.after.set_scalar_parameter_value('Mode', 0.)
                self.pp.add_or_update_blendable(self.after, 0.)
                self.pp.blend_weight = 0.
                self.phase = 'idle'

    def update(self, now):
        if self.is_overlay_active():
            self._update_post_door(now)
            return

        state = self.story.get_editor_property('State')
        active = state == 1 and self.story.get_editor_property('Memory') == self.memory
        if not active:
            if self.phase != 'idle':
                self.leave_void(now)
            return

        if self.phase == 'idle':
            self.phase = 'await_delete_enter'
            self.phase_start = now
            self.forced_enter = False
            self.material.set_scalar_parameter_value('Blackout', 0.)
            self.material.set_scalar_parameter_value('DeleteProgress', 0.)
            self.material.set_scalar_parameter_value('EnterHint', 0.)
            self._set_subtitle(self.material, 1, 0., 0.)
            self.pp.add_or_update_blendable(self.after, 0.)
            self.pp.add_or_update_blendable(self.material, 1.)
            self.door.set_visibility(False)
            self.pp.blend_weight = 1.
            GAME.play_sound2d(self.pawn, self.keys)

        elapsed = now - self.phase_start
        if self.phase == 'await_delete_enter':
            prog = (elapsed - 0.35) / 1.45
            alpha = smooth((elapsed - 0.25) / 0.25)
            self._set_subtitle(self.material, 1, prog, alpha)
            hint = smooth((elapsed - 1.70) / 0.45) * (0.72 + 0.28 * math.sin(elapsed * 3.8))
            self.material.set_scalar_parameter_value('EnterHint', hint)
            if elapsed >= 0.85 and self._enter_pressed():
                self.start_delete(now)
            return

        if self.phase == 'deleting':
            self.material.set_scalar_parameter_value('EnterHint', 0.)
            sub_alpha = 1. - smooth(elapsed / 0.28)
            self._set_subtitle(self.material, 1, 1., sub_alpha)
            t = min(1., elapsed / DELETE_SECONDS)
            self.material.set_scalar_parameter_value('DeleteProgress', delete_curve(t))
            while self.delete_queue and self.delete_queue[0][0] <= t:
                _, actor = self.delete_queue.pop(0)
                if ue.SystemLibrary.is_valid(actor):
                    actor.set_actor_hidden_in_game(True)
                    self.deleted_orbs.append(actor)
            if not self.muted and t >= 0.78:
                GAME.push_sound_mix_modifier(self.pawn, self.mix)
                self.muted = True
            if elapsed >= DELETE_SECONDS:
                self.enter_void(now)
            return

        if self.phase == 'void':
            if not self.door_shown and elapsed >= VOID_DARK_HOLD:
                self.door_shown = True
                self.door.set_visibility(True)
            sub_t = elapsed - (VOID_DARK_HOLD + 0.10)
            if 0. <= sub_t < 4.55:
                prog = sub_t / 1.25
                alpha = 1. - smooth((sub_t - 3.85) / 0.70)
                self._set_subtitle(self.material, 2, prog, alpha)
            else:
                self._set_subtitle(self.material, 0, 0., 0.)
