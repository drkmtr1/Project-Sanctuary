"""Export both E145 submerged seam trial meshes with Sanctuary's existing axes."""

from pathlib import Path

import bpy


FOLDER = Path(__file__).resolve().parents[1] / "data/derived/noaa_10335_e145_submerged_seam_trial"
NAMES = ("shore_1m", "shore_gap_waterguided_trial")


for name in NAMES:
    if not (FOLDER / f"{name}.obj").is_file() or (FOLDER / f"{name}.fbx").exists():
        raise RuntimeError(f"Missing source or refusing to overwrite: {name}")

for name in NAMES:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.ops.wm.obj_import(filepath=str(FOLDER / f"{name}.obj"), forward_axis="Y", up_axis="Z")
    (mesh,) = bpy.context.selected_objects
    mesh.name = name
    for face in mesh.data.polygons:
        face.use_smooth = True
    bpy.ops.export_scene.fbx(
        filepath=str(FOLDER / f"{name}.fbx"), use_selection=True,
        object_types={"MESH"}, axis_forward="-Y", axis_up="Z", apply_unit_scale=True,
        add_leaf_bones=False,
    )
    print("E145_SUBMERGED_SEAM_EXPORTED", name, len(mesh.data.vertices), len(mesh.data.polygons))
