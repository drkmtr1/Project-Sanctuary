"""Export the three replacement meshes using Sanctuary's established axes."""

from pathlib import Path

import bpy


FOLDER = (Path(__file__).resolve().parents[1]
          / "data/derived/noaa_10335_e462_joined_shore_trial")
MESHES = ("e462_floor", "coast_1m_inset", "coast_1m_5m_connector")


def export_mesh(name):
    source = FOLDER / f"{name}.obj"
    target = FOLDER / f"{name}.fbx"
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.ops.wm.obj_import(filepath=str(source), forward_axis="Y", up_axis="Z")
    (mesh,) = bpy.context.selected_objects
    mesh.name = name
    for face in mesh.data.polygons:
        face.use_smooth = True
    bpy.ops.export_scene.fbx(
        filepath=str(target), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", apply_unit_scale=True,
        add_leaf_bones=False,
    )
    print("E462_JOINED_SHORE_EXPORTED", name, len(mesh.data.vertices), len(mesh.data.polygons))


for name in MESHES:
    if not (FOLDER / f"{name}.obj").is_file() or (FOLDER / f"{name}.fbx").exists():
        raise RuntimeError(f"Missing source or refusing to overwrite: {name}")
for name in MESHES:
    export_mesh(name)
