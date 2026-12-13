"""Export two low-detail CC0 shrub variants for an unsaved visual trial."""
from pathlib import Path
import bpy
root=Path(__file__).resolve().parents[1]
if Path(bpy.data.filepath).resolve()!=(root/'data/raw/polyhaven_searsia_lucida/searsia_lucida_1k.blend').resolve(): raise RuntimeError('Unexpected source blend')
outdir=root/'data/derived/polyhaven_searsia_lucida'; outdir.mkdir(parents=True,exist_ok=True)
for suffix in ('a','b'):
    out=outdir/('searsia_'+suffix+'.fbx')
    if out.exists(): raise FileExistsError('Refusing to overwrite '+str(out))
    src=bpy.data.objects.get('searsia_lucida_'+suffix+'_LOD1')
    if not src or src.type!='MESH': raise RuntimeError('Missing expected LOD mesh')
    bpy.ops.object.select_all(action='DESELECT'); dup=src.copy(); dup.data=src.data.copy(); bpy.context.collection.objects.link(dup); dup.select_set(True); bpy.context.view_layer.objects.active=dup
    bpy.ops.export_scene.fbx(filepath=str(out),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
    print('SEARSIA_TRIAL_EXPORT',out,len(dup.data.polygons),tuple(dup.dimensions))
    bpy.data.objects.remove(dup,do_unlink=True)
