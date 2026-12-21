"""Editor play for the campus and study levels. Blueprints own proximity, E and scene changes."""
import json
import math
import random
import runpy
import struct
from pathlib import Path
import unreal as ue

ROOT = '/Game/MemoryOrbs/haohao'
LEVELS = {'L_OrbStudy', 'L_OrbStudy_B08', 'L_OrbExplore'}
GAME = ue.GameplayStatics
EDITOR = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)


SOURCES = Path(__file__).parent / 'Sources'
VoidMemory = runpy.run_path(str(SOURCES.parent / 'void_memory.py'))['VoidMemory']
PREVIEW_SECONDS = 5.
GATHER_SECONDS = 1.5
EXIT_GRACE = .3
RETURN_SECONDS = 1.
SCATTER_SECONDS = 2.8
BITS = runpy.run_path(str(SOURCES.parent.parent / 'Python/import_memories.py'))['BITS']
PREVIEW = {
    'Y01': 'color_temp', 'P02': 'brightness', 'B03': 'weather', 'Y04': 'brightness',
    'Y05': 'saturation', 'Y06': 'saturation', 'Y07': 'saturation', 'B08': 'color_temp',
    'Y09': 'sound', 'Y10': 'brightness', 'B11': 'weather', 'Y12': 'brightness',
    'Y13': 'color_temp', 'Y14': 'color_temp', 'Y15': 'color_temp', 'Y16': 'sound',
    'B17': 'weather', 'Y18': 'saturation', 'P19': 'weather', 'B20': 'weather',
}
# Disguise landmines as normal orbs (matching miniature + subtle single-use preview) until E is pressed.
LANDMINE_DISGUISE = {
    'X01': ('B20', 'color_temp'),  # rm -rf -> folder
    'X02': ('Y12', 'brightness'),  # 忘記存檔 -> takeout coffee
    'X03': ('B17', 'weather'),     # 作業中午十二點截止 -> hourglass
}
# Ultra-subtle low-volume preview sound cue for landmines (only plays once per preview, stops on leave/trigger).
LANDMINE_TELL_SOUND = {
    'X01': (ROOT + '/Sounds/S_X01_Keys', .14, .94),
}


def smooth(x):
    x = min(1., max(0., x))
    return x * x * (3. - 2. * x)


def campus_targets(world):
    campus = GAME.get_actor_of_class(world, ue.GaussianSplatActor)
    scan = campus.get_component_by_class(ue.GaussianSplatComponent).get_world_transform()
    positions = json.loads((SOURCES / 'CampusTargets.json').read_text(encoding='ascii'))
    return [scan.transform_location(ue.Vector(*p)) for p in positions]


