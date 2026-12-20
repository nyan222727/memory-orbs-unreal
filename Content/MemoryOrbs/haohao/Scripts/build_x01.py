"""Create/update the editor study's X01 void, deletion, glowing green door, and reboot post-processes in UE 5.6."""
import unreal as ue

EDIT = ue.MaterialEditingLibrary
FOLDER = '/Game/MemoryOrbs/haohao/Materials'
NAME = 'M_Landmine_Void'

SUBTITLE_HELPER = """
// Teammate-aligned bottom subtitle (y=88%, refined soft dark outline, left-to-right typewriter).
if (Line > .5 && SubAlpha > .001) {
    float2 size = View.ViewSizeAndInvSize.xy;
    float span = min(size.x * .96, size.y * 1.15);
    float rowH = span * .125;
    float2 uv = (vuv - float2(.5, .88)) * size / float2(span, rowH);
    if (abs(uv.x) < .5 && abs(uv.y) < .5) {
        float rowIdx = floor(Line - .5);
        float2 suv = float2(uv.x + .5, (rowIdx + uv.y + .5) * .25);
        float revealMask = 1. - smoothstep(Reveal - .012, Reveal + .004, suv.x);
        float2 d = float2(1.0, 2.0) / span;
        float glyph = 0;
        [unroll] for (int y = -1; y <= 1; ++y) {
            [unroll] for (int x = -1; x <= 1; ++x)
                glyph += Texture2DSampleLevel(Words, WordsSampler, suv + d * float2(x, y) / 3., 0).r;
        }
        glyph = saturate(glyph / 7.5) * revealMask;
        float edge = 0;
        [unroll] for (int ey = -1; ey <= 1; ++ey) {
            [unroll] for (int ex = -1; ex <= 1; ++ex)
                edge = max(edge, Texture2DSampleLevel(Words, WordsSampler, suv + d * float2(ex, ey) * 1.35, 0).r);
        }
        edge *= revealMask;
        bg = lerp(bg, bg * (1. - .82 * edge), SubAlpha);
        bg = lerp(bg, float3(.96, .96, .96), glyph * SubAlpha);
    }
}
"""

CODE = """
// Progressive world-locked chunk deletion during rm -rf, pitch-black void with
// a pure luminous terminal-green light door (twin to the white ending door),
// and teammate-style bottom typewriter subtitles + subtle [ Enter ] prompt.
float3 bg = Scene.rgb;
float2 vuv = GetViewportUV(Parameters);
float2 ndc = vuv * float2(2,-2) + float2(-1,1);

if (Blackout > .5) {
    bg = 0;
    float z = DoorDepth.r;
    if (z > 0 && z < 20000) {
        // Pure glowing terminal-green light door matching the white ending door aesthetic.
        float3 world = mul(float4(ndc*z,z,1),PrimaryView.ScreenToTranslatedWorld).xyz
                     - DFDemote(PrimaryView.PreViewTranslation);
        float3 p = world - DoorOrigin.rgb;
        float x = dot(p, DoorAxis.rgb);
        float h = p.z;
        float nx = abs(x) / 60.;
        float ny = saturate(h / 225.);
        float core = saturate(1. - length(float2(nx * .75, (ny - .52) * 1.05)));
        float border = min(60. - abs(x), 225. - h);
        float aa = max(.65, z / View.ViewSizeAndInvSize.x);
        float rim = 1. - smoothstep(2.0 - aa, 5.5 + aa, border);
        float3 deepGreen = float3(.12, .72, .30);
        float3 glowGreen = float3(.36, .98, .54);
        float3 hotCenter = float3(.76, 1.0, .82);
        bg = lerp(deepGreen, glowGreen, saturate(.35 + .65 * core + .15 * ny));
        bg = lerp(bg, hotCenter, pow(core, 2.2) * .62 + rim * .45);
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
""" + SUBTITLE_HELPER + """
// Subtle minimal "[ Enter ]" prompt below the first line while awaiting player's Enter.
if (EnterHint > .001) {
    float2 size = View.ViewSizeAndInvSize.xy;
    float span = min(size.x * .96, size.y * 1.15);
    float rowH = span * .125;
    float2 uv = (vuv - float2(.5, .945)) * size / float2(span, rowH);
    if (abs(uv.x) < .5 && abs(uv.y) < .5) {
        float2 suv = float2(uv.x + .5, (3. + uv.y + .5) * .25);
        float2 d = float2(1.0, 2.0) / span;
        float glyph = 0;
        [unroll] for (int y = -1; y <= 1; ++y) {
            [unroll] for (int x = -1; x <= 1; ++x)
                glyph += Texture2DSampleLevel(Words, WordsSampler, suv + d * float2(x, y) / 3., 0).r;
        }
        glyph = saturate(glyph / 7.5);
        float edge = max(max(Texture2DSampleLevel(Words, WordsSampler, suv + d, 0).r,
                             Texture2DSampleLevel(Words, WordsSampler, suv - d, 0).r),
                         max(Texture2DSampleLevel(Words, WordsSampler, suv + float2(d.x, -d.y), 0).r,
                             Texture2DSampleLevel(Words, WordsSampler, suv + float2(-d.x, d.y), 0).r));
        bg = lerp(bg, bg * (1. - .78 * edge), EnterHint);
        bg = lerp(bg, float3(.72, .98, .78), glyph * EnterHint);
    }
}
return bg;
"""


AFTER = """
// Post-door Linux reboot & teammate-aligned wake-up overlay:
// Mode 1 = Soft terminal-green portal flash fading to black (Progress = 0..1)
// Mode 2 = systemd [ OK ] boot log scroll (1920x2160, 48 line slots, 24 visible)
// Mode 3 = Ly 1.4.1 (i3) TUI login screen (1920x1080) with animated password, cursor & Enter hint
// Mode 4 = Smooth wake-up fade-in from black (Fade 1->0) + bottom typewriter subtitle (Line=3)
float2 vuv = GetViewportUV(Parameters);
if (Mode < .5) return Scene.rgb;

if (Mode < 1.5) {
    // Soft green portal engulf -> black transition (twin to white ending door flash).
    float p = saturate(Progress);
    float3 flash = float3(.24, .92, .44);
    float3 inFlash = lerp(Scene.rgb, flash, smoothstep(0., .32, p));
    return lerp(inFlash, float3(0,0,0), smoothstep(.28, 1., p));
}

if (Mode > 3.5) {
    float3 bg = lerp(Scene.rgb, float3(0,0,0), saturate(Fade));
""" + SUBTITLE_HELPER + """
    return bg;
}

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

if (Mode < 2.5) {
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
// Bottom-right "Press Enter to login" gently appears only once password is ready.
if (px.y >= 1020. && px.x >= 1580.) {
    col *= saturate(EnterHint);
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
            ('Words', 'tex'),
            ('Mode', 'scalar'),
            ('Progress', 'scalar'),
            ('Cursor', 'scalar'),
            ('Fade', 'scalar'),
            ('EnterHint', 'scalar'),
            ('Line', 'scalar'),
            ('Reveal', 'scalar'),
            ('SubAlpha', 'scalar'),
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
            ('Reveal', 'scalar'),
            ('SubAlpha', 'scalar'),
            ('EnterHint', 'scalar'),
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
        src = EDIT.create_material_expression(mat, cls, -750, len(pins) * 150 - 700)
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
