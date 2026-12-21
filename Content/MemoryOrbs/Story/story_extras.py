"""Story layer for editor play: inner-voice subtitles, the first-E hesitation, replayable demo
orbs, footsteps and sound cues, floating orbs, and the awakening ending with credits.

Loaded by Content/Python/init_unreal.py after orb_study.py, player_motion.py and night_lights.py.
orb_study.py is left unchanged: its tick is called from here so the order inside a frame is fixed,
and replay of demo orbs is added by wrapping Fragment.update.
haohao's X01 landmine (void_memory.py) runs inside orb_study; this script only places it in
this level (scatter_memories) and stays out of its way while it plays (landmine_active).
Text lives in story_text.json; run build_story_assets.py and import_story_assets.py after editing it.
"""
import builtins
import json
import math
import random
import runpy
import traceback
from pathlib import Path

import unreal as ue

HERE = Path(__file__).parent
GAME = ue.GameplayStatics
EDITOR = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
STORY = '/Game/MemoryOrbs/Story'
LEVELS = {'L_OrbStudy', 'L_OrbStudy_B08', 'L_OrbExplore'}
ITEM_ORBS = ('08', '16')

START_DELAY = 1.6
NEAR_DISTANCE = 400.
DEMO_REAPPEAR = False  # True: a used demo orb comes back once the player walks away
REAPPEAR_DISTANCE = 350.
EYE_OFFSET = -10.  # cm: camera below the pawn centre (pawn centre is 160 cm above the floor)
PREVIEW_RESET = 150.  # cm beyond an orb's trigger before its preview can play again
BOB_HEIGHT = 1.25  # a quarter of the first 5 cm
BOB_PERIOD = 5.5
OVERLAY_DISTANCE = 20.
HINT_MIN = 4.  # the control hint stays at least this long...
HINT_WALK = 300.  # ...and until the player has walked this far (cm)
HINT_MAX = 14.
E_HINT_Y = -.4      # E key prompt centre, in screen heights below the middle
E_HINT_SIZE = .06   # E key prompt size, in screen heights
DOOR_FADE = 2.5     # seconds for the white door to appear
INTRO_PITCH = -38.  # the player starts looking down and lifts the head during the first line
GATE_STATE = 9  # an unused story state, held only between frames before the first E
VOID_DOOR_DISTANCE = 450.  # cm ahead of the player where X01's green door stands in the void
VOID_DOOR_YAW = 90.  # the door mesh faces along its right axis: yaw = view yaw + this
VOID_DOOR_FLOOR = 10.  # the door's height above the floor, as placed in the level
PAWN_HEIGHT = 160.  # pawn centre above the floor

Hand = runpy.run_path(str(HERE / 'story_hand.py'))['Hand']
X01 = runpy.run_path(str(HERE / 'story_x01.py'))['X01']
PREVIEW_CT_GAIN = 1.5  # an orb's preview pushes its colour temperature this much further from the base


def smooth(x):
    x = min(1., max(0., x))
    return x * x * (3. - 2. * x)


def bump(t, a, b):
    """0 outside [a, b], a smooth hill inside."""
    if t <= a or t >= b:
        return 0.
    return math.sin(math.pi * (t - a) / (b - a)) ** 2


def noise(t, seed):
    return (math.sin(1.3 * t + seed) + .5 * math.sin(2.9 * t + 2.1 * seed)
            + .25 * math.sin(6.1 * t + 3.7 * seed)) / 1.75


def line_seconds(chars):
    """Reading time grows with length, like an RPG dialog box."""
    return max(2.4, 1.5 + .2 * chars)


def key(name):
    k = ue.Key()
    k.set_editor_property('key_name', name)
    return k


class Spring:
    """Second-order follow with a little overshoot: reads as a neck, not a gimbal."""
    def __init__(self, value=0.):
        self.x = value
        self.v = 0.

    def step(self, target, dt, omega, zeta):
        steps = max(1, int(dt * 240.))
        h = dt / steps
        for _ in range(steps):
            a = omega * omega * (target - self.x) - 2. * zeta * omega * self.v
            self.v += a * h
            self.x += self.v * h
        return self.x


class Overlay:
    """A plane in front of the camera drawn with M_StoryOverlay (no depth test, after motion blur)."""
    FACE = ue.MathLibrary.make_rot_from_xz(ue.Vector(0, 1, 0), ue.Vector(-1, 0, 0))

    def __init__(self, pawn, camera, priority, box, text):
        self.mesh = pawn.call_method('AddComponentByClass', (
            ue.StaticMeshComponent.static_class(), False, ue.Transform(), False))
        self.mesh.set_static_mesh(ue.load_asset('/Engine/BasicShapes/Plane'))
        self.mesh.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        self.mesh.set_cast_shadow(False)
        self.mesh.attach_to_component(camera, '', ue.AttachmentRule.KEEP_RELATIVE, ue.AttachmentRule.KEEP_RELATIVE,
                                      ue.AttachmentRule.KEEP_RELATIVE, False)
        self.mesh.set_translucent_sort_priority(priority)
        self.mat = self.mesh.create_dynamic_material_instance(0, ue.load_asset(STORY + '/M_StoryOverlay'))
        self.texture('Box', box)
        self.texture('Text', text)
        self.mesh.set_visibility(False)

    def texture(self, slot, name):
        self.mat.set_texture_parameter_value(slot, ue.load_asset(f'{STORY}/Textures/{name}'))

    def place(self, x, y, w, h):
        self.mesh.set_relative_transform(ue.Transform(
            location=ue.Vector(OVERLAY_DISTANCE, x, y), rotation=self.FACE,
            scale=ue.Vector(w / 100., h / 100., 1.)), False, True)

    def show(self, opacity):
        self.mat.set_scalar_parameter_value('Opacity', opacity)
        self.mesh.set_visibility(opacity > 0.)


class Screen:
    """Camera-space size of the view at OVERLAY_DISTANCE."""
    def __init__(self, pc):
        self.pc = pc

    def size(self):
        """Measured by deprojecting the viewport corner: the effective FOV is not get_fov_angle()."""
        w, h = self.pc.get_viewport_size()
        camera = GAME.get_player_camera_manager(self.pc, 0)
        if w and h:
            result = self.pc.deproject_screen_position_to_world(float(w), float(h))
            direction = result[-1]
            local = camera.get_camera_rotation().quaternion().unrotate_vector(direction)
            if local.x > 1e-3:
                return (2. * OVERLAY_DISTANCE * abs(local.y) / local.x,
                        2. * OVERLAY_DISTANCE * abs(local.z) / local.x)
        width = 2. * OVERLAY_DISTANCE * math.tan(math.radians(camera.get_fov_angle() / 2.))
        return width, width * 9. / 16.


