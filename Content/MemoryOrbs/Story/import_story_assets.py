"""Import the story overlays and sounds into /Game/MemoryOrbs/Story and build M_StoryOverlay.

Run inside UE after build_story_assets.py (Tools > Execute Python Script, or runpy).
Safe to run again: files are re-imported in place and the material is rebuilt.
"""
from pathlib import Path
import shutil
import unreal as ue

HERE = Path(__file__).parent
SOURCES = HERE / 'Sources'
DEST = '/Game/MemoryOrbs/Story'
# Import from a neutral folder: textures keep the source path inside the .uasset,
# and the repo is public, so no user name should end up there.
NEUTRAL = Path('C:/Users/Public/MemoryOrbsSrc/Story')
L = ue.MaterialEditingLibrary

COMBINE = r'''
float r1 = saturate(Reveal / max(F1, 1e-3));
float r2 = saturate((Reveal - F1) / max(1.0 - F1, 1e-3));
float x1 = lerp(L1.x, L1.y, r1);
float x2 = lerp(L2.x, L2.y, r2);
float m = UV.y < L1.z ? 1.0 - smoothstep(x1 - 0.006, x1 + 0.006, UV.x)
        : (L2.y > 0.0 ? 1.0 - smoothstep(x2 - 0.006, x2 + 0.006, UV.x) : 0.0);
float ta = Text.a * m;
float a = Box.a + ta * (1.0 - Box.a);
float3 rgb = (Box.rgb * Box.a * (1.0 - ta) + Text.rgb * ta) / max(a, 1e-4);
// Exposure cancels auto exposure: text keeps its brightness after the white door.
return float4(rgb * Tint * Exposure, a * Opacity);
'''


def import_files():
    tasks = []
    for path in sorted(SOURCES.iterdir()):
        if path.suffix not in ('.png', '.wav'):
            continue
        NEUTRAL.mkdir(parents=True, exist_ok=True)
        neutral = NEUTRAL / path.name
        shutil.copy2(path, neutral)
        task = ue.AssetImportTask()
        task.set_editor_property('filename', str(neutral))
        task.set_editor_property('destination_path', DEST + ('/Textures' if path.suffix == '.png' else '/Sounds'))
        task.set_editor_property('replace_existing', True)
        task.set_editor_property('automated', True)
        task.set_editor_property('save', False)
        tasks.append(task)
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    for task in tasks:
        for obj_path in task.get_editor_property('imported_object_paths'):
            asset = ue.load_asset(obj_path)
            if isinstance(asset, ue.Texture2D):
                asset.set_editor_property('compression_settings', ue.TextureCompressionSettings.TC_EDITOR_ICON)
                asset.set_editor_property('mip_gen_settings', ue.TextureMipGenSettings.TMGS_NO_MIPMAPS)
                asset.set_editor_property('lod_group', ue.TextureGroup.TEXTUREGROUP_UI)
                asset.set_editor_property('srgb', True)
            ue.EditorAssetLibrary.save_loaded_asset(asset)
    return len(tasks)


