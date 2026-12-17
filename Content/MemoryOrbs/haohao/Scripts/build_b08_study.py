"""Build an isolated B08 study-map copy; never saves over L_OrbStudy.

Run only after import_b08_plane_splat.py has logged B08_GS_READY.
If any map has unsaved changes, this script aborts before switching levels.
"""
import unreal

ROOT = "/Game/MemoryOrbs/haohao"
SOURCE_MAP = ROOT + "/Maps/L_OrbStudy"
TEST_MAP = ROOT + "/Maps/L_OrbStudy_B08"
ORB_CLASS = ROOT + "/Blueprints/BP_MemoryOrb_Haohao.BP_MemoryOrb_Haohao_C"
MEMORY_ASSET = ROOT + "/Memories/DA_Orb_08_GS"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run():
    level_subsystem = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    require(not level_subsystem.is_in_play_in_editor(), "Stop Play before building B08")
    dirty_maps = unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages()
    require(not dirty_maps,
            "Unsaved level changes detected; save or discard them before building the isolated B08 map: %s" % dirty_maps)

    library = unreal.EditorAssetLibrary
    if not library.does_asset_exist(TEST_MAP):
        duplicate = library.duplicate_asset(SOURCE_MAP, TEST_MAP)
        require(duplicate is not None, "Failed to duplicate the study map")
        require(library.save_asset(TEST_MAP, only_if_is_dirty=False),
                "Failed to save the isolated B08 map copy")
        unreal.log("B08_MAP_STAGED map=%s; rerun in a fresh Editor process to add the actor" % TEST_MAP)
        return

    # DuplicateAsset leaves a loaded UWorld alive through Python references. Stage
    # and save the copy in one process, then load it only on a fresh process.
    unreal.log("B08_PHASE load_map map=%s" % TEST_MAP)
    editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    def active_map():
        return editor.get_editor_world().get_path_name().split(".")[0]

    if active_map() != TEST_MAP:
        require(level_subsystem.load_level(TEST_MAP), "Failed to load the isolated B08 map")
    require(active_map() == TEST_MAP, "Refusing to edit a different map")
    unreal.log("B08_PHASE map_loaded map=%s" % TEST_MAP)
    actor_tools = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    orb_class = unreal.load_class(None, ORB_CLASS)
    memory = unreal.load_asset(MEMORY_ASSET)
    train = unreal.load_asset(ROOT + "/Memories/DA_Orb_16_GS")
    require(train is not None, "Import GS_Y16_Train first")
    require(orb_class is not None and memory is not None,
            "B08 assets are missing; run import_b08_plane_splat.py first")

    actor = template = None
    # The two endings face the start. Leave room for the 190 cm triggers.
    target = unreal.Vector(-65.0, -205.0, 210.0)
    layout = {"Y01": (100., -625.), "Y16": (-65., 205.), "B03": (100., 625.)}
    for candidate in actor_tools.get_all_level_actors():
        if candidate.get_class() == orb_class:
            template = candidate
            data = candidate.get_editor_property("Memory")
            if data == memory:
                actor = candidate
            elif data:
                id_ = str(data.get_editor_property("OrbId"))
                if id_ == "Y16" and data != train:
                    candidate.set_editor_property("Memory", train)
                position = layout.get(id_)
                if position:
                    candidate.set_actor_location(unreal.Vector(*position, 210.), False, True)
    unreal.log("B08_PHASE assets_loaded class=%s memory=%s" % (orb_class is not None, memory is not None))
    if actor is None:
        require(template is not None, "The copy has no configured study orb")
        actor = actor_tools.duplicate_actor(
            template, editor.get_editor_world(), target - template.get_actor_location())
        require(actor is not None, "Failed to spawn B08 into the isolated map")
        actor.set_actor_label("Memory 08 - point-cloud plane")
        actor.set_editor_property("Memory", memory)
        unreal.log("B08_PHASE actor_spawned name=%s" % actor.get_name())

    require(actor.get_editor_property("Memory") == memory, "B08 memory assignment failed")
    actor.set_actor_location(target, False, True)
    actor_name = actor.get_name()
    unreal.log("B08_PHASE saving_map name=%s" % actor_name)
    require(level_subsystem.save_current_level(),
            "Failed to save the isolated B08 map")
    # Do not reload the level: commandlet Python can retain the old world and trigger
    # Unreal's world-leak fatal error. The saved level is ready for the Editor to open.
    unreal.log("B08_STUDY_READY map=%s actor=%s" % (TEST_MAP, actor_name))


run()
