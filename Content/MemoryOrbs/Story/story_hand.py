"""A first-person right hand holding the ending ticket, built from the UE mannequin.

Only the right forearm and hand are shown: every other bone is collapsed to a point behind
the shoulder. The arm is placed with two-bone IK in the owner's body space (X forward,
Y right, Z up, origin at the eye) so it moves like an arm attached to the body when the
head turns or looks down.
"""
import math
import unreal as ue

MESH = '/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple'
SKIN = ue.LinearColor(0.70, 0.43, 0.32, 1.)

# ===== 可自行調整（改完見檔尾說明套用）=====================================
# 機票、車票各一組，互不影響。每一項的意思：
#   WRIST_UP  手舉起時手腕的位置，cm，以眼睛為原點：(前, 右, 上)。上為負＝在眼睛下方。
#   PALM_UP   舉起時掌心朝向 (前, 右, 上)：(-0.35,-0.3,1) 掌心朝上、略朝眼睛。
#   ARM_ROLL  前臂沿自身軸旋轉（度），舉起時生效。
#   GRIP      手指彎曲程度：0 = 放鬆，1 = 握緊。
#   OUT       票往食指外側推出（cm，越大被手指蓋住越少）
#   ALONG     票沿手指方向移動（cm，正＝往指尖）
#   LIFT      票離開掌心的距離（cm，正＝浮出掌心）
#   TURN      Z：在票面平面內旋轉（度），像轉方向盤
#   TILT_X    X：沿票長邊翻轉（度），像翻書頁
#   TILT_Y    Y：沿票短邊翻轉（度），讓票頭朝前倒或朝後仰
#   SPIN      最後繞票面法線轉（度）；直式的台鐵車票用 90 立起來
#   SHIFT     最後沿票面平移（cm）：(沿長邊, 沿短邊, 垂直票面)
#   PINCH     捏進手裡的深度（cm）
TICKETS = {
    'SM_Ticket_Plane': dict(   # 日本機票（登機證）
        WRIST_UP=(28., 15., -28.), PALM_UP=(-0.35, -0.3, 1.), ARM_ROLL=60., GRIP=.75,
        OUT=-6., ALONG=-8., LIFT=9.,
        TURN=30., TILT_X=20., TILT_Y=50., SPIN=0.,
        SHIFT=(-5., 5., -3.), PINCH=1.),
    'SM_Ticket_Train': dict(   # 多良車票（直式）
        WRIST_UP=(28., 15., -28.), PALM_UP=(-0.35, -0.3, 1.), ARM_ROLL=60., GRIP=.75,
        OUT=0., ALONG=0., LIFT=0.,
        TURN=30., TILT_X=20., TILT_Y=50., SPIN=90.,
        SHIFT=(-6.5, 0., 0.), PINCH=1.),
}
# =============================================================================

SHOULDER = (-6., 19., -24.)
WRIST_DOWN = (6., 24., -78.)       # hanging at the side, out of view
POLE = (0.1, 0.75, -1.)             # elbow points out and down
PALM_DOWN = (0., -1., 0.)           # palm towards the thigh
GRIP_ANIM = '/Game/Characters/Mannequins/Anims/Rifle/AIM/MM_Rifle_Idle_ADS_AO_CC'
KNUCKLE_HALF = 3.5  # cm from the knuckle centre to the index side
# Real sizes (cm, long side x short side): Taiwan Railway ticket 8.5 x 5.4, IATA ATB boarding
# pass 20.32 x 8.25. The meshes are older, generic sizes; the component is scaled to these.
TICKET_SIZE = {'SM_Ticket_Train': (8.5, 5.4), 'SM_Ticket_Plane': (20.32, 8.25)}


# --- small vector / quaternion helpers (tuples, w last) -----------------------------
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def length(a): return math.sqrt(dot(a, a))
def norm(a):
    n = length(a)
    return mul(a, 1. / n) if n > 1e-9 else (0., 0., 0.)
def lerp(a, b, t): return add(a, mul(sub(b, a), t))


def q_axis(axis, deg):
    axis = norm(axis)
    h = math.radians(deg) / 2.
    s = math.sin(h)
    return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(h))


def q_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def q_rot(q, v):
    u = q[:3]
    w = q[3]
    t = mul(cross(u, v), 2.)
    return add(add(v, mul(t, w)), cross(u, t))