class Subtitles:
    def __init__(self, pawn, camera, screen):
        self.layout = json.loads((HERE / 'Sources' / 'layout.json').read_text(encoding='utf-8'))
        self.box_w, self.box_h = self.layout['box']
        # No panel behind the text (T_SubBox is kept for going back).
        self.overlay = Overlay(pawn, camera, 30, 'T_Clear', 'T_Clear')
        self.screen = screen
        self.queue = []
        self.current = None

    def say(self, line, done=None):
        self.queue.append((line, done))

    def pending(self, line):
        return (self.current is not None and self.current['line'] == line) or any(l == line for l, _ in self.queue)

    @property
    def busy(self):
        return self.current is not None or bool(self.queue)

    def start(self, line, done):
        info = self.layout['lines'][line]
        spans = info['spans']
        chars = sum(s['chars'] for s in spans)
        m = self.overlay.mat
        self.overlay.texture('Text', f'T_Sub_{line}')
        first = spans[0]
        split = 1.
        second = ue.LinearColor(0., 0., 0., 0.)
        if len(spans) > 1:
            split = (first['v1'] + spans[1]['v0']) / 2.
            second = ue.LinearColor(spans[1]['u0'], spans[1]['u1'], 0., 0.)
        m.set_vector_parameter_value('L1', ue.LinearColor(first['u0'], first['u1'], split, 0.))
        m.set_vector_parameter_value('L2', second)
        m.set_scalar_parameter_value('F1', first['chars'] / chars)
        m.set_scalar_parameter_value('Reveal', 0.)
        self.current = {'line': line, 'age': 0., 'reveal': chars / 17., 'hold': line_seconds(chars), 'done': done}

    def tick(self, dt):
        if self.current is None:
            if not self.queue:
                return
            self.start(*self.queue.pop(0))
        c = self.current
        c['age'] += dt
        age = c['age']
        width, height = self.screen.size()
        # Wide screens: limit by height, like an RPG dialog box (about 17 % of a 16:9 screen).
        w = min(.74 * width, 1.05 * height)
        h = w * self.box_h / self.box_w
        rise = (1. - smooth(age / .3)) * .01 * height
        self.overlay.place(0., -height / 2. + h / 2. + .045 * height - rise, w, h)
        self.overlay.mat.set_scalar_parameter_value('Reveal', min(1., age / max(c['reveal'], .01)))
        fade_in = smooth(age / .25)
        fade_out = 1. - smooth((age - c['hold']) / .35)
        self.overlay.show(fade_in * fade_out)
        if age >= c['hold'] + .35:
            self.current = None
            self.overlay.show(0.)
            if c['done']:
                c['done']()


class Hint:
    """A quiet control note under the subtitle line; gives way whenever a subtitle speaks."""
    def __init__(self, pawn, camera, screen, name):
        self.overlay = Overlay(pawn, camera, 29, 'T_Clear', f'T_Hint_{name}')
        m = self.overlay.mat
        m.set_vector_parameter_value('L1', ue.LinearColor(0., 1., 1., 0.))
        m.set_vector_parameter_value('L2', ue.LinearColor(0., 0., 0., 0.))
        m.set_scalar_parameter_value('F1', 1.)
        m.set_scalar_parameter_value('Reveal', 1.)
        self.screen = screen
        self.age = None
        self.alpha = 0.
        self.walked = 0.
        self.done = False

    def start(self):
        if self.age is None:
            self.age = 0.

    def tick(self, dt, speed, subtitle_busy):
        if self.age is None or self.done:
            return
        self.age += dt
        self.walked += speed * dt
        leaving = (self.age > HINT_MIN and self.walked > HINT_WALK) or self.age > HINT_MAX
        target = 0. if leaving or subtitle_busy else 1.
        rate = 1.4 if target else 2.2
        self.alpha += max(-rate * dt, min(rate * dt, target - self.alpha))
        width, height = self.screen.size()
        w = min(.74 * width, 1.05 * height)
        h = w * 260. / 1600.
        self.overlay.place(0., -height / 2. + h / 2. + .03 * height, w, h)
        self.overlay.show(.85 * smooth(self.alpha))
        if leaving and self.alpha <= 0.:
            self.done = True
            self.overlay.show(0.)


class KeyHint:
    """The E prompt, drawn on the camera like the subtitles so it turns with the head
    (orb_study's own prompt is a world-space plane placed after the frame, which smears)."""
    def __init__(self, pawn, camera, screen, texture='T_Key_E', aspect=1.):
        self.overlay = Overlay(pawn, camera, 28, 'T_Clear', texture)
        self.aspect = aspect
        m = self.overlay.mat
        m.set_vector_parameter_value('L1', ue.LinearColor(-.1, 1.1, 1.1, 0.))
        m.set_vector_parameter_value('L2', ue.LinearColor(0., 0., 0., 0.))
        m.set_scalar_parameter_value('F1', 1.)
        m.set_scalar_parameter_value('Reveal', 1.)
        self.screen = screen
        self.alpha = 0.

    def tick(self, dt, show):
        target = 1. if show else 0.
        self.alpha += max(-5. * dt, min(5. * dt, target - self.alpha))
        if self.alpha <= 0.:
            self.overlay.show(0.)
            return
        width, height = self.screen.size()
        size = E_HINT_SIZE * height
        self.overlay.place(0., E_HINT_Y * height, size * self.aspect, size)
        self.overlay.show(.92 * smooth(self.alpha))


class Sounds:
    def __init__(self):
        load = lambda n: ue.load_asset(f'{STORY}/Sounds/{n}')
        # Left and right foot, cut from a recorded walk (cut_footsteps.py); played in turn.
        self.steps = [load('S_Step_L'), load('S_Step_R')]
        # Synthesised placeholders (build_ground_sounds.py).
        self.grass = [load(f'S_Grass_{i}') for i in range(1, 5)]
        self.bush = [load(f'S_Bush_{i}') for i in range(1, 4)]
        self.last_grass = -1
        self.last_bush = -1
        self.sparkle = load('S_Sparkle')
        self.whoosh = load('S_Whoosh')
        self.last_step = -1

    def play(self, ctx, sound, volume=1., pitch=1.):
        GAME.play_sound2d(ctx, sound, volume, pitch)

    def step(self, ctx, volume, grass=False):
        if grass:
            i = random.choice([n for n in range(len(self.grass)) if n != self.last_grass])
            self.last_grass = i
            self.play(ctx, self.grass[i], volume * random.uniform(.95, 1.1), random.uniform(.93, 1.07))
            return
        i = (self.last_step + 1) % len(self.steps)
        self.last_step = i
        # Small changes each step so the two recordings do not sound looped.
        self.play(ctx, self.steps[i], volume * random.uniform(.88, 1.), random.uniform(.96, 1.04))

    def rustle(self, ctx, volume):
        i = random.choice([n for n in range(len(self.bush)) if n != self.last_bush])
        self.last_bush = i
        self.play(ctx, self.bush[i], volume, random.uniform(.9, 1.1))


