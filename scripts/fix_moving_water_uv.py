"""Enable full-precision UVs on the already imported disposable test mesh."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute("mesh=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).load_asset('/Game/GeneratedLocal/Water/SM_MovingWater_Trial'); assert mesh; sub=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem); s=sub.get_lod_build_settings(mesh,0); s.set_editor_property('use_full_precision_u_vs',True); sub.set_lod_build_settings(mesh,0,s)")
print('Enabled full-precision UVs on disposable mesh')
