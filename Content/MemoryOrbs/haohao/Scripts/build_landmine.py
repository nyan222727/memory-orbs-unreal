"""Generate standalone post-process materials for the three W15 landmine effects."""
import unreal as ue

ROOT = "/Game/MemoryOrbs/haohao/Materials"
edit = ue.MaterialEditingLibrary

# Use scene texture coordinates so the effect also works in a docked viewport.
HEADER = """
float3 src = Scene.rgb;
float red = smoothstep(.08,.28,src.r-max(src.g,src.b));
float2 uv = GetDefaultSceneTextureUV(Parameters,14);
"""
EFFECTS = {
    "Pixel": """
float2 block = InvSize.xy * 10;
float2 center = (floor(uv/block)+.5)*block;
float3 result = SceneTextureLookup(ClampSceneTextureUV(center,14),14,false).rgb;
""",
    "Sketch": """
float3 luma = float3(.299,.587,.114);
float2 dx = float2(InvSize.x,0);
float2 dy = float2(0,InvSize.y);
float gx = dot(luma,SceneTextureLookup(ClampSceneTextureUV(uv+dx,14),14,false).rgb
                  - SceneTextureLookup(ClampSceneTextureUV(uv-dx,14),14,false).rgb);
float gy = dot(luma,SceneTextureLookup(ClampSceneTextureUV(uv+dy,14),14,false).rgb
                  - SceneTextureLookup(ClampSceneTextureUV(uv-dy,14),14,false).rgb);
float ink = smoothstep(.035,.32,length(float2(gx,gy)));
float3 result = float3(1,.965,.89)*lerp(.34,.98,saturate(dot(src,luma)))*(1-.94*ink);
""",
    "Invert": "float3 result = 1-saturate(src);",
}


def build(effect, body):
    name = "M_Landmine_" + effect
    path = ROOT + "/" + name
    if ue.EditorAssetLibrary.does_asset_exist(path):
        raise RuntimeError("Refusing to overwrite " + path)
    mat = ue.AssetToolsHelpers.get_asset_tools().create_asset(
        name, ROOT, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("material_domain", ue.MaterialDomain.MD_POST_PROCESS)
    mat.set_editor_property("blendable_location", ue.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)
    scene = edit.create_material_expression(mat, ue.MaterialExpressionSceneTexture, -650, 0)
    scene.set_editor_property("scene_texture_id", ue.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    node = edit.create_material_expression(mat, ue.MaterialExpressionCustom, -320, 0)
    inputs = []
    for key in ("Scene", "InvSize"):
        pin = ue.CustomInput()
        pin.set_editor_property("input_name", key)
        inputs.append(pin)
    node.set_editor_property("inputs", inputs)
    node.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    node.set_editor_property("code", HEADER + body + "\nreturn lerp(result,src,red);")
    for output, key in (("Color", "Scene"), ("InvSize", "InvSize")):
        if not edit.connect_material_expressions(scene, output, node, key):
            raise RuntimeError(output)
    if not edit.connect_material_property(node, "", ue.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError(name)
    edit.recompile_material(mat)
    if not ue.EditorAssetLibrary.save_loaded_asset(mat):
        raise RuntimeError(path)
    ue.log("Built " + path)


if __name__ == "__main__":
    for effect, body in EFFECTS.items():
        build(effect, body)