class Ending:
    """After the white door: stumble, look around, look down at the hand, then the credits."""
    LOOKS = [  # (start time, yaw offset, pitch, omega)
        (0.0, 0., 0., 6.),
        (2.3, -58., -4., 5.2),
        (4.4, 46., -2., 4.6),
        (6.5, 6., -7., 5.),
        (7.6, 3., -34., 3.6),
    ]
    LINES = [(1.7, 'awake_1'), (3.1, 'awake_2'), (9.7, 'awake_3')]
    STEPS = [(.22, .55), (.62, .42), (1.25, .3)]
    BLACK_AT = 13.2  # about 3 s with the ticket up close
    CREDITS_AT = 15.7
    CREDITS_FADE = 1.2
    CREDITS_HOLD = 3.6  # fade in + hold + fade out is about 6 s, then the game ends

    def __init__(self, extras, mesh, material):
        self.x = extras
        pc, pawn = extras.pc, extras.pawn
        pc.set_ignore_look_input(True)
        pc.set_ignore_move_input(True)
        rot = pc.get_control_rotation()
        self.body_yaw = rot.yaw
        self.base_pitch = rot.pitch
        self.yaw = Spring(0.)
        self.pitch = Spring(rot.pitch if rot.pitch < 90. else rot.pitch - 360.)
        self.age = 0.
        self.quit = False
        self.hold = None  # debug: freeze the timeline at this time
        self.cue = 0
        self.step_cue = 0
        # The story Blueprint drops the camera ~73 cm at the door; keep the game's eye height.
        self.camera_home = ue.Vector(0., 0., EYE_OFFSET)
        self.hand = Hand(pawn, mesh, material)
        self.black = Overlay(pawn, extras.camera, 10, 'T_Black', 'T_Clear')
        self.credits = Overlay(pawn, extras.camera, 11, 'T_Clear', 'T_Credits')
        self.credits.mat.set_vector_parameter_value('L1', ue.LinearColor(-.1, 1.2, 1., 0.))
        self.credits.mat.set_scalar_parameter_value('Reveal', 1.)

    def look_target(self, t):
        current = self.LOOKS[0]
        for entry in self.LOOKS:
            if t >= entry[0]:
                current = entry
        return current[1:]

    def tick(self, dt):
        self.age += dt
        if self.hold is not None:
            self.age = min(self.age, self.hold)
        t = self.age
        x = self.x
        while self.cue < len(self.LINES) and t >= self.LINES[self.cue][0]:
            x.subtitles.say(self.LINES[self.cue][1])
            self.cue += 1
        while self.step_cue < len(self.STEPS) and t >= self.STEPS[self.step_cue][0]:
            x.sounds.step(x.pawn, self.STEPS[self.step_cue][1])
            self.step_cue += 1

        yaw_goal, pitch_goal, omega = self.look_target(t)
        yaw = self.yaw.step(yaw_goal, dt, omega, .68)
        pitch = self.pitch.step(pitch_goal, dt, omega * .9, .78)
        # Stumble: the body lurches forward and down, the head rolls and recovers.
        lurch = bump(t, .05, 1.15)
        roll = 6.5 * math.exp(-2.4 * t) * math.sin(2. * math.pi * .95 * t)
        pitch_add = -9. * bump(t, 0., .75) + 3. * bump(t, .75, 1.6)
        yaw_add = 4. * math.exp(-1.8 * t) * math.sin(2. * math.pi * .6 * t)
        # A head leans into a turn and dips a little while it moves.
        roll += max(-4., min(4., -.03 * self.yaw.v))
        pitch_add -= min(4., .012 * abs(self.yaw.v))
        settle = 1. - .6 * smooth((t - 9.) / 2.)
        yaw_add += .45 * noise(t, 1.) * settle
        pitch_add += .35 * noise(t, 2.) * settle
        roll += .3 * noise(t, 3.)
        x.pc.set_control_rotation(ue.Rotator(roll=roll, pitch=pitch + pitch_add, yaw=self.body_yaw + yaw + yaw_add))
        home = self.camera_home
        x.camera.set_relative_location(ue.Vector(home.x + 7. * lurch, home.y + 1.5 * lurch, home.z - 8. * lurch), False, True)

        eye = x.camera.get_world_location()
        self.hand.place(eye, self.body_yaw)
        raise_t = smooth((t - 8.2) / 1.9)
        lift = 4. * smooth((t - 10.4) / 1.8)
        sway = (.5 * noise(t * .8, 4.), .4 * noise(t * .7, 5.), .6 * math.sin(1.4 * t) + lift)
        self.hand.set_pose(raise_t, sway)

        width, height = x.screen.size()
        black = smooth((t - self.BLACK_AT) / 2.5)
        if black:
            self.black.place(0., 0., width * 1.2, height * 1.2)
            self.black.show(black)
            if black >= 1.:
                self.hand.set_visible(False)
        c = (t - self.CREDITS_AT)
        if c > 0.:
            size = x.layout_credits
            w = min(.62 * width, .9 * height)
            h = w * size[1] / size[0]
            h = min(h, .92 * height)
            w = h * size[0] / size[1]
            self.credits.place(0., 0., w, h)
            fade_in = smooth(c / self.CREDITS_FADE)
            fade_out = 1. - smooth((c - self.CREDITS_FADE - self.CREDITS_HOLD) / self.CREDITS_FADE)
            self.credits.show(fade_in * fade_out)
            if c > 2. * self.CREDITS_FADE + self.CREDITS_HOLD + .5 and not self.quit:
                self.quit = True
                ue.SystemLibrary.quit_game(x.pawn, x.pc, ue.QuitPreference.QUIT, False)


