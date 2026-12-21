"""X01 (rm -rf) in this game's presentation. haohao's void_memory.py runs the sequence; this
layer only changes how it looks and sounds:

- its lines are spoken by our subtitles (story_text.json x01_1..3), not its own typewriter;
- the Enter prompts use an Enter keycap in the style of the E prompt;
- digital static swells with the deletion and cuts off when everything is gone;
- the green door glitches and flickers into being instead of switching on;
- the frame rate drops and stutters while the player stands in the void.

X01's post-processes black out the scene after tonemapping, so the camera planes our
subtitles use cannot show there. While X01 runs, they are drawn by M_StoryScreen instead,
an after-tonemapping post-process that comes after X01's.
Built by build_x01_assets.py (textures, sounds, M_StoryScreen). Loaded by story_extras.py.
"""
import random

import unreal as ue

GAME = ue.GameplayStatics
STORY = '/Game/MemoryOrbs/Story'

DOOR_REVEAL = 2.4        # seconds for the green door to glitch into being
DOOR_JITTER = 14.        # cm sideways tear at the start of the reveal
VOID_FPS = (8, 16)       # frame cap range while in the void (lag)
FPS_HOLD = (.3, .7)      # seconds each cap lasts before the next stutter
ENTER_ASPECT = 352. / 128.
AFTER_VOID = ('portal_flash', 'boot_log', 'ly_login', 'wake_up')


class ScreenPP:
    def __init__(self, pawn):
        quiet = ue.PropertyAccessChangeNotifyMode.NEVER
        pp = pawn.call_method('AddComponentByClass', (
            ue.PostProcessComponent.static_class(), False, ue.Transform(), True))
        pp.set_editor_property('unbound', True, quiet)
        pp.set_editor_property('priority', 200., quiet)
        pp.set_editor_property('blend_weight', 0., quiet)
        pawn.call_method('FinishAddComponent', (pp, False, ue.Transform()))
        self.pp = pp
        self.mat = ue.MaterialLibrary.create_dynamic_material_instance(
            pawn, ue.load_asset(STORY + '/M_StoryScreen'))
        pp.add_or_update_blendable(self.mat, 1.)
        self.on = False

    def enable(self, on):
        if on != self.on:
            # Never notify: a property change on a pawn component reruns the pawn's construction
            # and destroys every component added at runtime (camera overlays included).
            self.pp.set_editor_property('blend_weight', 1. if on else 0.,
                                        ue.PropertyAccessChangeNotifyMode.NEVER)
            self.on = on

    def mirror(self, overlay, slot, screen):
        """Copy a camera-plane overlay (Overlay in story_extras) into a screen slot and hide the plane."""
        mesh, src, m = overlay.mesh, overlay.mat, self.mat
        opacity = src.get_scalar_parameter_value('Opacity') if mesh.is_visible() else 0.
        width, height = screen.size()
        loc = mesh.get_editor_property('relative_location')
        scale = mesh.get_editor_property('relative_scale3d')
        rect = ue.LinearColor(.5 + loc.y / width, .5 - loc.z / height, scale.x * 100. / width, 0.)
        if slot == 'S':
            m.set_vector_parameter_value('SR', rect)
            m.set_scalar_parameter_value('SH', scale.y * 100. / height)
            m.set_vector_parameter_value('SL1', src.get_vector_parameter_value('L1'))
            m.set_vector_parameter_value('SL2', src.get_vector_parameter_value('L2'))
            m.set_scalar_parameter_value('SF1', src.get_scalar_parameter_value('F1'))
            m.set_scalar_parameter_value('SRev', src.get_scalar_parameter_value('Reveal'))
            m.set_texture_parameter_value('ST', src.get_texture_parameter_value('Text'))
            m.set_scalar_parameter_value('SOp', opacity)
        else:
            m.set_vector_parameter_value('KR', rect)
            m.set_scalar_parameter_value('KH', scale.y * 100. / height)
            m.set_texture_parameter_value('KT', src.get_texture_parameter_value('Text'))
            m.set_scalar_parameter_value('KOp', opacity)
        mesh.set_visibility(False)

    def clear(self):
        for name in ('SOp', 'KOp', 'Glitch', 'Static', 'CRT'):
            self.mat.set_scalar_parameter_value(name, 0.)