def q_between(a, b):
    a, b = norm(a), norm(b)
    c = dot(a, b)
    if c < -0.9999:
        axis = cross(a, (1., 0., 0.))
        if length(axis) < 1e-3:
            axis = cross(a, (0., 1., 0.))
        return q_axis(axis, 180.)
    v = cross(a, b)
    q = (v[0], v[1], v[2], 1. + c)
    n = math.sqrt(sum(x * x for x in q))
    return tuple(x / n for x in q)


def q_slerp(a, b, t):
    d = sum(x * y for x, y in zip(a, b))
    if d < 0.:
        b, d = tuple(-x for x in b), -d
    if d > .9995:
        q = tuple(x + (y - x) * t for x, y in zip(a, b))
    else:
        th = math.acos(d)
        s0, s1 = math.sin((1. - t) * th), math.sin(t * th)
        q = tuple((x * s0 + y * s1) for x, y in zip(a, b))
    n = math.sqrt(sum(x * x for x in q))
    return tuple(x / n for x in q)


def signed_angle(a, b, axis):
    return math.degrees(math.atan2(dot(cross(a, b), norm(axis)), dot(a, b)))


def flat(v, axis):
    axis = norm(axis)
    return norm(sub(v, mul(axis, dot(v, axis))))


def ease(t):
    t = min(1., max(0., t))
    return t * t * t * (10. - 15. * t + 6. * t * t)


