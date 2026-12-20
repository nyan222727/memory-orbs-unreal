"""Create/update the editor study's X01 void, deletion, terminal door, and reboot post-processes in UE 5.6."""
import unreal as ue

EDIT = ue.MaterialEditingLibrary
FOLDER = '/Game/MemoryOrbs/haohao/Materials'
NAME = 'M_Landmine_Void'

CODE = """
// Progressive world-locked chunk deletion during rm -rf, then pitch-black void
// with a Ly/i3 terminal-styled login door and two-line inner monologue.
float3 bg = Scene.rgb;
float2 vuv = GetViewportUV(Parameters);
float2 ndc = vuv * float2(2,-2) + float2(-1,1);

if (Blackout > .5) {
    bg = 0;
    float z = DoorDepth.r;
    if (z > 0 && z < 20000) {
        // Project the Ly/i3 terminal login door onto the actual story door mesh.
        float3 world = mul(float4(ndc*z,z,1),PrimaryView.ScreenToTranslatedWorld).xyz
                     - DFDemote(PrimaryView.PreViewTranslation);
        float3 p = world - DoorOrigin.rgb;
        float x = dot(p, DoorAxis.rgb);
        float h = p.z;
        float border = min(60-abs(x), 225-h);
        float aa = max(.65, z/View.ViewSizeAndInvSize.x);
        float outer = 1-smoothstep(2.6-aa, 2.6+aa, border);
        float inner = 1-smoothstep(.9, 1.1+aa, abs(border-8.5));
        float light = saturate(h/225.);
        float scan = .94 + .06 * sin(h * 1.4);
        // Dark obsidian terminal interior with crisp white box frame and systemd-green accent.
        bg = lerp(float3(.010,.020,.014), float3(.028,.055,.038), light) * scan;
        // Minimalist Ly-inspired TUI box details inside the door face.
        float innerBox = min(44-abs(x), min(186-h, h-88));
        float boxLine = 1-smoothstep(.7, 1.0+aa, abs(innerBox));
        float divLine = (abs(x) < 38.) ? (1-smoothstep(.7, 1.0+aa, abs(h-164.))) : 0.;
        float row1 = (x > -34. && x < -12.) ? (1-smoothstep(1.2, 1.6+aa, abs(h-142.))) : 0.;
        float row2 = (x > -34. && x < -6.)  ? (1-smoothstep(1.2, 1.6+aa, abs(h-124.))) : 0.;
        float row3 = (x > -34. && x < -14.) ? (1-smoothstep(1.2, 1.6+aa, abs(h-106.))) : 0.;
        float cur  = (Cursor > .5 && x > -6. && x < 10. && h > 103. && h < 107.) ? 1. : 0.;
        bg = lerp(bg, float3(.16,.88,.34), inner * .88);
        bg = lerp(bg, float3(.78,.86,.80), max(boxLine * .55, divLine * .38));
        bg = lerp(bg, float3(.86,.90,.88), max(max(row1, row2), row3) * .65);
        bg = lerp(bg, float3(.24,.96,.42), cur);
        bg = lerp(bg, float3(.94,.97,.95), outer);
    }
} else if (DeleteProgress > .001) {
    float z = WorldDepth.r;
    float thresh = 1.;
    if (z > 0 && z < 18000) {
        float3 world = mul(float4(ndc*z,z,1),PrimaryView.ScreenToTranslatedWorld).xyz
                     - DFDemote(PrimaryView.PreViewTranslation);
        float3 c1 = floor(world / 160.);
        float3 c2 = floor(world / 65.);
        float h1 = frac(sin(dot(c1, float3(12.9898, 78.233, 37.719))) * 43758.5453);
        float h2 = frac(sin(dot(c2, float3(39.346, 11.135, 83.155))) * 24634.6345);
        thresh = lerp(h1, h2, .38);
    } else {
        float3 ray = normalize(mul(float4(ndc, 1., 1.), PrimaryView.ScreenToTranslatedWorld).xyz);
        float3 cSky = floor(ray * 14.);
        thresh = frac(sin(dot(cSky, float3(12.9898, 78.233, 37.719))) * 43758.5453);
    }
    if (thresh < DeleteProgress) bg = 0;
}

if (Line < .5) return bg;

// The two rows share a 2048 x 512 mask. Keep type size relative to height,
// with a width cap for narrow windows. Sample inside this viewport only.
float2 size = View.ViewSizeAndInvSize.xy;
float span = min(size.x * .88, size.y * .59);
float2 uv = (vuv - float2(.5,.78)) * size / float2(span,span*.25);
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
// Post-door Linux reboot overlay:
// Mode 1 = systemd [ OK ] boot log scroll (1920x2160, 48 line slots, 24 visible)
// Mode 2 = Ly 1.4.1 (i3) TUI login screen (1920x1080) with animated password & cursor
// Mode 3 = pure black frame while campus resets before cut-in
float2 vuv = GetViewportUV(Parameters);
if (Mode > 2.5) return float3(0,0,0);
if (Mode < .5) return Scene.rgb;

// Fit 16:9 console cleanly inside any viewport aspect ratio with black pillar/letterbox.
float2 size = View.ViewSizeAndInvSize.xy;
float aspect = size.x / max(1., size.y);
float target = 16. / 9.;
float2 uv = vuv;
if (aspect > target) {
    float scale = aspect / target;
    uv.x = (uv.x - .5) * scale + .5;
} else {
    float scale = target / aspect;
    uv.y = (uv.y - .5) * scale + .5;
}
if (uv.x < 0. || uv.x > 1. || uv.y < 0. || uv.y > 1.) return float3(0,0,0);

if (Mode < 1.5) {
    float shown = floor(clamp(Progress, 0., 36.));
    float topLine = max(0., shown - 24.);
    float lineIdx = topLine + uv.y * 24.;
    if (lineIdx >= shown) return float3(0,0,0);
    float2 buv = float2(uv.x, lineIdx / 48.);
    return Texture2DSampleLevel(BootLog, BootLogSampler, buv, 0).rgb;
}

float3 col = Texture2DSampleLevel(LoginUI, LoginUISampler, uv, 0).rgb;
float2 px = uv * float2(1920., 1080.);
float typed = floor(clamp(Progress, 0., 8.));
float cursorX = 850. + typed * 22.;
if (px.y >= 660. && px.y <= 704. && px.x >= 844. && px.x <= 1060.) {
    if (px.x >= cursorX) col = 0;
    if (Cursor > .5 && px.x >= cursorX + 1. && px.x <= cursorX + 16. && px.y >= 689. && px.y <= 693.) {
        col = float3(.94, .94, .94);
    }
}
return col;
"""


