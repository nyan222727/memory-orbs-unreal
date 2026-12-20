"""Create the editor study's X01 post process in UE 5.6."""
import unreal as ue

EDIT = ue.MaterialEditingLibrary
FOLDER = '/Game/MemoryOrbs/haohao/Materials'
NAME = 'M_Landmine_Void'
CODE = """
// Only the story door writes custom depth during the blackout.
float3 bg = Scene.rgb;
if (Blackout > .5) {
    bg = 0;
    float z = DoorDepth.r;
    if (z > 0 && z < 20000) {
        // Project the trim onto the actual story door, including when viewed obliquely.
        float2 ndc = GetViewportUV(Parameters) * float2(2,-2) + float2(-1,1);
        float3 world = mul(float4(ndc*z,z,1),PrimaryView.ScreenToTranslatedWorld).xyz
                     - DFDemote(PrimaryView.PreViewTranslation);
        float3 p = world - DoorOrigin.rgb;
        float x = dot(p, DoorAxis.rgb);
        float h = p.z;
        float border = min(60-abs(x), 225-h);
        float aa = max(.65,z/View.ViewSizeAndInvSize.x);
        float trim = 1-smoothstep(4-aa,4+aa,border);
        float seam = 1-smoothstep(.9,1.+aa,abs(border-6.));
        float light = saturate(h/225.);
        bg = lerp(float3(.46,.008,.022),float3(.93,.042,.048),light);
        bg *= 1-.86*seam;
        bg = lerp(bg, float3(1,.16,.11), trim);
        float2 q = float2(x-41,h-101);
        float handle = length(float2(q.x-clamp(q.x,-11.,0.),q.y));
        bg *= smoothstep(3.,5.+aa,length(q))*.8+.2;
        bg = lerp(bg, float3(1,.82,.68), 1-smoothstep(1.,2.+aa,handle));
    }
}
if (Line < .5) return bg;

// The two rows share a 2048 x 512 mask. Keep type size relative to height,
// with a width cap for narrow windows. Sample inside this viewport only.
float2 size = View.ViewSizeAndInvSize.xy;
float span = min(size.x * .88, size.y * .59);
float2 uv = (GetViewportUV(Parameters) - float2(.5,.78)) * size / float2(span,span*.25);
if (abs(uv.x) >= .5 || abs(uv.y) >= .25) return bg;
uv += float2(.5, Line > 1.5 ? .75 : .25);
// Runtime PNGs have no mip chain. Integrate over each output pixel.
float2 d = float2(1.0,4.0) / span;
float glyph = 0;
[unroll] for (int y = -1; y <= 1; ++y) {
    [unroll] for (int x = -1; x <= 1; ++x)
        glyph += Texture2DSampleLevel(Words, WordsSampler, uv+d*float2(x,y)/3., 0).r;
}
glyph = saturate(glyph / 7.5);
float edge = max(max(Texture2DSampleLevel(Words, WordsSampler, uv+d, 0).r,
                     Texture2DSampleLevel(Words, WordsSampler, uv-d, 0).r),
                 max(Texture2DSampleLevel(Words, WordsSampler, uv+float2(d.x,-d.y), 0).r,
                     Texture2DSampleLevel(Words, WordsSampler, uv+float2(-d.x,d.y), 0).r));
return lerp(bg * (1-.75*edge), float3(.96,.96,.96), glyph);
"""


AFTER = """
// Once the story door closes, only the study orbs write custom depth.
float gray = dot(Scene.rgb, float3(.2126, .7152, .0722));
bool keep = DoorDepth.r > 0 && DoorDepth.r < 20000 && DoorDepth.r <= WorldDepth.r + 45.;
return keep ? Scene.rgb : gray.xxx;
"""


def build(after=False):
    asset_name = 'M_X01_After' if after else NAME
    if ue.EditorAssetLibrary.does_asset_exist(FOLDER + '/' + asset_name):
        raise RuntimeError('Material already exists')
    mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(
        asset_name, FOLDER, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property('material_domain', ue.MaterialDomain.MD_POST_PROCESS)
    mat.set_editor_property('blendable_location', ue.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)
    mat.set_editor_property('blendable_priority', 100)
    pins = []
    sources = {}
    entries = [('Scene', ue.SceneTextureId.PPI_POST_PROCESS_INPUT0),
               ('DoorDepth', ue.SceneTextureId.PPI_CUSTOM_DEPTH)]
    if after:
        entries.append(('WorldDepth', ue.SceneTextureId.PPI_SCENE_DEPTH))
    else:
        entries.extend([('DoorOrigin', None), ('DoorAxis', None),
                        ('Words', None), ('Blackout', None), ('Line', None)])
    for name, scene_id in entries:
        pin = ue.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
        cls = ue.MaterialExpressionScalarParameter
        if scene_id is not None:
            cls = ue.MaterialExpressionSceneTexture
        elif name in ('DoorOrigin', 'DoorAxis'):
            cls = ue.MaterialExpressionVectorParameter
        elif name == 'Words':
            cls = ue.MaterialExpressionTextureObjectParameter
        src = EDIT.create_material_expression(mat, cls, -750, len(pins)*180-500)
        sources[name] = src
        if scene_id is not None:
            src.set_editor_property('scene_texture_id', scene_id)
        else:
            src.set_editor_property('parameter_name', name)
            if name == 'Words':
                src.set_editor_property('texture', ue.load_asset('/Engine/EngineResources/WhiteSquareTexture'))
    node = EDIT.create_material_expression(mat, ue.MaterialExpressionCustom, -350, 0)
    node.set_editor_property('inputs', pins)
    node.set_editor_property('output_type', ue.CustomMaterialOutputType.CMOT_FLOAT3)
    node.set_editor_property('code', AFTER if after else CODE)
    for name, src in sources.items():
        if not EDIT.connect_material_expressions(src, '', node, name):
            raise RuntimeError(name)
    if not EDIT.connect_material_property(node, '', ue.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError(asset_name)
    EDIT.recompile_material(mat)
    if not ue.EditorAssetLibrary.save_loaded_asset(mat):
        raise RuntimeError(asset_name)


if __name__ == '__main__':
    build()
    build(after=True)
