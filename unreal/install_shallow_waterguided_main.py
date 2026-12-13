"""Install the verified shallow-floor candidate in backed-up main maps."""
from pathlib import Path
import runpy,unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'unreal/Sanctuary').resolve():raise RuntimeError('Main project required')
b=root/'.local/shallow-main-backup-20261213'
if not all((b/(x+'.umap')).is_file() for x in ('L_BeachPreview','L_BeachMorning')):raise RuntimeError('Missing map backups')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
path='/Game/GeneratedLocal/NOAA/SM_ShallowWaterguidedTrial';mesh=assets.load_asset(path) if assets.does_asset_exist(path) else None
if mesh:
 sources=list(mesh.get_editor_property('asset_import_data').extract_filenames());expected=(root/'data/derived/noaa_cudem_9428/shore_gap_waterguided_trial.fbx').resolve()
 if len(sources)!=1 or Path(sources[0]).resolve()!=expected:raise RuntimeError('Existing mesh has unexpected source')
for name in ('L_BeachPreview','L_BeachMorning'):
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+name):raise RuntimeError('Cannot preflight '+name)
 a=actors.get_all_level_actors()
 if any(x.get_actor_label()=='Shallow waterguided trial' for x in a) or len([x for x in a if x.get_actor_label()=='SM_Shore_Gap_CUDEM_Provisional'])!=1:raise RuntimeError('Unexpected terrain in '+name)
tools=unreal.AssetToolsHelpers.get_asset_tools()
def import_mesh(source,folder,name,mesh=False):
 if not mesh or assets.does_asset_exist(folder+'/'+name):raise RuntimeError('Unexpected import')
 t=unreal.AssetImportTask();t.filename=str(root/source);t.destination_path=folder;t.destination_name=name;t.automated=True;t.save=True
 options=unreal.FbxImportUI();options.import_materials=False;options.import_textures=False;options.static_mesh_import_data.auto_generate_collision=False;t.options=options;tools.import_asset_tasks([t])
 result=assets.load_asset(folder+'/'+name)
 if not result:raise RuntimeError('Import failed')
 return result
create=runpy.run_path(str(root/'unreal/create_shallow_waterguided.py'))['create_shallow_waterguided']
for name in ('L_BeachPreview','L_BeachMorning'):
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+name):raise RuntimeError('Cannot load '+name)
 create(root,import_mesh,mesh);mesh=assets.load_asset(path)
 if not mesh or not levels.save_current_level():raise RuntimeError('Could not save '+name)
 print('MAIN_SHALLOW_WATERGUIDED_SAVED',name)
