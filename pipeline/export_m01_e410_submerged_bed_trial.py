"""Export the numerically audited E410 submerged render mesh to Unreal."""

import json
from pathlib import Path
import re
import sys

import bpy


label = sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'submerged-bed'
if not re.fullmatch(r'[A-Za-z0-9_-]+',label):
    raise RuntimeError('Use a bounded local trial label')
WORK = Path(__file__).resolve().parents[1]/'reports/local/m01-e410-offshore-band'/label
SOURCE = WORK/'submerged_bed.obj'
TARGET = WORK/'submerged_bed.fbx'
audit = json.loads((WORK/'audit.json').read_text(encoding='utf-8'))
if (TARGET.exists() or audit['minimum_depth_below_wave_trough_m'] < .90
        or any(not row['intersection'] for row in audit['render_triangle_ray_hits'])):
    raise RuntimeError('Expected the audited submerged patch and a fresh FBX output')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(SOURCE),forward_axis='Y',up_axis='Z')
mesh, = bpy.context.selected_objects
if len(mesh.data.vertices)!=audit['vertices'] or len(mesh.data.polygons)!=audit['faces']:
    raise RuntimeError('Blender import changed audited topology')
for polygon in mesh.data.polygons:
    polygon.use_smooth = True
bpy.ops.export_scene.fbx(filepath=str(TARGET),use_selection=True,object_types={'MESH'},
                         axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