# --- the hand -----------------------------------------------------------------------
class Hand:
    def __init__(self, owner, ticket_mesh, ticket_material=None):
        self.owner = owner
        self.cfg = TICKETS.get(ticket_mesh.get_name(), TICKETS['SM_Ticket_Plane'])
        self.mesh = owner.call_method('AddComponentByClass', (
            ue.PoseableMeshComponent.static_class(), False, ue.Transform(), False))
        # set_editor_property re-registers the component and drops the mesh: use setters only.
        self.mesh.set_skinned_asset_and_update(ue.load_asset(MESH))
        self.mesh.set_cast_shadow(False)
        self.mesh.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        self.mesh.set_bounds_scale(20.)
        if not self.mesh.get_num_bones():
            raise RuntimeError('story_hand: mannequin did not load')
        skin = ue.load_asset('/Engine/BasicShapes/BasicShapeMaterial')
        for i in range(self.mesh.get_num_materials()):
            mid = self.mesh.create_dynamic_material_instance(i, skin)
            mid.set_vector_parameter_value('Color', SKIN)
            mid.set_scalar_parameter_value('Roughness', .62)
        names = [str(self.mesh.get_bone_name(i)) for i in range(self.mesh.get_num_bones())]
        self.parent = {n: str(self.mesh.get_parent_bone(n)) for n in names}
        self.ref = {}
        for n in names:
            t = self.mesh.get_bone_transform_by_name(n, ue.BoneSpaces.COMPONENT_SPACE)
            q = t.rotation
            self.ref[n] = ((t.translation.x, t.translation.y, t.translation.z), (q.x, q.y, q.z, q.w))
        self.children = {n: [c for c in names if self.parent[c] == n] for n in names}
        self.upper = self.subtree('upperarm_r')
        self.fore = self.subtree('lowerarm_r')
        self.upper_only = [n for n in self.upper if n not in self.fore]
        self.order = names  # skeleton order is parent-first
        self.prepare_reference()
        self.ticket = owner.call_method('AddComponentByClass', (
            ue.StaticMeshComponent.static_class(), False, ue.Transform(), False))
        self.ticket.set_static_mesh(ticket_mesh)
        if ticket_material:
            self.ticket.set_material(0, ticket_material)
        self.ticket.set_cast_shadow(False)
        self.ticket.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        self.ticket.attach_to_component(self.mesh, 'hand_r', ue.AttachmentRule.KEEP_RELATIVE,
                                        ue.AttachmentRule.KEEP_RELATIVE, ue.AttachmentRule.KEEP_RELATIVE, False)
        self.place_ticket()
        self.set_pose(0.)

    def subtree(self, root):
        out, stack = [], [root]
        while stack:
            n = stack.pop()
            out.append(n)
            stack.extend(self.children[n])
        return out

    def pos(self, n): return self.ref[n][0]

    def prepare_reference(self):
        """Finger joints come from the rifle grip animation (a closed hand); the index finger
        borrows the middle finger's bend so it wraps the ticket instead of resting on a trigger."""
        opt = ue.AnimPoseEvaluationOptions()
        grip = ue.AnimPoseExtensions.get_anim_pose_at_time(ue.load_asset(GRIP_ANIM), 0., opt)
        self.local = {}
        for n in self.subtree('hand_r'):
            if n == 'hand_r':
                continue
            src = n.replace('index_0', 'middle_0') if n in ('index_01_r', 'index_02_r', 'index_03_r') else n
            t = ue.AnimPoseExtensions.get_bone_pose(grip, n, ue.AnimPoseSpaces.LOCAL)
            r = ue.AnimPoseExtensions.get_bone_pose(grip, src, ue.AnimPoseSpaces.LOCAL).rotation
            ref = ue.AnimPoseExtensions.get_ref_bone_pose(grip, n, ue.AnimPoseSpaces.LOCAL).rotation
            q = q_slerp((ref.x, ref.y, ref.z, ref.w), (r.x, r.y, r.z, r.w), self.cfg['GRIP'])
            self.local[n] = ((t.translation.x, t.translation.y, t.translation.z), q)
        self.hand_tree = [n for n in self.order if n in self.local]
        # The same chain in the hand's own frame, for the palm axes and the ticket.
        rel = self.fingers(((0., 0., 0.), (0., 0., 0., 1.)))
        hp, hq = self.ref['hand_r']
        inv = (-hq[0], -hq[1], -hq[2], hq[3])
        ref_local = lambda n: q_rot(inv, sub(self.pos(n), hp))
        f = norm(sub(ref_local('middle_01_r'), ref_local('middle_metacarpal_r')))
        side = norm(sub(ref_local('index_01_r'), ref_local('pinky_01_r')))
        palm = norm(cross(f, side))
        self.palm_local = palm
        # Palm direction in component space, used to turn the forearm.
        self.palm_ref = q_rot(hq, palm)
        knuckles = [rel[n][0] for n in ('index_01_r', 'middle_01_r', 'ring_01_r', 'pinky_01_r')]
        center = mul(add(add(knuckles[0], knuckles[1]), add(knuckles[2], knuckles[3])), .25)
        center = lerp((0., 0., 0.), center, .7)
        self.ticket_local = (add(center, mul(palm, 2.4)), side, palm)

    def fingers(self, hand):
        out = {'hand_r': hand}
        for n in self.hand_tree:
            pp, pq = out[self.parent[n]]
            lp, lq = self.local[n]
            out[n] = (add(pp, q_rot(pq, lp)), q_mul(pq, lq))
        return out

    def place_ticket(self):
        """Pinch one end of the ticket in the hand, its face out of the palm; the rest runs
        out past the index knuckle so the printing stays in view."""
        c = self.cfg
        center, x_axis, z_axis = self.ticket_local
        grip = center
        box = self.ticket.static_mesh.get_bounding_box()
        size = TICKET_SIZE.get(self.ticket.static_mesh.get_name())
        if size:
            self.ticket.set_relative_scale3d(ue.Vector(size[0] / (box.max.x - box.min.x),
                                                       size[1] / (box.max.y - box.min.y), 1.))
            half = size[0] / 2.
        else:
            half = (box.max.x - box.min.x) / 2.
        y_axis = cross(z_axis, x_axis)
        # Offsets in the hand's own frame (OUT, ALONG, LIFT), before the ticket is turned.
        hand_offset = add(add(mul(x_axis, c['OUT']), mul(y_axis, c['ALONG'])), mul(z_axis, c['LIFT']))
        center = add(add(center, mul(x_axis, KNUCKLE_HALF + half - c['PINCH'])), hand_offset)
        # Rotate about the ticket's own axes: Z (face normal), then X (long side), then Y.
        for axis_name, deg in (('z', c['TURN']), ('x', c['TILT_X']), ('y', c['TILT_Y'])):
            axis = {'x': x_axis, 'y': y_axis, 'z': z_axis}[axis_name]
            q = q_axis(axis, deg)
            x_axis, y_axis, z_axis = q_rot(q, x_axis), q_rot(q, y_axis), q_rot(q, z_axis)
        spin = c['SPIN']
        if spin:
            # Stand the ticket up out of the fist: its bottom edge goes into the grip, PINCH cm deep.
            q = q_axis(z_axis, spin)
            x_axis, y_axis = q_rot(q, x_axis), q_rot(q, y_axis)
            # The ticket's top (texture u = 0) is its -X end, so the +X end goes into the fist.
            center = add(sub(grip, mul(x_axis, half - c['PINCH'])), hand_offset)
        shift = c['SHIFT']
        center = add(add(add(center, mul(x_axis, shift[0])), mul(y_axis, shift[1])), mul(z_axis, shift[2]))
        rot = ue.MathLibrary.make_rot_from_xy(ue.Vector(*x_axis), ue.Vector(*y_axis))
        self.ticket.set_relative_location_and_rotation(ue.Vector(*center), rot, False, False)

    def set_pose(self, raise_t, sway=(0., 0., 0.)):
        """raise_t 0 = hand at the side, 1 = held up in front. sway adds a small offset (cm)."""
        e = ease(raise_t)
        # Lift along an arc: forward first, then up.
        wrist = lerp(WRIST_DOWN, self.cfg['WRIST_UP'], e)
        wrist = add(wrist, (0., 0., -10. * math.sin(math.pi * e) * (1. - e)))
        wrist = add(wrist, sway)
        palm_goal = norm(lerp(norm(PALM_DOWN), norm(self.cfg['PALM_UP']), ease(min(1., raise_t * 1.15))))
        s = SHOULDER
        s_ref = self.pos('upperarm_r')
        e_ref = self.pos('lowerarm_r')
        w_ref = self.pos('hand_r')
        a = length(sub(e_ref, s_ref))
        b = length(sub(w_ref, e_ref))
        to_w = sub(wrist, s)
        d = min(length(to_w), a + b - .5)
        u = norm(to_w)
        wrist = add(s, mul(u, d))
        v = flat(POLE, u)
        cos_a = (a * a + d * d - b * b) / (2. * a * d)
        sin_a = math.sqrt(max(0., 1. - cos_a * cos_a))
        elbow = add(s, add(mul(u, a * cos_a), mul(v, a * sin_a)))

        dq_up = q_between(sub(e_ref, s_ref), sub(elbow, s))
        fore_dir = sub(wrist, elbow)
        dq_fore = q_between(sub(w_ref, e_ref), fore_dir)
        palm_now = q_rot(dq_fore, self.palm_ref)
        twist = signed_angle(flat(palm_now, fore_dir), flat(palm_goal, fore_dir), fore_dir)
        twist += self.cfg['ARM_ROLL'] * e
        dq_fore = q_mul(q_axis(fore_dir, twist), dq_fore)

        poses = {}
        for n in self.upper_only:
            p, r = self.ref[n]
            poses[n] = (add(s, q_rot(dq_up, sub(p, s_ref))), q_mul(dq_up, r), 1.)
        for n in self.fore:
            if n in self.local:
                continue
            p, r = self.ref[n]
            poses[n] = (add(elbow, q_rot(dq_fore, sub(p, e_ref))), q_mul(dq_fore, r), 1.)
        for n, (p, r) in self.fingers(poses['hand_r'][:2]).items():
            if n != 'hand_r':
                poses[n] = (p, r, 1.)
        hidden = add(s, (-12., 4., 2.))
        space = ue.BoneSpaces.COMPONENT_SPACE
        for n in self.order:
            if n in poses:
                p, r, k = poses[n]
                t = ue.Transform(location=ue.Vector(*p), rotation=ue.Quat(*r).rotator(), scale=ue.Vector(k, k, k))
            else:
                t = ue.Transform(location=ue.Vector(*hidden), rotation=ue.Rotator(), scale=ue.Vector(.001, .001, .001))
            self.mesh.set_bone_transform_by_name(n, t, space)

    def place(self, eye, yaw):
        """Put the body frame at the eye, facing yaw (degrees)."""
        self.mesh.set_world_location_and_rotation(eye, ue.Rotator(roll=0., pitch=0., yaw=yaw), False, True)

    def set_visible(self, visible):
        self.mesh.set_visibility(visible, True)

    def destroy(self):
        self.ticket.destroy_component(self.ticket)
        self.mesh.destroy_component(self.mesh)


# 套用方式（在 UE 的 Output Log 切到 Python 輸入）：
#   1. 播放中先叫出結尾並停在舉手畫面：
#        import builtins; builtins._memory_orbs_story.debug_ending('plane', hold=10.5)
#      （'train' 換成多良車票；改 TICKETS 裡對應那一組）
#   2. 改完這個檔案並存檔後，只重建手：
#        builtins._memory_orbs_story.debug_hand()
#   3. 滿意後不用再做什麼，下次播放就會用新數值。
