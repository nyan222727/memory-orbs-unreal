"""Editor-only interaction for Play In Editor on L_Orbs."""

import math
from dataclasses import dataclass

import unreal as ue


@dataclass(frozen=True)
class Memory:
    fragment: str
    story: str
    sky: tuple
    light: tuple
    brightness: float


MEMORIES = {
    'Rain': Memory('雨停了，屋簷下還有兩個人。', '雨停了，我們卻又聊了一個鐘頭。',
                   (0.07, 0.34, 0.69), (0.38, 0.63, 1.0), 1.4),
    'Dawn': Memory('天快亮了，桌上還攤著沒畫完的圖。', '有人說「走吧，吃早餐。」那是我們第一次一起看日出。',
                   (1.35, 0.51, 0.22), (1.0, 0.71, 0.41), 5.0),
}
NEUTRAL = (0.27, 0.34, 0.44)
PREVIEW_RADIUS = 235


def key(name):
    result = ue.Key()
    result.set_editor_property('key_name', name)
    return result


SELECT = key('E')
RESET = key('R')


class Playground:
    def __init__(self, world, pawn):
        self.world = world
        self.pawn = pawn
        self.controller = ue.GameplayStatics.get_player_controller(world, 0)
        movement = pawn.get_movement_component()
        movement.set_plane_constraint_normal(ue.Vector(0, 0, 1))
        movement.set_plane_constraint_origin(pawn.get_actor_location())
        movement.set_plane_constraint_enabled(True)
        movement.set_editor_property('max_speed', 300.0)
        actors = {str(tag): actor for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.Actor)
                  for tag in actor.tags}
        self.balls = {name: actors[name] for name in MEMORIES}
        self.origins = {name: ball.get_actor_location() for name, ball in self.balls.items()}
        self.sun = actors['Sun'].get_component_by_class(ue.DirectionalLightComponent)
        sky_mesh = actors['Sky'].get_component_by_class(ue.StaticMeshComponent)
        self.sky = sky_mesh.create_dynamic_material_instance(0)
        self.selected = None
        self.near = None
        self.next_hint = 0

    def update_scene(self):
        memory = MEMORIES.get(self.selected)
        tint = memory.sky if memory else NEUTRAL
        self.sky.set_vector_parameter_value('SkyTint', ue.LinearColor(*tint, 1))
        self.sun.set_light_color(ue.LinearColor(*(memory.light if memory else (0.86, 0.91, 1.0)), 1))
        self.sun.set_intensity(memory.brightness if memory else 2.6)
        for name, ball in self.balls.items():
            ball.set_actor_hidden_in_game(bool(self.selected and name != self.selected))

    def step(self):
        t = ue.SystemLibrary.get_game_time_in_seconds(self.world)
        player = self.pawn.get_actor_location()
        near = None
        for i, (name, ball) in enumerate(self.balls.items()):
            p = self.origins[name]
            if math.hypot(p.x - player.x, p.y - player.y) < PREVIEW_RADIUS:
                near = name
            ball.set_actor_location(p + ue.Vector(0, 0, 5 * math.sin(1.6 * t + i)), False, True)

        before = self.selected
        if self.controller.is_input_key_down(RESET):
            self.selected = None
        elif not self.selected and near and self.controller.was_input_key_just_pressed(SELECT):
            self.selected = near
        if before != self.selected:
            self.update_scene()
        if near != self.near or before != self.selected or t >= self.next_hint:
            self.near = near
            self.next_hint = t + 0.35
            for name, ball in self.balls.items():
                size = 1.15 if name == (self.selected or near) else 0.9
                ball.set_actor_scale3d(ue.Vector(size, size, size))
            if self.selected:
                hint = MEMORIES[self.selected].story + '    [R] 重新選擇'
            elif near:
                hint = MEMORIES[near].fragment + '    [E] 留下這段記憶'
            else:
                hint = '[WASD] 走近一顆記憶球    [滑鼠] 環顧四周'
            ue.SystemLibrary.print_string(self.world, hint, True, False, ue.LinearColor(1, 1, 1, 1), 0.6, 'OrbHint')


_session = None


def on_tick(_delta):
    global _session
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_game_world()
    if not world:
        _session = None
        return
    if not _session or world != _session.world:
        if ue.GameplayStatics.get_current_level_name(world) != 'L_Orbs':
            return
        pawn = ue.GameplayStatics.get_player_pawn(world, 0)
        if not pawn:
            return
        _session = Playground(world, pawn)
    _session.step()