class LightPoints:
    """The same instances travel from the shell to the miniature, then to the campus."""
    def __init__(self, actor, asset, color, mini_scale, tell_kind=None):
        source = SOURCES / (asset.get_name() + '.ply')
        raw = source.read_bytes().split(b'end_header\n', 1)[1]
        # The generators use the same 14-float layout and NanoGS axis conversion.
        assert len(raw) == asset.get_splat_count() * 56
        rng = random.Random(asset.get_splat_count())
        self.points = []
        self.focus = None
        self.tell_kind = tell_kind
        self.tell_key = None
        self.tell_jitter = []
        for i in rng.sample(range(asset.get_splat_count()), 256):
            y, nz, x = struct.unpack_from('<3f', raw, i * 56)
            target = ue.Vector(x, y, -nz) * (100. * mini_scale)
            z = rng.uniform(-1., 1.)
            a = rng.uniform(0., math.tau)
            r = math.sqrt(1. - z*z)
            shell = ue.Vector(r*math.cos(a), r*math.sin(a), z) * 41.
            curl = ue.Vector(-shell.y, shell.x, 0.) * .4
            delay = rng.uniform(0., .28)
            self.points.append((shell, target - shell, curl, delay, rng.uniform(.012, .023)))
            if tell_kind:
                self.tell_jitter.append(ue.Vector(rng.uniform(-1., 1.), rng.uniform(-1., 1.), rng.uniform(-1., 1.)))
        self.mesh = actor.call_method('AddComponentByClass', (
            ue.InstancedStaticMeshComponent.static_class(), False, ue.Transform(), False))
        self.mesh.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        self.mesh.set_cast_shadow(False)
        self.mesh.set_absolute(False, True, True)
        self.mesh.set_static_mesh(ue.load_asset('/Engine/BasicShapes/Sphere'))
        mat = self.mesh.create_dynamic_material_instance(0, ue.load_asset(ROOT + '/Materials/M_OrbPoint'))
        mat.set_vector_parameter_value('Color', ue.LinearColor(color.r, color.g, color.b, 1.))
        self.material = mat
        self.strength = None
        self.mesh.set_visibility(False)

    def _tell_state(self, now, strength):
        if not self.tell_kind or now is None or strength < .25:
            return None, 0.
        if self.tell_kind == 'X01':
            p = now % 2.9
            if 2.35 <= p <= 2.53:
                return ('X01_drop', int(p * 24.)), p
            if 2.58 <= p <= 2.64:
                return ('X01_blink', int(p * 24.)), p
            # A few stray points continuously drift subtly out of place once close.
            return ('X01_idle', int(now * 6.)), now
        if self.tell_kind == 'X02':
            p = now % 3.2
            if 2.40 <= p <= 2.72:
                return ('X02_fade', int(p * 20.)), p
            return ('X02_idle', int(now * 6.)), now
        if self.tell_kind == 'X03':
            p = now % 1.0
            if p <= .09:
                return ('X03_tick', int(p * 30.)), p
            if .16 <= p <= .21:
                return ('X03_echo', int(p * 30.)), p
            return None, 0.
        return None, 0.

    def gather(self, focus, strength, now=None):
        tell_key, tell_t = self._tell_state(now, strength)
        if self.focus == focus and self.strength == strength and self.tell_key == tell_key:
            return
        if self.strength != strength:
            self.material.set_scalar_parameter_value('Glow', 4. * strength)
            self.strength = strength
        self.focus = focus
        self.tell_key = tell_key
        fade = 1.28 * smooth((focus - .53) / .4)
        mode = tell_key[0] if tell_key else None
        transforms = []
        for idx, (shell, delta, curl, delay, size) in enumerate(self.points):
            t = smooth((focus - delay) / .72)
            pos = shell + delta * t + curl * (4. * t * (1. - t))
            # Leave the silhouette readable before the NanoGS detail takes over.
            scale = size * strength * (1. + .55 * t - fade)
            if mode:
                jit = self.tell_jitter[idx]
                if mode == 'X01_drop':
                    if idx % 7 == 0:
                        scale = 0.
                    elif idx % 5 == 0:
                        pos = pos + jit * 4.2
                elif mode == 'X01_blink':
                    if idx % 11 == 0:
                        scale = 0.
                elif mode == 'X01_idle':
                    if idx % 29 == 0:
                        drift = math.sin(tell_t * 2.1 + idx) * 3.8
                        pos = pos + jit * drift
                elif mode == 'X02_fade':
                    if delay > .15:
                        pos = pos + jit * (math.sin(tell_t * 36. + idx) * 2.4)
                        scale *= .68
                elif mode == 'X02_idle':
                    if idx % 32 == 0:
                        pos = pos + jit * (3.5 + math.sin(tell_t * 1.7 + idx) * 1.8)
                elif mode == 'X03_tick':
                    if idx % 6 == 0:
                        pos = pos + jit * 3.4
                        scale *= 1.18
                elif mode == 'X03_echo':
                    if idx % 9 == 0:
                        pos = pos + jit * 1.8
            transforms.append(ue.Transform(location=pos, scale=ue.Vector(scale, scale, scale)))
        if self.mesh.get_instance_count():
            self.mesh.batch_update_instances_transforms(0, transforms, False, True, True)
        else:
            self.mesh.add_instances(transforms, False)

    def release(self, camera, targets):
        # Freeze the release pose. Destinations are real scan samples, not a
        # camera-attached sphere; turning during the transition cannot drag them.
        eye = camera.get_camera_location()
        view = camera.get_camera_rotation().quaternion()
        local = self.mesh.get_world_transform()
        visible = []
        outside = []
        for target in targets:
            p = view.unrotate_vector(target - eye)
            bucket = visible if abs(p.y) < p.x and abs(p.z) < .48 * p.x else outside
            bucket.append(target)
        rng = random.Random(len(visible))
        rng.shuffle(visible)
        rng.shuffle(outside)
        self.paths = []
        for i, (_, _, _, delay, size) in enumerate(self.points):
            start = self.mesh.get_instance_transform(i).translation
            pool = visible if visible and (i % 5 or not outside) else outside
            target = pool[i % len(pool)]
            end = local.inverse_transform_location(target)
            distance = (target - eye).length()
            bend = ue.Vector(0., rng.uniform(-110., 110.), rng.uniform(40., 140.))
            arc = local.inverse_transform_direction(view.rotate_vector(bend))
            self.paths.append((start, end - start, arc, delay, size, distance / 180.))

    def scatter(self, age):
        transforms = []
        for start, delta, arc, delay, size, depth in self.paths:
            elapsed = age - delay
            t = smooth(elapsed / .56)
            pos = start + delta * t + arc * (4. * t * (1. - t))
            # Compensate for perspective and leave a short glint at the scan point.
            scale = size * (1. + t * depth) * (1. - smooth((elapsed - .48) / .24))
            transforms.append(ue.Transform(location=pos, scale=ue.Vector(scale, scale, scale)))
        self.mesh.batch_update_instances_transforms(0, transforms, False, True, True)