class X01:
    def __init__(self, extras, key_hint_class):
        x = extras
        self.x = x
        self.screen_pp = ScreenPP(x.pawn)
        self.enter_hint = key_hint_class(x.pawn, x.camera, x.screen, 'T_Key_Enter', ENTER_ASPECT)
        self.static_sound = ue.load_asset(STORY + '/Sounds/S_X01_Static')
        self.audio = None
        self.said = set()
        self.door_t = None
        self.door_hidden = False
        self.spike = 0.
        self.fps_saved = None
        self.sp_saved = None  # r.ScreenPercentage before the reboot screens
        self.fps_timer = 0.
        self.clock = 0.
        self.retro_for = None
        self.last_phase = 'idle'

    # called from the VoidMemory._set_subtitle wrapper in story_extras
    def subtitle(self, line, alpha):
        if line >= 1 and alpha > 0. and line not in self.said:
            self.said.add(line)
            self.x.subtitles.say(f'x01_{line}')

    def tick(self, dt):
        void = getattr(self.x.study, 'void', None)
        if not void:
            return
        self.clock += dt
        phase = void.phase
        if phase == 'idle':
            self.said.clear()
        self.retro(void)
        self.late_line(phase)
        glitch = static = 0.

        # Enter prompts: X01's own is hidden; ours waits for the line to finish, like the E prompt.
        hint = 0.
        if phase == 'await_delete_enter':
            hint = void.material.get_scalar_parameter_value('EnterHint')
            void.material.set_scalar_parameter_value('EnterHint', 0.)
        elif phase == 'ly_login':
            hint = void.after.get_scalar_parameter_value('EnterHint')
        self.enter_hint.tick(dt, hint > .05 and not self.x.subtitles.busy)

        # Deletion: static swells with the progress, then everything is gone at once.
        if phase == 'deleting':
            p = void.material.get_scalar_parameter_value('DeleteProgress')
            if not self.audio:
                self.audio = GAME.spawn_sound2d(self.x.pawn, self.static_sound, .05)
            if self.audio:
                self.audio.set_volume_multiplier(.06 + 1.1 * p ** 1.2)
            static = .06 + .6 * p
            glitch = .25 * p ** 2 * (random.random() < .3)
        elif self.audio:
            self.audio.stop()
            self.audio = None

        glitch = max(glitch, self.door(void, phase, dt))
        self.frame_rate(phase == 'void', dt)
        self.native_res(phase in ('boot_log', 'ly_login'))

        active = phase != 'idle'
        self.screen_pp.enable(active)
        if active:
            m = self.screen_pp.mat
            m.set_scalar_parameter_value('Glitch', glitch)
            m.set_scalar_parameter_value('Static', static)
            m.set_scalar_parameter_value('Time', self.clock)
            m.set_scalar_parameter_value('CRT', 1. if phase in ('boot_log', 'ly_login') else 0.)
            self.screen_pp.mirror(self.x.subtitles.overlay, 'S', self.x.screen)
            self.screen_pp.mirror(self.enter_hint.overlay, 'K', self.x.screen)
        else:
            self.screen_pp.clear()

    def retro(self, void):
        """The reboot screens in a bitmap terminal font (build_x01_retro.py) instead of Consolas."""
        if self.retro_for is void:
            return
        self.retro_for = void
        for param, name in (('BootLog', 'T_X01_BootLog_Retro'), ('LoginUI', 'T_X01_LyLogin_Retro')):
            tex = ue.load_asset(f'{STORY}/Textures/{name}')
            if tex:
                void.after.set_texture_parameter_value(param, tex)

    def late_line(self, phase):
        """Enter can come before the first line was spoken (it waits behind other lines):
        it is no longer true once the deletion starts, and must not linger into the void."""
        if phase == self.last_phase:
            return
        self.last_phase = phase
        subs = self.x.subtitles
        if phase == 'deleting':
            subs.queue = [q for q in subs.queue if q[0] != 'x01_1']
        elif phase == 'void' and subs.current and subs.current['line'] == 'x01_1':
            subs.current = None
            subs.overlay.show(0.)

    def door(self, void, phase, dt):
        """Glitch the green door into being: flicker on more and more often, tear sideways,
        then settle, with a rare hiccup afterwards. Returns the screen glitch amount."""
        door = void.door
        spot = getattr(self.x, 'void_door_spot', None)
        # The story door is X01's green door too. void_memory leaves it visible afterwards; the
        # white door's fade (story_extras.door) starts when the door becomes visible, so a door
        # left visible would fade in unseen and later just appear. Hide it from the reboot on and
        # leave it hidden: outside an ending (which X01 cannot interrupt) the door is hidden.
        if phase in AFTER_VOID and not self.door_hidden:
            door.set_visibility(False, False)
            self.door_hidden = True
        elif phase == 'idle' and self.door_hidden:
            door.set_visibility(False, False)
            self.door_hidden = False
        if phase != 'void' or not void.door_shown or spot is None:
            if self.door_t is not None and spot is not None:
                door.set_world_location(spot, False, True)
            self.door_t = None
            return 0.
        if self.door_t is None:
            self.door_t = 0.
        self.door_t += dt
        r = min(1., self.door_t / DOOR_REVEAL)
        if r >= 1. and self.spike <= 0. and random.random() < dt * .45:
            self.spike = random.uniform(.12, .3)
        self.spike = max(0., self.spike - dt)
        spiking = self.spike > 0.
        on = random.random() < .12 + .88 * r ** 1.6
        if spiking:
            on = random.random() < .6
        door.set_visibility(on, False)
        right = door.get_right_vector()
        tear = DOOR_JITTER * ((1. - r) + (.5 if spiking else 0.)) * random.uniform(-1., 1.)
        door.set_world_location(spot + right * tear, False, True)
        return .8 * (1. - r) ** 1.3 + (.35 if spiking else 0.)

    def frame_rate(self, lag, dt):
        if not lag:
            self.restore_fps()
            return
        if self.fps_saved is None:
            self.fps_saved = ue.SystemLibrary.get_console_variable_float_value('t.MaxFPS')
            self.fps_timer = 0.
        self.fps_timer -= dt
        if self.fps_timer <= 0.:
            self.fps_timer = random.uniform(*FPS_HOLD)
            ue.SystemLibrary.execute_console_command(self.x.world, f't.MaxFPS {random.randint(*VOID_FPS)}')

    def native_res(self, on):
        """The RGB sub-pixels of the reboot screens are drawn after tonemapping but before the
        upscaler; at a lower render resolution each stripe was blown up and blurred into a
        rainbow. Render at full resolution while they are up."""
        if on and self.sp_saved is None:
            self.sp_saved = ue.SystemLibrary.get_console_variable_float_value('r.ScreenPercentage')
            ue.SystemLibrary.execute_console_command(self.x.world, 'r.ScreenPercentage 100')
        elif not on and self.sp_saved is not None:
            ue.SystemLibrary.execute_console_command(None, f'r.ScreenPercentage {self.sp_saved:g}')
            self.sp_saved = None

    def restore_fps(self):
        if self.fps_saved is not None:
            ue.SystemLibrary.execute_console_command(None, f't.MaxFPS {self.fps_saved:g}')
            self.fps_saved = None

    def shutdown(self):
        """The play world ended (maybe mid-void): give the frame rate back."""
        self.restore_fps()
        self.native_res(False)
        if self.audio:
            try:
                self.audio.stop()
            except Exception:
                pass
            self.audio = None