def _configure(mat, after=False):
    EDIT.delete_all_material_expressions(mat)
    mat.set_editor_property('material_domain', ue.MaterialDomain.MD_POST_PROCESS)
    mat.set_editor_property('blendable_location', ue.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)
    mat.set_editor_property('blendable_priority', 100)
    pins = []
    sources = {}
    if after:
        entries = [
            ('Scene', ue.SceneTextureId.PPI_POST_PROCESS_INPUT0),
            ('BootLog', 'tex'),
            ('LoginUI', 'tex'),
            ('Mode', 'scalar'),
            ('Progress', 'scalar'),
            ('Cursor', 'scalar'),
        ]
    else:
        entries = [
            ('Scene', ue.SceneTextureId.PPI_POST_PROCESS_INPUT0),
            ('DoorDepth', ue.SceneTextureId.PPI_CUSTOM_DEPTH),
            ('WorldDepth', ue.SceneTextureId.PPI_SCENE_DEPTH),
            ('DoorOrigin', 'vec'),
            ('DoorAxis', 'vec'),
            ('Words', 'tex'),
            ('Blackout', 'scalar'),
            ('DeleteProgress', 'scalar'),
            ('Line', 'scalar'),
            ('Cursor', 'scalar'),
        ]
    white_tex = ue.load_asset('/Engine/EngineResources/WhiteSquareTexture')
    for name, kind in entries:
        pin = ue.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
        if isinstance(kind, ue.SceneTextureId):
            cls = ue.MaterialExpressionSceneTexture
        elif kind == 'vec':
            cls = ue.MaterialExpressionVectorParameter
        elif kind == 'tex':
            cls = ue.MaterialExpressionTextureObjectParameter
        else:
            cls = ue.MaterialExpressionScalarParameter
        src = EDIT.create_material_expression(mat, cls, -750, len(pins) * 160 - 600)
        sources[name] = src
        if isinstance(kind, ue.SceneTextureId):
            src.set_editor_property('scene_texture_id', kind)
        else:
            src.set_editor_property('parameter_name', name)
            if kind == 'tex':
                src.set_editor_property('texture', white_tex)
    node = EDIT.create_material_expression(mat, ue.MaterialExpressionCustom, -350, 0)
    node.set_editor_property('inputs', pins)
    node.set_editor_property('output_type', ue.CustomMaterialOutputType.CMOT_FLOAT3)
    node.set_editor_property('code', AFTER if after else CODE)
    for name, src in sources.items():
        if not EDIT.connect_material_expressions(src, '', node, name):
            raise RuntimeError(name)
    if not EDIT.connect_material_property(node, '', ue.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError(mat.get_name())
    EDIT.recompile_material(mat)
    if not ue.EditorAssetLibrary.save_loaded_asset(mat):
        raise RuntimeError(mat.get_name())


def build(after=False, overwrite=False):
    asset_name = 'M_X01_After' if after else NAME
    asset_path = FOLDER + '/' + asset_name
    if ue.EditorAssetLibrary.does_asset_exist(asset_path):
        if not overwrite:
            raise RuntimeError('Material already exists: ' + asset_path)
        mat = ue.load_asset(asset_path)
    else:
        mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(
            asset_name, FOLDER, ue.Material, ue.MaterialFactoryNew())
    _configure(mat, after=after)
    return mat


if __name__ == '__main__':
    build(after=False, overwrite=True)
    build(after=True, overwrite=True)