def orb_surface(actor, memory, material_name):
    mesh = actor.get_editor_property('OrbMesh')
    source = ue.load_asset(f'{ROOT}/Materials/{material_name}')
    material = mesh.create_dynamic_material_instance(0, source)
    color = memory.get_editor_property('MainColor')
    rim = memory.get_editor_property('RimColor')
    material.set_vector_parameter_value('Body', ue.LinearColor(color.r, color.g, color.b, 1.))
    material.set_vector_parameter_value('Spark', ue.LinearColor(rim.r, rim.g, rim.b, 1.))
    material.set_scalar_parameter_value('Start', -20.)
    mesh.set_cull_distance(1450.)
    for layer in ('Dots', 'Glow'):
        actor.get_editor_property(layer).set_hidden_in_game(True)
    return mesh, material


class Fragment:
    def __init__(self, actor, targets):
        self.actor = actor
        # BeginPlay already created the shared prompt. Only show the study's E key.
        prompt = actor.get_editor_property('Prompt')
        if prompt:
            prompt.set_visibility(ue.SlateVisibility.COLLAPSED)
        visual = actor.get_editor_property('Memory')
        orb_id = str(visual.get_editor_property('OrbId'))
        self.number = orb_id[1:]
        # Study copies supply only the model and scale. Both overlap and E
        # must use the same imported memory as the shared level.
        self.memory = visual
        if visual.get_path_name().startswith(f'{ROOT}/Memories/'):
            self.memory = ue.load_asset(f'/Game/MemoryOrbs/Data/Orbs/DA_Orb_{orb_id}')
            if not self.memory:
                raise RuntimeError(f'Missing imported memory for {orb_id}')
            actor.set_editor_property('Memory', self.memory)
        self.source_memory = self.memory
        self.orb_id = orb_id
        self.is_landmine = orb_id in LANDMINE_DISGUISE
        self.preview_source = None
        self.preview_field = None
        self.preview_copy = None
        if self.is_landmine:
            cover_id, self.preview_field = LANDMINE_DISGUISE[orb_id]
            self.preview_source = ue.load_asset(f'/Game/MemoryOrbs/Data/Orbs/DA_Orb_{cover_id}')
        material_name = f'MI_Orb_{self.number}' if self.number in ('01', '03', '08', '16') else 'M_OrbDust'
        self.mesh, self.material = orb_surface(actor, self.memory, material_name)
        self.mesh_collision = self.mesh.get_collision_enabled()
        self.mini = actor.get_editor_property('Mini')
        self.mini.set_absolute(False, True, True)
        self.mini.set_splat_asset(None)
        self.base_splat_scale = .38 if self.orb_id == 'X02' else .48
        self.mini.splat_scale = self.base_splat_scale
        self.base_mini_loc = self.mini.get_editor_property('relative_location')
        self.base_rotation = None
        self.mini.set_hidden_in_game(False)
        self.mini.set_visibility(True)
        self.tell_sound_played = False
        self.tell_audio = None
        self.asset = visual.get_editor_property('MiniSplat')
        if self.asset:
            scale = visual.get_editor_property('MiniScale')
        else:
            mini_key = LANDMINE_DISGUISE[orb_id][0] if self.is_landmine else orb_id
            name = {'B08': 'GS_B08_Plane', 'Y16': 'GS_Y16_Train'}.get(mini_key, f'GS_{mini_key}')
            self.asset = ue.load_asset(f'{ROOT}/MiniSplats/{name}')
            scale = .15
        self.targets = targets
        self.mini_size = ue.Vector(scale, scale, scale)
        self.lights = None
        self.started = None
        self.finished = False
        self.return_age = None
        self.left_at = None
        self.trigger = actor.get_editor_property('Trigger')
        self.radius = self.trigger.get_unscaled_sphere_radius()
        self.selected = None

    def stop_tell_audio(self, fade=.22):
        if self.tell_audio:
            try:
                if self.tell_audio.is_playing():
                    if fade > 0.:
                        self.tell_audio.fade_out(fade, 0.)
                    else:
                        self.tell_audio.stop()
            except Exception:
                pass
            self.tell_audio = None

    def reset(self):
        self.stop_tell_audio(0.)
        self.memory = self.source_memory
        self.actor.set_editor_property('Memory', self.source_memory)
        self.actor.set_actor_hidden_in_game(False)
        self.actor.set_actor_enable_collision(True)
        self.mesh.set_visibility(True)
        self.mesh.set_collision_enabled(self.mesh_collision)
        self.material.set_scalar_parameter_value('Start', -20.)
        self.material.set_scalar_parameter_value('Picked', 1000000.)
        self.mini.set_splat_asset(None)
        self.mini.set_visibility(True)
        self.mini.splat_scale = self.base_splat_scale
        self.mini.set_relative_location(self.base_mini_loc, False, True)
        if self.base_rotation is not None:
            self.mini.set_world_rotation(self.base_rotation, False, True)
        if self.lights:
            self.lights.mesh.set_visibility(False)
            self.lights.mesh.clear_instances()
            self.lights.focus = None
            self.lights.strength = None
            self.lights.tell_key = None
        self.trigger.set_sphere_radius(self.radius, True)
        self.started = None
        self.finished = False
        self.return_age = None
        self.left_at = None
        self.selected = None
        self.preview_copy = None
        self.tell_sound_played = False

    def apply_mini_tell(self, opacity, now):
        scale = self.mini_size * opacity
        vis = True
        loc = self.base_mini_loc
        rot = self.base_rotation
        splat_scale = self.base_splat_scale
        if self.is_landmine and now is not None and opacity > .25:
            if self.orb_id == 'X01':
                # Folder briefly flickers out or shifts sideways like a vanishing file.
                p = now % 2.9
                if (2.40 <= p <= 2.49) or (2.58 <= p <= 2.63):
                    vis = False
                elif (2.35 <= p < 2.40) or (2.49 < p < 2.58):
                    loc = ue.Vector(self.base_mini_loc.x, self.base_mini_loc.y + 1.8, self.base_mini_loc.z)
            elif self.orb_id == 'X02':
                # Unsaved draft momentarily thins out and shrinks slightly before snapping back.
                p = now % 3.2
                if 2.45 <= p <= 2.68:
                    splat_scale = .26
                    scale = scale * .92
            elif self.orb_id == 'X03':
                # Hourglass gives a crisp clock-like yaw twitch every 2 seconds.
                p = now % 2.0
                if p <= .11 and rot is not None:
                    rot = ue.Rotator(rot.roll, rot.pitch, rot.yaw + 4.2)
        self.mini.set_visibility(vis)
        self.mini.splat_scale = splat_scale
        self.mini.set_relative_location(loc, False, True)
        if rot is not None:
            self.mini.set_world_rotation(rot, False, True)
        self.mini.set_world_scale3d(scale)

    def show_mini(self, age, now=None):
        eye = GAME.get_player_camera_manager(self.actor, 0).get_camera_location()
        center = self.mesh.get_world_location()
        distance = (center - eye).length()
        # Reach full brightness before the pawn overlaps the preview trigger.
        strength = smooth((400. - distance) / 170.)
        if not strength and (not self.lights or not self.lights.focus):
            if self.lights and self.lights.mesh.is_visible():
                self.lights.mesh.set_visibility(False)
            return
        if not self.lights:
            tell_kind = self.orb_id if self.is_landmine else None
            self.lights = LightPoints(
                self.actor, self.asset, self.memory.get_editor_property('MainColor'),
                self.mini_size.x, tell_kind=tell_kind)
            # Frame the first approach once, then let the player walk around the model.
            look = ue.MathLibrary.find_look_at_rotation(eye, center)
            yaw = 18. if self.number in ('08', '16') else 9.
            rotation = ue.Rotator(0., look.pitch + (68. if self.number == '08' else 0.), look.yaw + yaw)
            self.base_rotation = rotation
            self.lights.mesh.set_world_rotation(rotation, False, True)
            self.mini.set_world_rotation(rotation, False, True)
        focus = 0.
        if age is not None:
            # Finish gathering even at the edge of the trigger. Reverse from
            # the current pose if the player walks away before it completes.
            elapsed = self.return_age if self.finished else age
            if elapsed is None:
                elapsed = 0.
            focus = smooth(elapsed / GATHER_SECONDS)
            if self.finished:
                focus *= 1. - smooth((age - elapsed) / RETURN_SECONDS)
        self.lights.gather(focus, strength, now)
        self.lights.mesh.set_visibility(strength > 0.)
        opacity = smooth((focus - .55) / .45)
        if opacity:
            self.apply_mini_tell(opacity, now)
            self.mini.set_splat_asset(self.asset)
        elif self.mini.get_splat_asset():
            self.mini.set_splat_asset(None)
            self.mini.set_visibility(True)

    def refresh_preview(self, receiver, show):
        pawn = GAME.get_player_pawn(self.actor, 0)
        if self.is_landmine:
            if not self.preview_source or not self.preview_field:
                return
            if not show:
                if self.preview_copy:
                    try:
                        self.actor.set_editor_property('Memory', self.preview_copy)
                        self.actor.call_method('ReceiveActorEndOverlap', (pawn,))
                    finally:
                        self.actor.set_editor_property('Memory', self.memory)
                self.actor.call_method('ReceiveActorBeginOverlap', (pawn,))
                return
            # Borrow one subtle preview parameter while keeping actor.Memory on the landmine for E.
            self.preview_copy = ue.SystemLibrary.duplicate_object(self.preview_source, self.actor)
            self.preview_copy.set_editor_property('ProvidedMask', BITS[self.preview_field])
            self.actor.call_method('ReceiveActorEndOverlap', (pawn,))
            try:
                self.actor.set_editor_property('Memory', self.preview_copy)
                receiver.set_editor_property('PreviewCount', 1)
                self.actor.call_method('ReceiveActorBeginOverlap', (pawn,))
            finally:
                receiver.set_editor_property('PreviewCount', 0)
                self.actor.set_editor_property('Memory', self.memory)
            return

        self.actor.call_method('ReceiveActorEndOverlap', (pawn,))
        if not show:
            self.actor.call_method('ReceiveActorBeginOverlap', (pawn,))
            return

        orb_id = str(self.memory.get_editor_property('OrbId'))
        field = PREVIEW[orb_id]
        full_mask = self.memory.get_editor_property('ProvidedMask')
        if not full_mask & BITS[field]:
            raise ValueError(f'{orb_id} has no {field} to preview')
        # EndOverlap matches by object identity. Use one PIE-local copy for
        # both events, limiting the available bits only during the preview draw.
        self.memory = ue.SystemLibrary.duplicate_object(self.memory, self.actor)
        self.actor.set_editor_property('Memory', self.memory)
        self.memory.set_editor_property('ProvidedMask', BITS[field])
        try:
            receiver.set_editor_property('PreviewCount', 1)
            self.actor.call_method('ReceiveActorBeginOverlap', (pawn,))
        finally:
            receiver.set_editor_property('PreviewCount', 0)
            self.memory.set_editor_property('ProvidedMask', full_mask)

    def update(self, now, receiver, story=None):
        if self.selected is not None:
            t = min(1., (now - self.selected) / SCATTER_SECONDS)
            if t == 1.:
                self.lights.mesh.set_visibility(False)
                self.lights.mesh.clear_instances()
                self.actor.set_actor_hidden_in_game(True)
                self.actor.set_actor_enable_collision(False)
                return False
            self.lights.scatter(t)
            return True

        if self.is_landmine and story and story.get_editor_property('State') == 1 and story.get_editor_property('Memory') == self.memory:
            # Landmine triggered: cancel any disguised preview and hide miniature cleanly.
            self.stop_tell_audio(0.)
            if self.started is not None and not self.finished:
                self.finished = True
                self.return_age = now - self.started
                self.trigger.set_sphere_radius(self.radius, True)
                if self.preview_copy:
                    pawn = GAME.get_player_pawn(self.actor, 0)
                    try:
                        self.actor.set_editor_property('Memory', self.preview_copy)
                        self.actor.call_method('ReceiveActorEndOverlap', (pawn,))
                    finally:
                        self.actor.set_editor_property('Memory', self.memory)
            self.mini.set_splat_asset(None)
            self.mini.set_visibility(True)
            if self.lights:
                self.lights.mesh.set_visibility(False)
            return True

        inside = self.actor.get_editor_property('bInside')
        chosen = receiver.get_editor_property('IncomingMemory') == self.memory
        if inside and self.started is None:
            self.started = now
            if not chosen:
                self.refresh_preview(receiver, True)
                # Keep Blueprint EndOverlap from restoring the scene during a
                # brief step outside. Only the active preview gets this margin.
                pawn = GAME.get_player_pawn(self.actor, 0)
                self.body = pawn.get_component_by_class(ue.SphereComponent)
                self.boundary = self.trigger.get_scaled_sphere_radius() + self.body.get_scaled_sphere_radius()
                margin = pawn.get_movement_component().max_speed * EXIT_GRACE
                self.trigger.set_sphere_radius(self.radius + margin, True)
        age = now - self.started if self.started is not None else None
        if self.is_landmine and age is not None and not self.finished and not chosen and not self.tell_sound_played and age >= 1.15:
            self.tell_sound_played = True
            cue = LANDMINE_TELL_SOUND.get(self.orb_id)
            if cue:
                asset_path, vol, pitch = cue
                snd = ue.load_asset(asset_path)
                if snd:
                    self.tell_audio = GAME.spawn_sound2d(
                        self.actor, snd, volume_multiplier=vol, pitch_multiplier=pitch)
        if age is not None and not self.finished and not chosen:
            distance = (self.body.get_world_location() - self.trigger.get_world_location()).length()
            if distance <= self.boundary:
                self.left_at = None
            elif self.left_at is None:
                self.left_at = now
            expired = self.left_at is not None and now - self.left_at >= EXIT_GRACE
            if expired or age >= PREVIEW_SECONDS:
                self.finished = True
                self.return_age = age
                self.stop_tell_audio(.25)
                self.material.set_scalar_parameter_value('Start', -20.)
                self.trigger.set_sphere_radius(self.radius, True)
                if self.actor.get_editor_property('bInside'):
                    self.refresh_preview(receiver, False)
        if not chosen or not self.lights:
            self.show_mini(age, now)
        if chosen and age is not None:
            self.selected = now
            self.mini.set_splat_asset(None)
            self.mesh.set_visibility(False)
            self.lights.release(GAME.get_player_camera_manager(self.actor, 0), self.targets)
            self.mesh.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            self.material.set_scalar_parameter_value('Picked', now)
        return True


