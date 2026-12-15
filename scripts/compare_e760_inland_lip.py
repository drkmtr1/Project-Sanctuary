"""Compare the bounded inland-lip trial with the unsaved continuous candidate."""
from pathlib import Path
import sys

path=Path(__file__).with_name('diagnose_continuous_shore_material.py')
source=path.read_text(encoding='utf-8')
old="[('baseline','pass'),('no-shadow','fine.static_mesh_component.set_cast_shadow(False)'),('bed-material','fine.static_mesh_component.set_cast_shadow(True);fine.static_mesh_component.set_material(0,floor.static_mesh_component.get_material(0))')]"
root=Path(__file__).resolve().parents[1]
deep='--deep' in sys.argv
coast='--coast' in sys.argv
combined='--combined' in sys.argv
folder='noaa_continuous_coast_walkable_lips_trial_combined' if combined else 'noaa_continuous_coast_walkable_lips_trial' if coast else 'noaa_e760_inland_lip_trial_deep' if deep else 'noaa_e760_inland_lip_trial'
asset='Trial_CoastLipsCombined' if combined else 'Trial_CoastWalkableLips' if coast else 'Trial_E760InlandLipDeep' if deep else 'Trial_E760InlandLipV3'
filename=str(root/'data/derived'/folder/'coast_1m_inset.fbx')
import_code=("assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);path='/Game/GeneratedLocal/NOAA/"+asset+"';"
        "assert not assets.does_asset_exist(path),'Refusing overwrite';t=unreal.AssetImportTask();t.filename="+repr(filename)+";"
        "t.destination_path='/Game/GeneratedLocal/NOAA';t.destination_name="+repr(asset)+";t.automated=True;t.save=False;"
        "opt=unreal.FbxImportUI();opt.import_materials=False;opt.import_textures=False;opt.static_mesh_import_data.auto_generate_collision=False;t.options=opt;"
        "unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t]);mesh=assets.load_asset(path);assert mesh;"
        "mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE);unreal._e760_lip_trial=mesh")
action=("mesh=unreal._e760_lip_trial;assert mesh;"
        "c=fine.static_mesh_component;mat=c.get_material(0);c.set_static_mesh(mesh);c.set_material(0,mat)")
assert old in source
source=source.replace(old,repr([('baseline','pass'),('trial',action)])).replace('continuous-material-','coast-combined-lips-' if combined else 'coast-walkable-lips-' if coast else 'e760-inland-lip-deep-' if deep else 'e760-inland-lip-')
play="execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')"
assert play in source
source=source.replace(play,'execute('+repr(import_code)+');time.sleep(5)\n'+play)
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
