"""Export the audited 20 cm source-bounded render-only bed for native comparison."""

import hashlib
import json
from pathlib import Path
import sys

import bpy


variant = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else '20cm'
if variant not in ('20cm', 'pockets-shoreward'):
    raise RuntimeError('Expected an accepted local numerical trial')
WORK = Path(__file__).resolve().parents[1] / f'reports/local/m01-west-bed-edge/trial-bed-{variant}'
SOURCE = WORK / 'west_bed.obj'
TARGET = WORK / 'west_bed.fbx'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


audit = json.loads((WORK / 'audit.json').read_text(encoding='utf-8'))
if (TARGET.exists() or digest(SOURCE) != audit['obj_sha256'] or audit['source_ceiling_m'] != (.20 if variant == '20cm' else .35)
        or audit['minimum_wave_trough_clearance_m'] < .45 or audit['retained_overlap_m2'] > 1e-5
        or audit['imposed_search_edge_m'] > 1e-6 or audit['maximum_seam_error_m'] > 5e-5):
    raise RuntimeError('Expected the audited local mesh and a fresh derived export')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(SOURCE), forward_axis='Y', up_axis='Z')
mesh, = bpy.context.selected_objects
if len(mesh.data.vertices) != audit['vertices'] or len(mesh.data.polygons) != audit['faces']:
    raise RuntimeError('Blender import changed the audited topology')
for polygon in mesh.data.polygons:
    polygon.use_smooth = True
bpy.ops.export_scene.fbx(filepath=str(TARGET), use_selection=True, object_types={'MESH'},
                         axis_forward='-Y', axis_up='Z', apply_unit_scale=True, add_leaf_bones=False)
with (WORK / 'export.json').open('x', encoding='utf-8') as stream:
    json.dump(dict(fbx_sha256=digest(TARGET), obj_sha256=digest(SOURCE), vertices=audit['vertices'], faces=audit['faces']), stream)