class Diary:
    """Display the selected page when the story hands it to BP_MemoryNote."""

    def __init__(self, world, pawn):
        cls = ue.load_class(None, '/Game/MemoryOrbs/Blueprints/BP_MemoryStory.BP_MemoryStory_C')
        self.story = GAME.get_actor_of_class(world, cls)
        self.note = self.story.get_editor_property('NoteActor')
        self.pc = GAME.get_player_controller(world, 0)
        self.key = ue.Key()
        self.key.set_editor_property('key_name', 'E')
        self.pawn = pawn
        self.page = None
        self.memory = None
        self.reading = False
        self.hint = False
        self.key_texture = None
        self.letter = None
        self.close_hint = None
        self.paper_sound = ue.load_asset(ROOT + '/Sounds/S_Diary_Paper')
        self.spans_cache = None

    def ensure_key_texture(self):
        if not self.key_texture:
            self.key_texture = ue.RenderingLibrary.import_file_as_texture2d(
                self.pawn, str(SOURCES / 'Diary' / 'Key_E.png'))
        return self.key_texture

    def show_close_hint(self, visible):
        if not visible:
            if self.close_hint:
                self.close_hint.set_visibility(False)
            return
        if not self.close_hint:
            self.close_hint = self.pawn.call_method('AddComponentByClass', (
                ue.StaticMeshComponent.static_class(), False, ue.Transform(), False))
            self.close_hint.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            self.close_hint.set_cast_shadow(False)
            self.close_hint.set_static_mesh(ue.load_asset('/Engine/BasicShapes/Plane'))
            self.close_hint.set_absolute(True, True, True)
            mat = self.close_hint.create_dynamic_material_instance(
                0, ue.load_asset('/Game/MemoryOrbs/Materials/M_Ticket'))
            mat.set_texture_parameter_value('Face', self.ensure_key_texture())
        self.close_hint.set_visibility(True)
        camera = GAME.get_player_camera_manager(self.pawn, 0)
        rot = camera.get_camera_rotation()
        width, height = self.pc.get_viewport_size()
        if not width or not height:
            return
        distance = 37.
        span = 2. * distance * math.tan(math.radians(camera.get_fov_angle() / 2.))
        aspect = height / width
        size = span * min(40, max(24, height * .046)) / width / 100.
        offset = ue.Vector(distance, 0, -.442 * span * aspect)
        location = camera.get_camera_location() + rot.quaternion().rotate_vector(offset)
        facing = ue.MathLibrary.make_rot_from_xz(ue.Vector(0, 1, 0), ue.Vector(-1, 0, 0))
        orientation = ue.MathLibrary.compose_rotators(facing, rot)
        self.close_hint.set_world_transform(ue.Transform(
            location=location, rotation=orientation, scale=ue.Vector(size, size, 1)), False, True)

    def display(self, texture):
        if not self.page:
            self.page = self.pawn.call_method('AddComponentByClass', (
                ue.StaticMeshComponent.static_class(), False, ue.Transform(), False))
            self.page.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            self.page.set_cast_shadow(False)
            self.page.set_static_mesh(ue.load_asset('/Engine/BasicShapes/Plane'))
            self.page.set_absolute(True, True, True)
            self.paper = self.page.create_dynamic_material_instance(
                0, ue.load_asset('/Game/MemoryOrbs/Materials/M_Ticket'))
        self.page.set_material(0, self.paper)
        self.paper.set_texture_parameter_value('Face', texture)
        self.page.set_visibility(True)

    def open(self, memory):
        path = SOURCES / 'Diary' / (str(memory.get_editor_property('OrbId')) + '.png')
        self.display(ue.RenderingLibrary.import_file_as_texture2d(self.pawn, str(path)))
        self.letter = None
        self.show_close_hint(False)
        if self.spans_cache is None:
            spans_file = path.with_name('ink_spans.json')
            self.spans_cache = json.loads(spans_file.read_text(encoding='ascii')) if spans_file.exists() else {}
        paper_path = path.with_suffix('.paper.png')
        if paper_path.exists() and path.stem in self.spans_cache:
            blank = ue.RenderingLibrary.import_file_as_texture2d(self.pawn, str(paper_path))
            self.letter = self.page.create_dynamic_material_instance(0, ue.load_asset(ROOT + '/Materials/M_DiaryLetter'))
            self.letter.set_texture_parameter_value('Face', self.paper.get_texture_parameter_value('Face'))
            self.letter.set_texture_parameter_value('Blank', blank)
            self.closing = None
            self.shown = GAME.get_real_time_seconds(self.pawn)
            spans = self.spans_cache[path.stem]
            self.lines = []
            self.duration = .45
            for left, right in spans:
                # Advance at constant pen speed, skipping the blank end of each line.
                self.lines.append((self.duration, left, right))
                self.duration += (right - left) / self.PEN_SPEED + .50
        if self.paper_sound:
            GAME.play_sound2d(self.pawn, self.paper_sound, volume_multiplier=.20, pitch_multiplier=1.0)
        self.memory = memory
        self.reading = True
        self.opened = GAME.get_time_seconds(self.pawn)
        self.pc.set_ignore_move_input(True)
        self.pc.set_ignore_look_input(True)

    PEN_SPEED = .26  # page widths per second

    def ink_position(self, elapsed):
        if elapsed >= self.duration:
            # The return prompt occupies the final rule below the writing.
            return min(10.2, 9.8 + (elapsed - self.duration))
        for start, left, right in reversed(self.lines):
            if elapsed >= start:
                return min(right + .1, left + (elapsed - start) * self.PEN_SPEED)
        return 0.

    def update(self, now, nearby):
        state = self.story.get_editor_property('State')
        hint = nearby and state == 0
        if hint != self.hint:
            self.hint = hint
            if hint:
                self.display(self.ensure_key_texture())
            else:
                self.page.set_visibility(False)
        if hint:
            self.show_close_hint(False)
            self.position(True, 0.)
            return
        if state != 2:
            self.show_close_hint(False)
            return
        memory = self.note.get_editor_property('Memory')
        if memory and memory != self.memory and memory == self.story.get_editor_property('Receiver').get_editor_property('IncomingMemory'):
            self.open(memory)
        if not self.reading:
            self.show_close_hint(False)
            return
        age = now - self.opened
        if self.letter:
            # The story pauses at 2.5 game seconds; keep reading in real time.
            elapsed = GAME.get_real_time_seconds(self.pawn) - self.shown
            if age > .45 and self.closing is None and self.pc.was_input_key_just_pressed(self.key):
                self.closing = elapsed
                if self.paper_sound:
                    GAME.play_sound2d(self.pawn, self.paper_sound, volume_multiplier=.13, pitch_multiplier=.88)
            fade = smooth((elapsed - self.closing) / .55) if self.closing is not None else 0.
            self.letter.set_scalar_parameter_value('Opacity', smooth(elapsed / .85) * (1. - fade))
            self.letter.set_scalar_parameter_value('Reveal', self.ink_position(elapsed))
            self.position(False, elapsed, fade)
            self.show_close_hint(elapsed >= self.duration and self.closing is None)
            close = fade >= 1.
        else:
            self.position(False, age)
            close = age > .45 and self.pc.was_input_key_just_pressed(self.key)
        self.handle_input(age, close)

    def position(self, hint, age, fade=0.):
        camera = GAME.get_player_camera_manager(self.pawn, 0)
        rot = camera.get_camera_rotation()
        width, height = self.pc.get_viewport_size()
        distance = 42.
        span = 2. * distance * math.tan(math.radians(camera.get_fov_angle() / 2.))
        if not width or not height:
            return
        aspect = height / width
        if hint:
            size = span * min(48, max(28, height * .055)) / width / 100.
            offset = ue.Vector(distance, 0, -.39 * span * aspect)
        else:
            size = span * min(.86, 1.12 * aspect) / 100.
            offset = ue.Vector(distance, 0, -span * (1. - smooth(age / .45)))
            if self.letter:
                pan = smooth((age - .7) / max(.5, self.duration - .7))
                # Gentle handheld lift-in, subtle breathing sway while reading, soft lower-out on close.
                lift = (1. - smooth(age / .85)) * -1.05
                breathe = math.sin(age * 1.15) * .08
                lower = -fade * 1.35
                sway = math.sin(age * .85) * .25
                size = span * min(.84, (1.30 - .18 * pan) * aspect) / 100.
                offset = ue.Vector(distance, 0, span * aspect * (-.08 + .11 * pan) + lift + breathe + lower)
                rot = ue.MathLibrary.compose_rotators(ue.Rotator(-4.5 + sway, 0., 0.), rot)
        location = camera.get_camera_location() + rot.quaternion().rotate_vector(offset)
        facing = ue.MathLibrary.make_rot_from_xz(ue.Vector(0, 1, 0), ue.Vector(-1, 0, 0))
        orientation = ue.MathLibrary.compose_rotators(facing, rot)
        self.page.set_world_transform(ue.Transform(location=location, rotation=orientation,
                                                    scale=ue.Vector(size, size if hint else size * .75, 1)), False, True)

    def handle_input(self, age, close):

        # Let the shared note own NoteDone. Hold its three-second game-time
        # delay while reading; Slate input still runs while the world is paused.
        if close:
            self.page.set_visibility(False)
            self.show_close_hint(False)
            self.reading = False
            self.pc.set_ignore_move_input(False)
            self.pc.set_ignore_look_input(False)
            GAME.set_game_paused(self.pawn, False)
        elif age >= 2.5 and not GAME.is_game_paused(self.pawn):
            GAME.set_game_paused(self.pawn, True)


