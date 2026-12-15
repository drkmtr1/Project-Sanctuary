"""Export the numerically checked northwest source closure for an unsaved Unreal trial."""

import hashlib
import json
from pathlib import Path

import bpy


FOLDER=Path(__file__).resolve().parents[1]/'reports/local/m01-northwest-black-shore/source-closure'
SOURCE=FOLDER/'source_closure.obj'
OUT=FOLDER/'source_closure.fbx'
AUDIT=json.loads((FOLDER/'audit.json').read_text(encoding='utf-8'))
if (OUT.exists() or AUDIT['rendered_ray_hits']<35 or AUDIT['overlap_retained_land_m2']>1e-5
        or AUDIT['open_rim_margin_m']<.01 or AUDIT['unpinned_rim_margin_m']<.0259
        or AUDIT['dry_zone_grade_max']>.46 or AUDIT['grade_p95_max'][1]>.70):
    raise RuntimeError('Use a new output with a verified supported and submerged rim')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(SOURCE),forward_axis='Y',up_axis='Z')
mesh,=bpy.context.selected_objects
with SOURCE.open(encoding='ascii') as stream:
    used={int(item) for line in stream if line.startswith('f ') for item in line.split()[1:]}
if len(mesh.data.vertices)!=len(used) or len(mesh.data.polygons)!=AUDIT['faces']:
    raise RuntimeError(f'Blender imported {len(mesh.data.vertices)} vertices/{len(mesh.data.polygons)} faces, '
                       f'expected {len(used)} used vertices/{AUDIT["faces"]} faces')
for face in mesh.data.polygons:
    face.use_smooth=True
bpy.ops.export_scene.fbx(filepath=str(OUT),use_selection=True,object_types={'MESH'},
                         axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
with (FOLDER/'export.json').open('x',encoding='utf-8') as stream:
    json.dump(dict(vertices=len(used),faces=len(mesh.data.polygons),
                   unused_obj_vertices=AUDIT['vertices']-len(used),fbx_sha256=hashlib.sha256(OUT.read_bytes()).hexdigest()),
              stream,indent=2)
