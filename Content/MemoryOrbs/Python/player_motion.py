"""Editor-play movement for the haohao levels: walking speeds up while moving, Space jumps,
low walls are stepped onto.

The flying DefaultPawn is held to a horizontal plane by orb_study.py, so the jump
is applied as a height offset on top of that plane.
"""
import builtins
import math
import unreal as ue

LEVELS = {'L_OrbStudy', 'L_OrbStudy_B08', 'L_OrbExplore'}
ORB_CLASS = '/Game/MemoryOrbs/haohao/Blueprints/BP_MemoryOrb_Haohao.BP_MemoryOrb_Haohao_C'
GAME = ue.GameplayStatics
EDITOR = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)

WALK_SPEED = 225.      # cm/s, same as orb_study.py
RUN_SPEED = 260.       # cm/s after walking for RAMP_SECONDS (halved 12-18)
RAMP_SECONDS = 3.5
JUMP_SPEED = 430.      # cm/s upward
GRAVITY = 1100.        # cm/s^2
STEP_MARGIN = 30.      # cm: how far before a low wall the player starts stepping up


def _key(name):
    key = ue.Key()
    key.set_editor_property('key_name', name)
    return key


SPACE = _key('SpaceBar')


class Zones:
    """Ground zones placed by Story/place_collision.py (tagged actors, hidden in game):
    MO_Step low walls to step onto, MO_Bush bushes, MO_Grass grass. Read once per play, so
    zones moved or scaled by hand in the editor are used as they are."""
    def __init__(self, world):
        self.items = {}
        for tag in ('MO_Step', 'MO_Bush', 'MO_Grass'):
            found = []
            for a in GAME.get_all_actors_with_tag(world, tag):
                t = a.get_actor_transform(); sc = t.scale3d; l = t.translation
                mesh = a.static_mesh_component.static_mesh
                yaw = math.radians(t.rotation.rotator().yaw)
                found.append((l.x, l.y, math.cos(yaw), math.sin(yaw), 50. * abs(sc.x), 50. * abs(sc.y),
                              bool(mesh) and mesh.get_name() == 'Cylinder', l.z - 50. * abs(sc.z), l.z + 50. * abs(sc.z)))
            self.items[tag] = found

    def hits(self, tag, x, y, base, margin=0.):
        """Zones of this kind under (x, y) on the floor the player stands on (pawn centre at
        base, about 160 cm above the floor)."""
        for cx, cy, c, s, hx, hy, round_, z0, z1 in self.items.get(tag, ()):
            if not z0 < base < z0 + 400.:
                continue
            dx, dy = x - cx, y - cy
            if round_:
                if dx * dx + dy * dy <= (hx + margin) ** 2:
                    yield z0, z1
            elif abs(dx * c + dy * s) <= hx + margin and abs(-dx * s + dy * c) <= hy + margin:
                yield z0, z1

    def any(self, tag, x, y, base, margin=0.):
        return next(self.hits(tag, x, y, base, margin), None) is not None

    def step_height(self, x, y, base):
        # The feet reach the wall before the body centre does.
        return max((z1 - z0 - 5. for z0, z1 in self.hits('MO_Step', x, y, base, STEP_MARGIN)), default=0.)


def _smooth(x):
    x = min(1., max(0., x))
    return x * x * (3. - 2. * x)


class Motion:
    def __init__(self):
        self.world = None
        self.pawn = None

    def reset(self, world):
        self.world = world
        self.pawn = None
        self.moving = 0.
        self.offset = 0.
        self.velocity = 0.
        self.space_was_down = False
        self.zones = None
        self.lift = 0.          # height from stepping onto a low wall
        self.lift_v = 0.
        self.lift_target = 0.
        self.applied = 0.       # lift + jump currently added to the pawn's height
        self.last_z = None

    def tick(self, delta):
        world = EDITOR.get_game_world()
        if world != self.world:
            self.reset(world)
        if not world or GAME.get_current_level_name(world) not in LEVELS:
            return
        pawn = GAME.get_player_pawn(world, 0)
        if not isinstance(pawn, ue.DefaultPawn) or GAME.is_game_paused(world):
            return
        if pawn != self.pawn:
            self.pawn = pawn
            self.offset = 0.
            self.velocity = 0.
            self.zones = Zones(world)
            # The orb shell blocks the Pawn channel; let the player walk through it.
            # Only the Pawn response changes, so the Trigger overlap and other traces stay as they were.
            orb_class = ue.load_class(None, ORB_CLASS)
            for orb in GAME.get_all_actors_of_class(world, orb_class):
                orb.get_editor_property('OrbMesh').set_collision_response_to_channel(
                    ue.CollisionChannel.ECC_PAWN, ue.CollisionResponseType.ECR_IGNORE)
        delta = min(delta, .1)
        movement = pawn.get_movement_component()

        # Speed builds up while the player keeps walking and drops back when they stop.
        velocity = pawn.get_velocity()
        if math.hypot(velocity.x, velocity.y) > 20.:
            self.moving += delta
        else:
            self.moving = max(0., self.moving - 4. * delta)
        movement.max_speed = WALK_SPEED + (RUN_SPEED - WALK_SPEED) * _smooth(self.moving / RAMP_SECONDS)

        pc = GAME.get_player_controller(world, 0)
        space = bool(pc and pc.is_input_key_down(SPACE))
        if space and not self.space_was_down and self.offset <= 0.:
            self.velocity = JUMP_SPEED
        self.space_was_down = space

        location = pawn.get_actor_location()
        if self.last_z is not None and abs(location.z - self.last_z) > 60.:
            # Teleported to the other floor: start again from where we landed.
            self.applied = self.lift = self.lift_v = self.offset = self.velocity = 0.
        base = location.z - self.applied
        if self.offset > 0. or self.velocity > 0.:
            self.velocity -= GRAVITY * delta
            self.offset = max(0., self.offset + self.velocity * delta)
            if self.offset <= 0.:
                self.velocity = 0.
        # Low walls: a quick springy step up (slight overshoot, the "bump" of stepping on),
        # a softer drop back down.
        self.lift_target = self.zones.step_height(location.x, location.y, base) if self.zones else 0.
        up = self.lift_target > self.lift
        omega, zeta = (17., .5) if up else (12., .8)
        n = max(1, int(delta * 240.))
        for _ in range(n):
            h = delta / n
            self.lift_v += (omega * omega * (self.lift_target - self.lift) - 2. * zeta * omega * self.lift_v) * h
            self.lift += self.lift_v * h
        if abs(self.lift - self.lift_target) < .05 and abs(self.lift_v) < 1.:
            self.lift, self.lift_v = self.lift_target, 0.
        total = self.lift + self.offset
        if abs(total - self.applied) > .001:
            pawn.set_actor_location(ue.Vector(location.x, location.y, base + total), False, True)
            self.applied = total
        self.last_z = base + total


old = getattr(builtins, '_memory_orbs_motion_handle', None)
if old is not None:
    ue.unregister_slate_post_tick_callback(old)
motion = Motion()
builtins._memory_orbs_motion = motion
builtins._memory_orbs_motion_handle = ue.register_slate_post_tick_callback(motion.tick)