class Extras:
    def __init__(self, study_globals):
        self.g = study_globals
        self.study = study_globals['study']
        self.world = None
        self.e_key = key('E')
        self.gated = False
        self.wrap_fragment()
        self.errors = set()

    # --- orb_study integration ---------------------------------------------------
    def wrap_fragment(self):
        Fragment = self.g['Fragment']
        G0 = self.g
        # Always wrap orb_study's own update, also when this script is loaded again.
        original = getattr(Fragment, '_story_original', None) or Fragment.update
        Fragment._story_original = original
        scatter = self.g['SCATTER_SECONDS']

        def update(fragment, now, receiver, *rest):
            # Look up the live Extras so reloading this script takes effect.
            extras = builtins._memory_orbs_story
            if getattr(fragment, 'resting', False):
                extras.try_reappear(fragment)
                return True
            if (fragment.selected is not None and fragment.number not in ITEM_ORBS
                    and now - fragment.selected >= scatter):
                extras.rest(fragment)
                return True
            if fragment.selected is None:
                extras.reset_preview(fragment)
            return original(fragment, now, receiver, *rest)

        Fragment.update = update
        Fragment._story_wrapped = True

        # X01's reboot brings every orb back, including demo orbs this script had put to rest.
        reset_original = getattr(Fragment, '_story_reset_original', None) or getattr(Fragment, 'reset', None)
        if reset_original:
            Fragment._story_reset_original = reset_original

            def reset(fragment):
                fragment.resting = False
                fragment._story_sound = False  # memory goes back to the plain asset
                fragment._story_ct = None
                return reset_original(fragment)

            Fragment.reset = reset

        # X01's door is placed for haohao's campus; here it stands in front of the player.
        VoidMemory = self.g.get('VoidMemory')
        if VoidMemory:
            enter_original = getattr(VoidMemory, '_story_enter_original', None) or VoidMemory.enter_void
            VoidMemory._story_enter_original = enter_original

            def enter_void(void, now):
                try:
                    builtins._memory_orbs_story.place_void_door(void)
                except Exception:
                    builtins._memory_orbs_story.report('void door')
                return enter_original(void, now)

            VoidMemory.enter_void = enter_void

            # X01's lines are spoken by our subtitles; its own typewriter stays hidden.
            sub_original = getattr(VoidMemory, '_story_sub_original', None) or VoidMemory._set_subtitle
            VoidMemory._story_sub_original = sub_original

            def set_subtitle(void, mat, line, progress, alpha):
                x01 = getattr(builtins._memory_orbs_story, 'x01', None)
                if x01:
                    x01.subtitle(line, alpha)
                return sub_original(void, mat, line, progress, 0.)

            VoidMemory._set_subtitle = set_subtitle

        # The letter's "E to close" prompt: orb_study draws a small key of its own; record the
        # wish and show our E key (KeyHint) instead, the same as near an orb.
        Diary = G0.get('Diary')
        if Diary:
            close_original = getattr(Diary, '_story_close_original', None) or Diary.show_close_hint
            Diary._story_close_original = close_original

            def show_close_hint(diary, visible):
                diary._story_close = bool(visible)
                return close_original(diary, False)

            Diary.show_close_hint = show_close_hint

        # Previews: sound and colour temperature together for every orb (orb_study plays one
        # fixed field per orb). The 12 letters without a sound get one (build_x01_assets.py).
        G = Fragment.__init__.__globals__
        G['BITS']['sound_ct'] = G['BITS']['sound'] | G['BITS']['color_temp']
        for k in G['PREVIEW']:
            G['PREVIEW'][k] = 'sound_ct'
        for k, (cover, _) in list(G['LANDMINE_DISGUISE'].items()):
            G['LANDMINE_DISGUISE'][k] = (cover, 'sound_ct')
        preview_original = getattr(Fragment, '_story_preview_original', None) or Fragment.refresh_preview
        Fragment._story_preview_original = preview_original

        def refresh_preview(fragment, receiver, show):
            extras = builtins._memory_orbs_story
            if show:
                try:
                    extras.prepare_preview(fragment)
                except Exception:
                    extras.report('preview')
            result = preview_original(fragment, receiver, show)
            if show:
                try:
                    extras.complete_preview(fragment, receiver)
                except Exception:
                    extras.report('preview mask')
            else:
                extras.end_preview(fragment)
            return result

        Fragment.refresh_preview = refresh_preview

        # orb_study moves X01 to a fixed spot on haohao's campus; here it takes B20's place.
        # runpy hands back a copy of orb_study's globals; patch the dict its functions read.
        Fragment.__init__.__globals__['scatter_memories'] = scatter_memories

        Diary = self.g['Diary']
        diary_original = getattr(Diary, '_story_original', None) or Diary.update
        Diary._story_original = diary_original

        def diary_update(diary, now, nearby):
            # The E prompt is drawn by KeyHint; the letter itself is untouched.
            builtins._memory_orbs_story.e_nearby = nearby
            return diary_original(diary, now, False)

        Diary.update = diary_update

    # --- previews: sound + colour temperature ---------------------------------------
    def memory_with_sound(self, memory, orb_id, outer):
        copy = ue.SystemLibrary.duplicate_object(memory, outer)
        bits = self.g['BITS']
        mask = copy.get_editor_property('ProvidedMask')
        if not copy.get_editor_property('Sound'):
            sound = ue.load_asset(f'{STORY}/Sounds/Memory/S_Mem_{orb_id}')
            if sound:
                copy.set_editor_property('Sound', sound)
                mask |= bits['sound']
        copy.set_editor_property('ProvidedMask', mask)
        return copy

    def stronger_ct(self, ct):
        base = self.study.receiver.get_editor_property('BaseMemory').get_editor_property('ColorTemp')
        return min(12000., max(2000., base + (ct - base) * PREVIEW_CT_GAIN))

    def prepare_preview(self, f):
        if f.is_landmine:
            # The disguise borrows another orb's preview; give that copy the same treatment.
            if not getattr(f, '_story_cover', False) and f.preview_source:
                cover = str(f.preview_source.get_editor_property('OrbId'))
                src = self.memory_with_sound(f.preview_source, cover, f.actor)
                src.set_editor_property('ColorTemp', self.stronger_ct(src.get_editor_property('ColorTemp')))
                f.preview_source = src
                f._story_cover = True
            return
        if not getattr(f, '_story_sound', False):
            f.memory = self.memory_with_sound(f.memory, f.orb_id, f.actor)
            f.actor.set_editor_property('Memory', f.memory)
            f._story_sound = True
        if getattr(f, '_story_ct', None) is None:
            ct = f.memory.get_editor_property('ColorTemp')
            f._story_ct = ct
            # The receiver reads the previewed memory every frame, so this shows while it lasts.
            f.memory.set_editor_property('ColorTemp', self.stronger_ct(ct))

    def complete_preview(self, f, receiver):
        """BP_MemoryOrb previews only fields this orb has not shown yet (its Seen bits) and
        forgets them once all were shown; it also draws fields at random with replacement, so
        one overlap may give sound alone. Overlap again until both are in the preview."""
        want = self.g['BITS']['sound_ct']
        pawn = self.pawn
        memory = f.preview_copy if f.is_landmine else f.memory
        if not memory:
            return
        want &= memory.get_editor_property('ProvidedMask') | (want if f.is_landmine else 0)
        for _ in range(3):
            if receiver.get_editor_property('PreviewMask') & want == want:
                return
            full = memory.get_editor_property('ProvidedMask')
            try:
                f.actor.set_editor_property('Memory', memory)
                f.actor.call_method('ReceiveActorEndOverlap', (pawn,))
                memory.set_editor_property('ProvidedMask', want)
                receiver.set_editor_property('PreviewCount', 6)  # random draws with replacement: draw enough to get both
                f.actor.call_method('ReceiveActorBeginOverlap', (pawn,))
            finally:
                receiver.set_editor_property('PreviewCount', 0)
                memory.set_editor_property('ProvidedMask', full)
                f.actor.set_editor_property('Memory', f.memory)

    def end_preview(self, f):
        ct = getattr(f, '_story_ct', None)
        if ct is not None:
            f.memory.set_editor_property('ColorTemp', ct)
            f._story_ct = None

    def watch_selection(self):
        """Choosing an orb copies its values once (S_ColorTemp, which Python cannot set); if that
        happened mid-preview, put the real colour temperature back and select again."""
        receiver = self.study.receiver
        incoming = receiver.get_editor_property('IncomingMemory')
        if incoming == self.last_incoming:
            return
        self.last_incoming = incoming
        for f in self.study.fragments:
            ct = getattr(f, '_story_ct', None)
            if ct is not None and f.memory == incoming:
                self.end_preview(f)
                # KeepPrevious is off, so selecting again rebuilds from the base with the real value.
                receiver.call_method('SelectOrb', ())

    def landmine_active(self):
        """True while X01 (rm -rf) owns the screen: from its E until the wake-up ends."""
        void = getattr(self.study, 'void', None)
        if not void:
            return False
        return void.phase != 'idle' or self.story.get_editor_property('Memory') == void.memory

    def place_void_door(self, void):
        """The story door sits on 1F at a spot set for haohao's campus; from 3F, or behind the
        building's walls, it cannot be reached in the dark. Stand it a few steps ahead of the
        player on the same floor and let the walls go until the wake-up (restore_void)."""
        door = void.door
        if self.void_saved is None:
            self.void_saved = (door.get_world_location(), door.get_world_rotation(), [])
            for actor in GAME.get_all_actors_with_tag(self.world, 'MO_Block'):
                if actor.get_actor_enable_collision():
                    actor.set_actor_enable_collision(False)
                    self.void_saved[2].append(actor)
        yaw = GAME.get_player_camera_manager(self.pc, 0).get_camera_rotation().yaw
        ahead = ue.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0.)
        p = self.pawn.get_actor_location()
        motion = getattr(builtins, '_memory_orbs_motion', None)
        floor = p.z - (getattr(motion, 'applied', 0.) or 0.) - PAWN_HEIGHT
        spot = ue.Vector(p.x, p.y, floor + VOID_DOOR_FLOOR) + ahead * VOID_DOOR_DISTANCE
        self.void_door_spot = spot
        rot = self.void_saved[1]
        door.set_world_location_and_rotation(
            spot, ue.Rotator(rot.roll, rot.pitch, yaw + VOID_DOOR_YAW), False, True)
        # prime_door hid it in game while it waited; X01 shows and hides it by visibility.
        door.set_hidden_in_game(False, False)

    def restore_void(self):
        void = getattr(self.study, 'void', None)
        if self.void_saved is None or (void and void.phase != 'idle'):
            return
        loc, rot, blocks = self.void_saved
        self.void_saved = None
        door = self.story.get_editor_property('Door')
        door.set_world_location_and_rotation(loc, rot, False, True)
        for actor in blocks:
            if ue.SystemLibrary.is_valid(actor):
                actor.set_actor_enable_collision(True)

    def reset_preview(self, fragment):
        """orb_study plays an orb's preview once per play (started is never cleared), so an orb
        brushed past on the way never shows its model again. Once the player is well away,
        let the next approach play it again."""
        if fragment.started is None or not self.pawn or self.story.get_editor_property('State') != 0:
            return
        trigger = fragment.trigger
        d = (self.pawn.get_actor_location() - trigger.get_world_location()).length()
        if d < trigger.get_scaled_sphere_radius() + PREVIEW_RESET:
            return
        if fragment.actor.get_editor_property('bInside'):
            # The Blueprint ignores EndOverlap before the first E; close it here.
            fragment.actor.call_method('ReceiveActorEndOverlap', (self.pawn,))
        trigger.set_sphere_radius(fragment.radius, True)
        fragment.material.set_scalar_parameter_value('Start', -20.)
        fragment.started = None
        fragment.finished = False
        fragment.return_age = None
        fragment.left_at = None

    def rest(self, fragment):
        """A demo orb that has been chosen hides until the player walks away, then comes back."""
        if fragment.lights:
            fragment.lights.mesh.set_visibility(False)
            fragment.lights.mesh.clear_instances()
            fragment.lights.focus = None
            fragment.lights.strength = None
        fragment.actor.set_actor_hidden_in_game(True)
        fragment.actor.set_actor_enable_collision(False)
        fragment.resting = True

    def try_reappear(self, fragment):
        if not DEMO_REAPPEAR or not self.pawn or self.story.get_editor_property('State') != 0:
            return
        if (fragment.actor.get_actor_location() - self.pawn.get_actor_location()).length() < REAPPEAR_DISTANCE:
            return
        # A fresh copy, so the receiver's current IncomingMemory no longer counts as this orb.
        fragment.memory = ue.SystemLibrary.duplicate_object(fragment.memory, fragment.actor)
        fragment.actor.set_editor_property('Memory', fragment.memory)
        fragment.material.set_scalar_parameter_value('Start', -20.)
        fragment.material.set_scalar_parameter_value('Picked', 1e6)
        fragment.mesh.set_visibility(True)
        fragment.mesh.set_collision_enabled(ue.CollisionEnabled.QUERY_ONLY)
        fragment.actor.set_actor_hidden_in_game(False)
        fragment.actor.set_actor_enable_collision(True)
        fragment.selected = None
        fragment.started = None
        fragment.finished = False
        fragment.return_age = None
        fragment.left_at = None
        fragment.resting = False

    # --- per world -----------------------------------------------------------------
    def reset(self, world):
        old = getattr(self, 'x01', None)
        if old:
            try:
                old.shutdown()
            except Exception:
                pass
        self.x01 = None
        self.void_door_spot = None
        self.last_incoming = None
        self.world = world
        self.pawn = None
        self.ready = False
        if not world or GAME.get_current_level_name(world) not in LEVELS:
            return
        self.clock = 0.
        self.said = set()
        self.unlocked = False
        self.bob = {}
        self.was_selected = set()
        self.step_distance = 0.
        self.was_airborne = False
        self.on_wall = False
        self.bush_timer = None
        self.door_played = False
        self.ending = None
        self.page_marked = False
        self.held = False
        self.e_nearby = False
        self.door_age = None
        self.door_fading = None
        self.door_reveal = 0
        self.void_saved = None
        self.exposure = None
        self.sway = (0., 0.)

    def setup(self):
        world = self.world
        self.pc = GAME.get_player_controller(world, 0)
        self.pawn = GAME.get_player_pawn(world, 0)
        self.camera = self.pawn.get_component_by_class(ue.CameraComponent) if self.pawn else None
        if self.camera:
            self.camera.set_relative_location(ue.Vector(0., 0., EYE_OFFSET), False, True)
        receiver = self.study.receiver
        if not self.camera or not receiver:
            return False
        # Every choice rebuilds the scene from the base memory, so nothing lingers (sound included).
        receiver.set_editor_property('KeepPrevious', False)
        cls = ue.load_class(None, '/Game/MemoryOrbs/Blueprints/BP_MemoryStory.BP_MemoryStory_C')
        self.story = GAME.get_actor_of_class(world, cls)
        self.screen = Screen(self.pc)
        self.subtitles = Subtitles(self.pawn, self.camera, self.screen)
        self.sounds = Sounds()
        self.layout_credits = self.subtitles.layout['credits']
        self.hint = Hint(self.pawn, self.camera, self.screen, 'move')
        self.key_hint = KeyHint(self.pawn, self.camera, self.screen)
        self.x01 = X01(self, KeyHint)
        rot = self.pc.get_control_rotation()
        self.intro_yaw = rot.yaw
        self.intro_pitch = Spring(INTRO_PITCH)
        # Still while the first thought is spoken; control returns with the hint.
        self.pc.set_ignore_move_input(True)
        self.pc.set_ignore_look_input(True)
        self.held = True
        self.ready = True
        return True

    def say_once(self, line, done=None):
        if line not in self.said:
            self.said.add(line)
            self.subtitles.say(line, done)

    # --- ticks ---------------------------------------------------------------------
    def pre_tick(self, delta):
        """Undo the first-E gate before orb_study and the letter read the story state."""
        try:
            # GATE_STATE is never used by the Blueprints, so always give it back.
            self.gated = False
            story = getattr(self, 'story', None)
            if story and ue.SystemLibrary.is_valid(story) and story.get_editor_property('State') == GATE_STATE:
                story.set_editor_property('State', 0)
        except TypeError:
            self.story = None  # the play world has just ended
        except Exception:
            self.report('pre')

    def tick(self, delta):
        self.study.tick(delta)
        try:
            self.story_tick(delta)
        except Exception:
            self.report('tick')

    def report(self, where):
        text = traceback.format_exc()
        if text not in self.errors:
            self.errors.add(text)
            ue.log_error(f'story_extras {where}: {text}')

    def story_tick(self, delta):
        world = EDITOR.get_game_world()
        if world != self.world:
            self.reset(world)
        if not world or not hasattr(self, 'clock'):
            return
        if not self.ready:
            if not self.study.fragments or not self.setup():
                return
        dt = min(delta, .25)
        self.clock += dt
        if self.clock >= START_DELAY:
            self.say_once('start', self.wake)
        if self.ending:
            self.ending.tick(dt)
            self.subtitles.tick(dt)
            self.hint.overlay.show(0.)
            self.key_hint.overlay.show(0.)
            self.calm_exposure(True)
            self.hide_story_ticket()
            return
        self.mark_letter()
        self.alive(dt)
        fragments = self.study.fragments
        self.orbs(fragments, dt)
        self.first_e(fragments)
        self.footsteps(dt)
        landmine = self.landmine_active()
        self.restore_void()
        if landmine:
            door = self.story.get_editor_property('Door')
            if door.get_editor_property('visible') and door.get_editor_property('hidden_in_game'):
                door.set_hidden_in_game(False, False)  # hidden by prime_door before X01
        else:
            # X01 shows the same door as its green terminal door; the white fade, the
            # whoosh and the ticket ending belong to the item orbs only.
            self.door()
        self.subtitles.tick(dt)
        v = self.pawn.get_velocity()
        reading = bool(self.study.diary and getattr(self.study.diary, 'reading', False))
        self.calm_exposure(reading or self.door_age is not None)
        # The movement note steps aside for the E prompt, which sits in the same place.
        self.hint.tick(dt, math.hypot(v.x, v.y), self.subtitles.busy or reading or self.key_hint.alpha > 0. or landmine)
        state = self.story.get_editor_property('State')
        # At -.4 the prompt sits where subtitles go, so it waits while any line is spoken.
        e_ok = 'near_orb' in self.said and not self.subtitles.busy
        close = reading and getattr(self.study.diary, '_story_close', False)
        self.key_hint.tick(dt, close or (self.e_nearby and state in (0, GATE_STATE) and e_ok and not reading))
        self.watch_selection()
        self.x01.tick(dt)  # after all overlays: while X01 runs it moves them onto M_StoryScreen
        if not landmine:
            self.watch_ending()

    def alive(self, dt):
        """A person, not a tripod: lift the head during the first line, then breathe and sway."""
        t = self.clock
        if self.held:
            goal = INTRO_PITCH if t < 1.2 else -3.
            pitch = self.intro_pitch.step(goal, dt, 2.1, .8)
            yaw = self.intro_yaw + 2.5 * noise(.45 * t, 21.) + 4. * bump(t, 3.2, 6.5)
            roll = .9 * noise(.5 * t, 22.) * (1. - smooth((t - 3.) / 3.))
            self.pc.set_control_rotation(ue.Rotator(roll=roll, pitch=pitch, yaw=yaw))
        else:
            # Tiny sway added on top of the player's own look, as a change from last frame.
            sway = (.3 * noise(.32 * t, 31.), .4 * noise(.27 * t, 32.))
            if not getattr(self.study.diary, 'reading', False):
                r = self.pc.get_control_rotation()
                self.pc.set_control_rotation(ue.Rotator(roll=r.roll, pitch=r.pitch + sway[0] - self.sway[0],
                                                        yaw=r.yaw + sway[1] - self.sway[1]))
            self.sway = sway
        breath = .45 * math.sin(2. * math.pi * t / 4.3)
        self.camera.set_relative_location(ue.Vector(0., 0., EYE_OFFSET + breath), False, True)

    def mark_letter(self):
        # The letter writes custom depth; orb dust and teleport rings hide behind it.
        diary = self.study.diary
        if not self.page_marked and diary and diary.page:
            diary.page.set_render_custom_depth(True)
            self.page_marked = True

    def orbs(self, fragments, dt):
        eye = GAME.get_player_camera_manager(self.pc, 0).get_camera_location()
        for i, f in enumerate(fragments):
            oid = getattr(f, 'orb_id', f.number)  # X01 and Y01 share the number '01'
            if f.selected is not None and oid not in self.was_selected:
                self.was_selected.add(oid)
                self.sounds.play(self.pawn, self.sounds.sparkle, .8)
            if f.selected is None:
                self.was_selected.discard(oid)
            if getattr(f, 'resting', False) or not f.mesh.is_visible():
                continue
            if (f.mesh.get_world_location() - eye).length() < NEAR_DISTANCE:
                self.say_once('near_orb')
            self.float_orb(f, i)

    def float_orb(self, f, index):
        parts = [f.mesh, f.mini] + ([f.lights.mesh] if f.lights else [])
        base = self.bob.setdefault(getattr(f, 'orb_id', f.number), {})
        phase = index * 1.37
        dz = BOB_HEIGHT * math.sin(2. * math.pi * self.clock / BOB_PERIOD + phase) if f.selected is None else 0.
        # BP_MemoryOrb nudges OrbMesh/Mini with AddWorldOffset every tick, so their height at
        # any moment is not a rest pose. Body, mini model and light points all share the
        # trigger's centre height; only this float moves them, together.
        for part in parts:
            name = part.get_name()
            if name not in base:
                base[name] = part.get_editor_property('relative_location')
            b = base[name]
            part.set_relative_location(ue.Vector(b.x, b.y, dz), False, True)

    def first_e(self, fragments):
        """Until the first-E line has been said, the orbs' own E check must not fire.
        Their Blueprint only selects while the story state is 0, so the state is held at
        GATE_STATE while the world ticks and given back in pre_tick. Their BeginOverlap also
        waits for state 0, so overlaps are delivered from here instead."""
        if self.unlocked or self.story.get_editor_property('State') != 0:
            return
        inside = False
        for f in fragments:
            if getattr(f, 'resting', False) or not f.mesh.is_visible():
                continue
            if f.actor.get_editor_property('bInside'):
                inside = True
            elif f.trigger.is_overlapping_actor(self.pawn):
                f.actor.call_method('ReceiveActorBeginOverlap', (self.pawn,))
                inside = True
        if inside and 'first_e' not in self.said and self.e_pressed():
            self.say_once('first_e', self.unlock)
        self.story.set_editor_property('State', GATE_STATE)
        self.gated = True

    def e_pressed(self):
        return self.pc.was_input_key_just_pressed(self.e_key)

    def wake(self):
        """End of the first thought: hand control over and show how to move."""
        if self.held:
            self.held = False
            self.pc.set_ignore_move_input(False)
            self.pc.set_ignore_look_input(False)
        self.hint.start()

    def unlock(self):
        self.unlocked = True

    def footsteps(self, dt):
        v = self.pawn.get_velocity()
        speed = math.hypot(v.x, v.y)
        motion = getattr(builtins, '_memory_orbs_motion', None)
        airborne = bool(motion and getattr(motion, 'offset', 0.) > .5)
        zones = getattr(motion, 'zones', None)
        loc = self.pawn.get_actor_location()
        base = loc.z - getattr(motion, 'applied', 0.)
        grass = bool(zones) and zones.any('MO_Grass', loc.x, loc.y, base)
        # Stepping onto or off a low wall is a footstep of its own.
        on_wall = bool(motion) and getattr(motion, 'lift_target', 0.) > 1.
        if on_wall != self.on_wall and not airborne:
            self.sounds.step(self.pawn, .5)
            self.step_distance = 0.
        self.on_wall = on_wall
        # Walking through bushes: leaves brush past every half second or so.
        if zones and speed > 25. and zones.any('MO_Bush', loc.x, loc.y, base, 20.):
            self.bush_timer = 0. if self.bush_timer is None else self.bush_timer - dt
            if self.bush_timer <= 0.:
                self.sounds.rustle(self.pawn, .3 + .35 * min(1., speed / 260.))
                self.bush_timer = random.uniform(.45, .75) * 225. / max(speed, 120.)
        else:
            self.bush_timer = None
        if self.was_airborne and not airborne:
            self.sounds.step(self.pawn, .55, grass and not on_wall)
            self.step_distance = 0.
        self.was_airborne = airborne
        if airborne:
            return
        if speed < 25.:
            self.step_distance = 45.
            return
        stride = 70. + .15 * speed
        self.step_distance += speed * dt
        if self.step_distance >= stride:
            self.step_distance -= stride
            self.sounds.step(self.pawn, .22 + .3 * min(1., speed / 260.), grass and not on_wall)

    def door(self):
        door = self.story.get_editor_property('Door')
        # The Blueprint's own flag: is_visible() in play also counts hidden-in-game, which
        # prime_door sets.
        if not door.get_editor_property('visible'):
            self.door_played = False
            self.door_age = None
            self.door_fading = None
            self.prime_door(door)
            return
        self.fade_door(door)
        if self.door_played:
            return
        d = door.get_world_location() - self.pawn.get_actor_location()
        if math.hypot(d.x, d.y) < 130.:
            self.door_played = True
            self.sounds.play(self.pawn, self.sounds.whoosh, .9)

    def prime_door(self, door):
        """The Blueprint shows the door and sets its material in the same frame, and that frame
        is drawn before this script runs, so the solid door flashed. Keep the door hidden in
        game while it waits; fade_door reveals it once the fade material is on."""
        if not door.get_editor_property('hidden_in_game'):
            door.set_hidden_in_game(True, False)

    def fade_door(self, door):
        """Fade the door in with a dithered copy of its look (the door is a Nanite mesh, which
        takes masked but not translucent materials), and keep it once fully in."""
        if self.door_age is None:
            self.door_age = 0.
            original = door.get_material(0)
            mid = door.create_dynamic_material_instance(0, ue.load_asset(STORY + '/M_StoryDoor'))
            try:
                mid.set_vector_parameter_value('Color', ue.MaterialEditingLibrary
                                               .get_material_instance_vector_parameter_value(original, 'Color'))
                mid.set_scalar_parameter_value('Glow', ue.MaterialEditingLibrary
                                               .get_material_instance_scalar_parameter_value(original, 'Glow'))
            except Exception:
                pass
            mid.set_scalar_parameter_value('Opacity', 0.)
            self.door_fading = (mid, original)
            # A Nanite mesh takes a frame or two to draw with a new material; revealing it at
            # once let the solid door flash for a frame. Stay hidden a few frames first.
            self.door_reveal = 3
        if not self.door_fading:
            return
        mid, original = self.door_fading
        if self.door_reveal > 0:
            if door.get_material(0) != mid:
                door.set_material(0, mid)   # the Blueprint set its own material again
                self.door_reveal = 3
            self.door_reveal -= 1
            if self.door_reveal == 0:
                door.set_hidden_in_game(False, False)
            return
        self.door_age += min(GAME.get_world_delta_seconds(self.world), .25)
        a = smooth(self.door_age / DOOR_FADE)
        mid.set_scalar_parameter_value('Opacity', a)
        if a >= 1.:
            # Keep the fade material at full opacity rather than going back to MI_Door_White:
            # that one cancels auto exposure (EyeAdaptationInverse) and reads as flat white,
            # while this one stays bright enough to bloom into a glow.
            mid.set_scalar_parameter_value('Opacity', 1.)
            self.door_fading = None

    def calm_exposure(self, on):
        """Bright things close to the eye (the letter, the white door) drag auto exposure down,
        and the sky, which follows exposure unlike the splats, goes black. While they are up,
        darken very slowly and recover quickly afterwards.
        A separate post-process component, set up before it is registered: editing the pawn's
        camera settings from Python destroys the camera."""
        quiet = ue.PropertyAccessChangeNotifyMode.NEVER
        weight = 1. if on else 0.
        if self.exposure:
            if self.exposure_weight != weight:
                self.exposure.set_editor_property('blend_weight', weight, quiet)
                self.exposure_weight = weight
            return
        pp = self.pawn.call_method('AddComponentByClass', (
            ue.PostProcessComponent.static_class(), False, ue.Transform(), True))
        s = pp.get_editor_property('settings')
        s.set_editor_property('override_auto_exposure_speed_up', True)
        s.set_editor_property('auto_exposure_speed_up', .05)
        s.set_editor_property('override_auto_exposure_speed_down', True)
        s.set_editor_property('auto_exposure_speed_down', 8.)
        pp.set_editor_property('settings', s, quiet)
        pp.set_editor_property('unbound', True, quiet)
        pp.set_editor_property('priority', 50., quiet)
        pp.set_editor_property('blend_weight', weight, quiet)
        self.exposure_weight = weight
        self.pawn.call_method('FinishAddComponent', (pp, False, ue.Transform()))
        self.exposure = pp

    def watch_ending(self):
        ticket = self.story.get_editor_property('Ticket')
        parent = ticket.get_attach_parent()
        if ticket.is_visible() and ticket.static_mesh and isinstance(parent, ue.CameraComponent):
            self.begin_ending(ticket.static_mesh, ticket.get_material(0))

    def begin_ending(self, mesh, material):
        self.hide_story_ticket()
        self.story.get_editor_property('Door').set_visibility(False, True)
        for f in self.study.fragments:
            f.actor.set_actor_hidden_in_game(True)
            f.actor.set_actor_enable_collision(False)
        for actor in GAME.get_all_actors_of_class(self.world, ue.load_class(None, self.g['ROOT'] + '/Blueprints/BP_MemoryOrb_Haohao.BP_MemoryOrb_Haohao_C')):
            actor.set_actor_hidden_in_game(True)
            actor.set_actor_enable_collision(False)
        self.ending = Ending(self, mesh, material)

    def hide_story_ticket(self):
        ticket = self.story.get_editor_property('Ticket')
        if ticket.is_visible():
            ticket.set_visibility(False, True)

    def debug_ending(self, item='plane', hold=None):
        """Run the ending now (for testing in play): extras.debug_ending('train').
        hold=10.5 freezes it with the ticket raised, for tuning story_hand.py."""
        if self.ending:
            self.ending.hand.destroy()
        mesh = ue.load_asset('/Game/MemoryOrbs/Items/' + ('SM_Ticket_Train' if item == 'train' else 'SM_Ticket_Plane'))
        self.begin_ending(mesh, None)
        self.ending.hold = hold

    def debug_hand(self):
        """Rebuild only the hand from the current story_hand.py (play keeps running)."""
        global Hand
        Hand = runpy.run_path(str(HERE / 'story_hand.py'))['Hand']
        e = self.ending
        mesh, material = e.hand.ticket.static_mesh, e.hand.ticket.get_material(0)
        e.hand.destroy()
        e.hand = Hand(self.pawn, mesh, material)