def build_material():
    path = DEST + '/M_StoryOverlay'
    if ue.EditorAssetLibrary.does_asset_exist(path):
        ue.EditorAssetLibrary.delete_asset(path)
    m = ue.AssetToolsHelpers.get_asset_tools().create_asset('M_StoryOverlay', DEST, ue.Material, ue.MaterialFactoryNew())
    m.set_editor_property('blend_mode', ue.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property('shading_model', ue.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property('two_sided', True)
    m.set_editor_property('disable_depth_test', True)
    m.set_editor_property('translucency_pass', ue.MaterialTranslucencyPass.MTP_AFTER_MOTION_BLUR)
    m.set_editor_property('used_with_static_lighting', False)

    def tex(name, x, y, default):
        node = L.create_material_expression(m, ue.MaterialExpressionTextureSampleParameter2D, x, y)
        node.set_editor_property('parameter_name', name)
        node.set_editor_property('texture', ue.load_asset(f'{DEST}/Textures/{default}'))
        node.set_editor_property('sampler_type', ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
        return node

    def scalar(name, value, x, y):
        node = L.create_material_expression(m, ue.MaterialExpressionScalarParameter, x, y)
        node.set_editor_property('parameter_name', name)
        node.set_editor_property('default_value', value)
        return node

    def vector(name, value, x, y):
        node = L.create_material_expression(m, ue.MaterialExpressionVectorParameter, x, y)
        node.set_editor_property('parameter_name', name)
        node.set_editor_property('default_value', ue.LinearColor(*value))
        return node

    uv = L.create_material_expression(m, ue.MaterialExpressionTextureCoordinate, -900, -200)
    box = tex('Box', -700, -300, 'T_SubBox')
    text = tex('Text', -700, 0, 'T_Clear')
    L.connect_material_expressions(uv, '', box, 'UVs')
    L.connect_material_expressions(uv, '', text, 'UVs')
    inputs = {
        'Box': box, 'Text': text, 'UV': uv,
        'Reveal': scalar('Reveal', 1., -700, 300),
        'F1': scalar('F1', 1., -700, 380),
        'L1': vector('L1', (0., 1., 1., 1.), -700, 460),
        'L2': vector('L2', (0., 0., 0., 1.), -700, 600),
        'Opacity': scalar('Opacity', 1., -700, 740),
        'Tint': vector('Tint', (1., 1., 1., 1.), -700, 820),
        'Exposure': L.create_material_expression(m, ue.MaterialExpressionEyeAdaptationInverse, -700, 960),
    }
    custom = L.create_material_expression(m, ue.MaterialExpressionCustom, -300, 0)
    custom.set_editor_property('code', COMBINE)
    custom.set_editor_property('description', 'StoryOverlay')
    custom.set_editor_property('output_type', ue.CustomMaterialOutputType.CMOT_FLOAT4)
    pins = []
    for name in inputs:
        pin = ue.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    custom.set_editor_property('inputs', pins)
    for name, node in inputs.items():
        out = 'RGBA' if name in ('Box', 'Text') else ''
        if not L.connect_material_expressions(node, out, custom, name):
            raise RuntimeError(f'could not connect {name}')
    rgb = L.create_material_expression(m, ue.MaterialExpressionComponentMask, -100, -50)
    for c, on in zip('rgba', (True, True, True, False)):
        rgb.set_editor_property(c, on)
    alpha = L.create_material_expression(m, ue.MaterialExpressionComponentMask, -100, 80)
    for c, on in zip('rgba', (False, False, False, True)):
        alpha.set_editor_property(c, on)
    L.connect_material_expressions(custom, '', rgb, '')
    L.connect_material_expressions(custom, '', alpha, '')
    L.connect_material_property(rgb, '', ue.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(alpha, '', ue.MaterialProperty.MP_OPACITY)
    L.recompile_material(m)
    ue.EditorAssetLibrary.save_loaded_asset(m)


def build_door_material():
    """Stand-in for MI_Door_White (M_FlatColor, unlit, Color * Glow) used while the white door
    fades in. The door is Nanite, so this is masked with temporal dither rather than translucent."""
    path = DEST + '/M_StoryDoor'
    if ue.EditorAssetLibrary.does_asset_exist(path):
        ue.EditorAssetLibrary.delete_asset(path)
    m = ue.AssetToolsHelpers.get_asset_tools().create_asset('M_StoryDoor', DEST, ue.Material, ue.MaterialFactoryNew())
    m.set_editor_property('blend_mode', ue.BlendMode.BLEND_MASKED)
    m.set_editor_property('shading_model', ue.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property('two_sided', True)
    m.set_editor_property('used_with_nanite', True)
    color = L.create_material_expression(m, ue.MaterialExpressionVectorParameter, -600, 0)
    color.set_editor_property('parameter_name', 'Color')
    color.set_editor_property('default_value', ue.LinearColor(1., 1., 1., 1.))
    glow = L.create_material_expression(m, ue.MaterialExpressionScalarParameter, -600, 200)
    glow.set_editor_property('parameter_name', 'Glow')
    glow.set_editor_property('default_value', 1.6)
    opacity = L.create_material_expression(m, ue.MaterialExpressionScalarParameter, -600, 350)
    opacity.set_editor_property('parameter_name', 'Opacity')
    opacity.set_editor_property('default_value', 0.)
    mult = L.create_material_expression(m, ue.MaterialExpressionMultiply, -300, 50)
    L.connect_material_expressions(color, '', mult, 'A')
    L.connect_material_expressions(glow, '', mult, 'B')
    L.connect_material_property(mult, '', ue.MaterialProperty.MP_EMISSIVE_COLOR)
    dither = L.create_material_expression(m, ue.MaterialExpressionMaterialFunctionCall, -300, 350)
    dither.set_material_function(ue.load_asset('/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA'))
    if not L.connect_material_expressions(opacity, '', dither, 'Alpha Threshold'):
        raise RuntimeError('DitherTemporalAA pin')
    L.connect_material_property(dither, 'Result', ue.MaterialProperty.MP_OPACITY_MASK)
    L.recompile_material(m)
    ue.EditorAssetLibrary.save_loaded_asset(m)


if __name__ != 'story_import_lib':  # runpy with this name only loads the functions
    count = import_files()
    build_material()
    build_door_material()
    ue.log(f'import_story_assets: {count} files imported, M_StoryOverlay built')
