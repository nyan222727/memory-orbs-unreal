"""Import the B08 point-cloud prototype into haohao-owned Unreal assets.

Run from the Unreal Editor Python console after generating GS_B08_Plane.ply.
This script does not open or modify a level and does not rewrite memories.json.
"""
import os
import unreal

ROOT = "/Game/MemoryOrbs/haohao"
CONTENT = unreal.Paths.project_content_dir()
PLY = os.path.join(CONTENT, "MemoryOrbs", "haohao", "Sources", "GS_B08_Plane.ply")
SPLAT_PATH = ROOT + "/MiniSplats/GS_B08_Plane"
MEMORY_PATH = ROOT + "/Memories/DA_Orb_08_GS"
MATERIAL_PATH = ROOT + "/Materials/MI_Orb_08"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def import_splat(path=SPLAT_PATH, filename=PLY):
    require(os.path.isfile(filename), "Missing generated source PLY: " + filename)
    library = unreal.EditorAssetLibrary
    library.make_directory(ROOT + "/MiniSplats")
    if not library.does_asset_exist(path):
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", filename)
        task.set_editor_property("destination_path", ROOT + "/MiniSplats")
        task.set_editor_property("destination_name", path.split("/")[-1])
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", False)
        task.set_editor_property("save", True)
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = unreal.load_asset(path)
    require(isinstance(asset, unreal.GaussianSplatAsset), "PLY import did not produce GaussianSplatAsset: " + path)
    require(asset.is_valid() and asset.get_splat_count() > 0, "Imported GaussianSplatAsset has no splats")
    return asset


def duplicate_once(source, destination):
    library = unreal.EditorAssetLibrary
    if not library.does_asset_exist(destination):
        asset = library.duplicate_asset(source, destination)
        require(asset is not None, "Failed to duplicate %s to %s" % (source, destination))
    return unreal.load_asset(destination)


def run():
    library = unreal.EditorAssetLibrary
    splat = import_splat()
    memory = duplicate_once("/Game/MemoryOrbs/Data/Orbs/DA_Orb_B08", MEMORY_PATH)
    require(memory is not None, "Could not load isolated B08 memory asset")
    memory.set_editor_property("MiniSplat", splat)
    memory.set_editor_property("MiniScale", 0.15)
    require(library.save_asset(MEMORY_PATH, only_if_is_dirty=False), "Failed to save isolated B08 memory asset")

    material = duplicate_once(ROOT + "/Materials/MI_Orb_16", MATERIAL_PATH)
    require(material is not None, "Could not create isolated MI_Orb_08")
    require(library.save_asset(MATERIAL_PATH, only_if_is_dirty=False), "Failed to save isolated B08 material")
    unreal.log("B08_GS_READY splats=%d memory=%s material=%s" % (
        splat.get_splat_count(), MEMORY_PATH, MATERIAL_PATH))


def import_train():
    path = ROOT + "/MiniSplats/GS_Y16_Train"
    asset = import_splat(path, os.path.join(os.path.dirname(PLY), "GS_Y16_Train.ply"))
    dest = ROOT + "/Memories/DA_Orb_16_GS"
    memory = duplicate_once("/Game/MemoryOrbs/Data/Orbs/DA_Orb_Y16", dest)
    memory.set_editor_property("MiniSplat", asset)
    memory.set_editor_property("MiniScale", .15)
    require(unreal.EditorAssetLibrary.save_asset(dest, only_if_is_dirty=False), dest)
    unreal.log("Y16_GS_READY splats=%d" % asset.get_splat_count())


def import_lights():
    path = ROOT + "/Materials/M_OrbPoint"
    mat = duplicate_once("/Game/MemoryOrbs/Materials/M_FlatColor", path)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    unreal.MaterialEditingLibrary.recompile_material(mat)
    require(unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False), path)


run()
import_train()
import_lights()
