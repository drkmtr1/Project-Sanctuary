"""Build a single continuous artistic water mesh with a shallow Lanikai dip.

Run with Blender in background. Coordinates are metres in the existing local
frame. This is visual geometry, not a tide simulation or datum transformation.
"""
from pathlib import Path
import sys
import bpy

root = Path(__file__).resolve().parents[1]
flat_control = '--flat-control' in sys.argv
out = root / ('data/derived/water_transition_experiment/water_flat_control.fbx' if flat_control else
              'data/derived/water_transition_experiment/water_transition.fbx')
if out.exists():
    raise RuntimeError('Refusing to overwrite existing experiment')
out.parent.mkdir(parents=True, exist_ok=True)
xs = [-10000, 1100, 1150, 1280, 1330, 10000]
ys = [-10000, 295, 345, 465, 515, 10000]
vertices = []
for y in ys:
    for x in xs:
        # Blender Y is north; Unreal Y is south. The actor itself remains at +76 cm.
        inside = 1150 <= x <= 1280 and 345 <= y <= 465
        vertices.append((x, -y, -0.06 if inside and not flat_control else 0.0))
faces = []
for j in range(len(ys) - 1):
    for i in range(len(xs) - 1):
        a = j * len(xs) + i
        b = a + 1
        c = a + len(xs)
        d = c + 1
        faces.extend(((a, c, b), (b, c, d)))
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
mesh = bpy.data.meshes.new('WaterTransitionExperiment')
mesh.from_pydata(vertices, [], faces)
mesh.update()
obj = bpy.data.objects.new('WaterTransitionExperiment', mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
uv = mesh.uv_layers.new(name='UVMap')
for polygon in mesh.polygons:
    for loop_index in polygon.loop_indices:
        x, blender_y, _ = vertices[mesh.loops[loop_index].vertex_index]
        uv.data[loop_index].uv = ((x + 10000) / 20000, (-blender_y + 10000) / 20000)
bpy.ops.export_scene.fbx(filepath=str(out), use_selection=True, object_types={'MESH'},
                         axis_forward='-Y', axis_up='Z', apply_unit_scale=True, add_leaf_bones=False)
print('WATER_TRANSITION_EXPORTED', len(vertices), len(faces), out)