def scatter_memories(actors, pawn):
    # The map's surveyed clearings are at least 538 cm apart. Keep both
    # 190 cm triggers plus the pawn radius clear even at maximum jitter.
    anchors = [actor.get_actor_location() for actor in actors]
    # Reserve the two closest clearings in front of spawn for the demo,
    # and swap B20 in place for disguised X01 so total orbs remain 20.
    x01_mem = ue.load_asset('/Game/MemoryOrbs/Data/Orbs/DA_Orb_X01')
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
        if orb_id == 'B20' and x01_mem:
            actor.set_editor_property('Memory', x01_mem)
            actor.set_actor_location(ue.Vector(-720., 275., 210.), False, True)
            anchors.pop()
            continue
        if orb_id in demo:
            actor.set_actor_location(demo[orb_id], False, True)
            continue
        anchor = anchors.pop()
        angle = random.uniform(0., math.tau)
        radius = random.uniform(0., 25.)
        offset = ue.Vector(radius * math.cos(angle), radius * math.sin(angle),
                           random.uniform(-30., 30.))
        actor.set_actor_location(anchor + offset, False, True)


class Study:
    def __init__(self):
        self.world = None
        self.fragments = []
        self.all_fragments = []
        self.spawn_location = None
        self.spawn_rotation = None

    def reboot_campus(self):
        if not self.world or not self.receiver:
            return
        pawn = GAME.get_player_pawn(self.world, 0)
        pc = GAME.get_player_controller(self.world, 0)
        for fragment in self.all_fragments:
            fragment.reset()
        self.fragments = list(self.all_fragments)
        if self.diary:
            self.diary.memory = None
            self.diary.reading = False
            self.diary.hint = False
            if self.diary.page:
                self.diary.page.set_visibility(False)
            self.diary.show_close_hint(False)
        base = self.receiver.get_editor_property('BaseMemory')
        if base:
            old_t = self.receiver.get_editor_property('TransitionSeconds')
            self.receiver.set_editor_property('TransitionSeconds', 0.05)
            self.receiver.set_editor_property('IncomingMemory', base)
            self.receiver.call_method('SelectOrb', ())
            self.receiver.set_editor_property('TransitionSeconds', old_t)
        if self.spawn_location is not None:
            pawn.set_actor_location(self.spawn_location, False, True)
        if self.spawn_rotation is not None:
            pc.set_control_rotation(self.spawn_rotation)

    def tick(self, delta):
        world = EDITOR.get_game_world()
        if world != self.world:
            self.world = world
            self.fragments.clear()
            self.all_fragments.clear()
            self.receiver = None
            self.diary = None
            self.void = None
            if not world:
                return
            level_name = GAME.get_current_level_name(world)
            receiver_cls = ue.load_class(None, '/Game/MemoryOrbs/Blueprints/BP_MemoryReceiver.BP_MemoryReceiver_C')
            self.receiver = GAME.get_actor_of_class(world, receiver_cls)
            if not self.receiver:
                return
            cls = ue.load_class(None, ROOT + '/Blueprints/BP_MemoryOrb_Haohao.BP_MemoryOrb_Haohao_C')
            # Normal overlaps enable E. Only the first entry gets a clue.
            self.receiver.set_editor_property('PreviewCount', 0)
            self.receiver.set_editor_property('PreviewSeconds', RETURN_SECONDS)
            # The original level's night-light controller isn't in this study.
            if level_name in LEVELS:
                pp = self.receiver.get_component_by_class(ue.PostProcessComponent)
                if pp:
                    pp.add_or_update_blendable(ue.load_asset('/Game/MemoryOrbs/Materials/M_PP_NightLights_Ground'), 0.)
            # The template's flying pawn also binds E to ascend.
            pawn = GAME.get_player_pawn(world, 0)
            self.spawn_location = pawn.get_actor_location()
            self.spawn_rotation = GAME.get_player_controller(world, 0).get_control_rotation()
            if isinstance(pawn, ue.DefaultPawn):
                # The story attaches the train ticket to the player's camera.
                if not pawn.get_component_by_class(ue.CameraComponent):
                    camera = pawn.call_method('AddComponentByClass', (
                        ue.CameraComponent.static_class(), False, ue.Transform(), False))
                    camera.use_pawn_control_rotation = True
                    camera.set_constraint_aspect_ratio(False)
                movement = pawn.get_movement_component()
                movement.set_plane_constraint_normal(ue.Vector(0, 0, 1))
                movement.set_plane_constraint_origin(pawn.get_actor_location())
                movement.set_plane_constraint_enabled(True)
                movement.max_speed = 225.
            self.diary = Diary(world, pawn)
            actors = GAME.get_all_actors_of_class(world, cls)
            if level_name == 'L_OrbExplore':
                scatter_memories(actors, pawn)
            if self.diary.story:
                self.void = VoidMemory(
                    world, pawn, self.diary.story, cls,
                    on_reboot=self.reboot_campus,
                    allow_spawn=(level_name == 'L_OrbExplore'),
                )
                if self.void.orb and self.void.spawned:
                    orb_surface(self.void.orb, self.void.memory, 'M_OrbDust')
            targets = campus_targets(world) if level_name in LEVELS else []
            self.fragments = [Fragment(actor, targets) for actor in actors] if level_name in LEVELS else []
            self.all_fragments = list(self.fragments)
        if world and self.receiver:
            now = GAME.get_time_seconds(world)
            if self.void:
                self.void.update(now)
            in_void = self.void is not None and self.void.phase != 'idle'
            nearby = self.void.nearby() if self.void else False
            story = self.diary.story if self.diary else None
            for i in reversed(range(len(self.fragments))):
                fragment = self.fragments[i]
                if not fragment.update(now, self.receiver, story):
                    self.fragments.pop(i)
                elif not in_void and fragment.started is not None and fragment.actor.get_editor_property('bInside'):
                    nearby = True
            self.diary.update(now, nearby and not in_void)


study = Study()
handle = ue.register_slate_post_tick_callback(study.tick)
