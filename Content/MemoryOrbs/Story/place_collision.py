"""Place the invisible blockers and ground zones generated from the 3DGS scans.

Run in the editor (not in play):
    runpy.run_path('.../Story/place_collision.py', run_name='__main__')
Reads Sources/collision_shapes.json (made by _claude工作區/碰撞規劃/腳本/shapes2.py) and replaces
every actor tagged MO_Collision in the open level. Kinds and tags:
    block  MO_Block  blocks the player only (red in the editor)
    step   MO_Step   low wall the player steps onto (cyan); player_motion.py lifts the player
    bush   MO_Bush   bushes the player walks through with a rustle (green)
    grass  MO_Grass  grass: thicker footsteps (dark green)
All are hidden in game and drawn translucent in the editor, under the 碰撞阻擋 folder, so they
can be moved, scaled or deleted by hand afterwards (re-running this script overwrites that).
"""
import json
import math
from pathlib import Path
import unreal as ue

HERE = Path(__file__).resolve().parent
STORY = '/Game/MemoryOrbs/Story'
L = ue.MaterialEditingLibrary
COLORS = {'block': (1., .1, .1), 'step': (0., .8, 1.), 'bush': (0., .9, 0.), 'grass': (.1, .45, .1)}
NAMES = {'block': '阻擋', 'step': '矮牆', 'bush': '樹叢', 'grass': '草地'}
TAGS = {'block': 'MO_Block', 'step': 'MO_Step', 'bush': 'MO_Bush', 'grass': 'MO_Grass'}


def collider_material():
    path = STORY + '/M_Collider'
    m = ue.load_asset(path)
    if not m:
        tools = ue.AssetToolsHelpers.get_asset_tools()
        m = tools.create_asset('M_Collider', STORY, ue.Material, ue.MaterialFactoryNew())
        m.set_editor_property('blend_mode', ue.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property('shading_model', ue.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property('two_sided', True)
        color = L.create_material_expression(m, ue.MaterialExpressionVectorParameter, -400, 0)
        color.set_editor_property('parameter_name', 'Color')
        opacity = L.create_material_expression(m, ue.MaterialExpressionScalarParameter, -400, 200)
        opacity.set_editor_property('parameter_name', 'Opacity')
        opacity.set_editor_property('default_value', .3)
        L.connect_material_property(color, '', ue.MaterialProperty.MP_EMISSIVE_COLOR)
        L.connect_material_property(opacity, '', ue.MaterialProperty.MP_OPACITY)
        L.recompile_material(m)
        ue.EditorAssetLibrary.save_loaded_asset(m)
    out = {}
    for kind, rgb in COLORS.items():
        name = 'MI_Collider_' + kind.capitalize()
        mi = ue.load_asset(f'{STORY}/{name}')
        if not mi:
            mi = ue.AssetToolsHelpers.get_asset_tools().create_asset(
                name, STORY, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
            mi.set_editor_property('parent', m)
            L.set_material_instance_vector_parameter_value(mi, 'Color', ue.LinearColor(*rgb, 1.))
            L.update_material_instance(mi)
            ue.EditorAssetLibrary.save_loaded_asset(mi)
        out[kind] = mi
    return out


def place():
    es = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    for a in es.get_all_level_actors():
        if a.actor_has_tag('MO_Collision'):
            es.destroy_actor(a)
    mats = collider_material()
    cube = ue.load_asset('/Engine/BasicShapes/Cube')
    cyl = ue.load_asset('/Engine/BasicShapes/Cylinder')
    shapes = json.loads((HERE / 'Sources' / 'collision_shapes.json').read_text(encoding='utf-8'))
    count = 0
    for floor, items in shapes.items():
        numbers = {}
        for s in items:
            kind = s['kind']
            numbers[kind] = numbers.get(kind, 0) + 1
            z = (s['z0'] + s['z1']) / 2.
            h = s['z1'] - s['z0']
            if s['shape'] == 'box':
                mesh, scale, yaw = cube, ue.Vector(s['sx'] / 100., s['sy'] / 100., h / 100.), s.get('yaw', 0.)
            else:
                mesh, scale, yaw = cyl, ue.Vector(s['r'] / 50., s['r'] / 50., h / 100.), 0.
            actor = es.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(s['x'], s['y'], z),
                                              ue.Rotator(roll=0., pitch=0., yaw=yaw))
            actor.set_actor_scale3d(scale)
            actor.set_actor_label('%s_%s_%03d' % (NAMES[kind], floor, numbers[kind]))
            actor.set_folder_path('碰撞阻擋/%s/%s' % (floor, NAMES[kind]))
            actor.tags = ['MO_Collision', TAGS[kind]]
            actor.set_actor_hidden_in_game(True)
            smc = actor.static_mesh_component
            smc.set_static_mesh(mesh)
            smc.set_material(0, mats[kind])
            smc.set_editor_property('cast_shadow', False)
            if kind == 'block':
                # Only the player: orbs, traces and the camera are not affected.
                smc.set_collision_profile_name('Custom')
                smc.set_collision_enabled(ue.CollisionEnabled.QUERY_ONLY)
                smc.set_collision_response_to_all_channels(ue.CollisionResponseType.ECR_IGNORE)
                smc.set_collision_response_to_channel(ue.CollisionChannel.ECC_PAWN, ue.CollisionResponseType.ECR_BLOCK)
            else:
                smc.set_collision_profile_name('NoCollision')
                smc.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            count += 1
    ue.get_editor_subsystem(ue.LevelEditorSubsystem).save_current_level()
    return count


if __name__ == '__main__':
    ue.log('CHECK collision placed %d' % place())