def scatter_memories(actors, pawn):
    """orb_study's scatter for this level: the same shuffle and the same two demo clearings in
    front of spawn. For the demo X01 replaces B20 and stays where B20 is placed in the map
    (1F outside), rather than at the fixed (-720, 275, 210) of haohao's campus; that spot
    is left out of the shuffle."""
    x01 = ue.load_asset('/Game/MemoryOrbs/Data/Orbs/DA_Orb_X01')
    landmine = [a for a in actors
                if str(a.get_editor_property('Memory').get_editor_property('OrbId')) == 'B20'] if x01 else []
    for actor in landmine:
        actor.set_editor_property('Memory', x01)
    actors = [a for a in actors if a not in landmine]
    anchors = [actor.get_actor_location() for actor in actors]
    spawn = pawn.get_actor_transform()

    def local(point):
        return spawn.inverse_transform_location(point)

    ahead = [point for point in anchors if local(point).x > 0.]
    front = sorted(ahead, key=lambda point: local(point).length())[:2]
    front.sort(key=lambda point: local(point).y)
    demo = dict(zip(('B08', 'Y16'), front))
    for point in front:
        anchors.remove(point)
    random.shuffle(anchors)
    for actor in actors:
        orb_id = str(actor.get_editor_property('Memory').get_editor_property('OrbId'))
        if orb_id in demo:
            actor.set_actor_location(demo[orb_id], False, True)
            continue
        anchor = anchors.pop()
        angle = random.uniform(0., math.tau)
        radius = random.uniform(0., 25.)
        offset = ue.Vector(radius * math.cos(angle), radius * math.sin(angle),
                           random.uniform(-30., 30.))
        actor.set_actor_location(anchor + offset, False, True)


def install():
    study_globals = getattr(builtins, '_memory_orbs_study', None)
    if not study_globals:
        raise RuntimeError('story_extras needs orb_study globals in builtins._memory_orbs_study')
    for name in ('_memory_orbs_story_handle', '_memory_orbs_story_pre_handle'):
        old = getattr(builtins, name, None)
        if old:
            (ue.unregister_slate_pre_tick_callback if 'pre' in name else ue.unregister_slate_post_tick_callback)(old)
    # orb_study registered its own tick; run it from here instead so the order is fixed.
    if study_globals.get('handle'):
        ue.unregister_slate_post_tick_callback(study_globals['handle'])
        study_globals['handle'] = None
    extras = Extras(study_globals)
    builtins._memory_orbs_story = extras
    builtins._memory_orbs_story_pre_handle = ue.register_slate_pre_tick_callback(extras.pre_tick)
    builtins._memory_orbs_story_handle = ue.register_slate_post_tick_callback(extras.tick)


install()
