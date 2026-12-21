"""Toggle a see-through view of BP_HSS_補件 in the editor so its boxes can be lined up with the 3DGS.

Run in the UE Output Log (Python):
  exec(open(r"<project>/Content/MemoryOrbs/Python/patch_preview.py", encoding="utf-8").read())
Running it again turns it off.
  red    = collision only (invisible in game)
  yellow = visible box with collision
  blue   = visible board without collision
Turning it on records every box's material and visibility in Saved/patch_preview_state.json;
turning it off restores from that file, so moving, copying or renaming boxes in between is fine.
Turn it off before saving the map or applying instance changes to the Blueprint.
"""
import json
from pathlib import Path
import unreal as ue

FOLDER = '/Game/3DGS/補件'
GRID = '/Engine/EngineMaterials/WorldGridMaterial.WorldGridMaterial'
STATE = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_saved_dir())) / 'patch_preview_state.json'


def main():
    actors = [a for a in ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
              if a.get_class().get_name() == 'BP_HSS_補件_C']
    if not actors:
        ue.log_warning('patch_preview: no BP_HSS_補件 in this level')
        return
    preview = {kind: ue.load_asset(f'{FOLDER}/MI_PatchPreview_{kind}') for kind in ('Collision', 'Solid', 'Visual')}
    boxes = [b for a in actors for b in a.get_components_by_class(ue.StaticMeshComponent)]
    turning_on = not any(b.get_material(0) in preview.values() for b in boxes)
    if turning_on:
        state = {}
        for box in boxes:
            state[box.get_name()] = ([m.get_path_name() if m else None for m in box.get_materials()],
                                     box.get_editor_property('visible'))
            has_collision = box.get_collision_enabled() != ue.CollisionEnabled.NO_COLLISION
            kind = 'Visual' if not has_collision else ('Solid' if box.get_editor_property('visible') else 'Collision')
            box.set_visibility(True)
            for i in range(box.get_num_materials()):
                box.set_material(i, preview[kind])
        STATE.write_text(json.dumps(state, ensure_ascii=False), encoding='utf-8')
        ue.log(f'patch_preview: ON for {len(boxes)} boxes. Turn it OFF before saving or applying to the Blueprint.')
        return

    state = json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {}
    guessed = 0
    for box in boxes:
        if box.get_name() in state:
            materials, visible = state[box.get_name()]
        else:
            # A box added while the preview was on: hidden-in-game boxes are collision only.
            guessed += 1
            hidden = box.get_editor_property('hidden_in_game')
            materials, visible = ([GRID] if hidden else [None]), not hidden
        # set_material avoids PostEditChange, which would rebuild the components mid-loop.
        for i in range(box.get_num_materials()):
            path = materials[i] if i < len(materials) else None
            material = ue.load_asset(path) if path else box.static_mesh.get_material(i)
            if material in preview.values():
                material = box.static_mesh.get_material(i)
            box.set_material(i, material)
        box.set_visibility(visible)
    note = f'; {guessed} new boxes got a default material, check them' if guessed else ''
    ue.log(f'patch_preview: OFF for {len(boxes)} boxes{note}')


main()
