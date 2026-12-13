"""Install the verified provisional ocean in the backed-up main project."""
from pathlib import Path
import runpy
import unreal
root=Path(__file__).resolve().parents[1]
project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
if project!=(root/'unreal/Sanctuary').resolve():raise RuntimeError('Use only the main Sanctuary project')
backup=root/'.local/native-ocean-main-backup-20261213'
if not all((backup/name).is_file() for name in ('L_BeachPreview.umap','L_BeachMorning.umap','WBP_Information.uasset')):raise RuntimeError('Missing pre-install backups')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
seabed_path='/Game/GeneratedLocal/NOAA/SM_NativeSeabed_Provisional'
seabed=assets.load_asset(seabed_path) if assets.does_asset_exist(seabed_path) else None
if seabed:
    sources=list(seabed.get_editor_property('asset_import_data').extract_filenames())
    if len(sources)!=1 or Path(sources[0]).resolve()!=(root/'data/derived/noaa_cudem_9428/bay_seabed_10m.fbx').resolve():raise RuntimeError('Existing seabed has an unexpected source')
    if unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).get_number_verts(seabed,0)<100000:raise RuntimeError('Existing seabed has unexpected geometry')
for name in ('L_BeachPreview','L_BeachMorning'):
    if not levels.load_level('/Game/GeneratedLocal/Maps/'+name):raise RuntimeError('Cannot preflight '+name)
    aa=actors.get_all_level_actors()
    if any(isinstance(a,unreal.WaterZone) or isinstance(a,unreal.WaterBodyOcean) for a in aa):raise RuntimeError('Native water already exists in '+name)
    if len([a for a in aa if a.get_actor_label()=='Ocean plane - datum and material approximation'])!=1:raise RuntimeError('Missing original ocean in '+name)
runpy.run_path(str(root/'unreal/update_native_ocean_information.py'))
tools=unreal.AssetToolsHelpers.get_asset_tools()
def import_mesh(source,folder,name,mesh=False):
    if not mesh or assets.does_asset_exist(folder+'/'+name):raise RuntimeError('Unexpected import request')
    task=unreal.AssetImportTask();task.filename=str(root/source);task.destination_path=folder;task.destination_name=name;task.automated=True;task.save=True
    options=unreal.FbxImportUI();options.import_materials=False;options.import_textures=False;options.static_mesh_import_data.auto_generate_collision=False;task.options=options
    tools.import_asset_tasks([task]);asset=assets.load_asset(folder+'/'+name)
    if not asset:raise RuntimeError('Seabed import failed')
    return asset
create=runpy.run_path(str(root/'unreal/create_native_ocean.py'))['create_native_ocean']
for name in ('L_BeachPreview','L_BeachMorning'):
    if not levels.load_level('/Game/GeneratedLocal/Maps/'+name):raise RuntimeError('Cannot load '+name)
    create(root,import_mesh,seabed)
    seabed=assets.load_asset(seabed_path)
    if not seabed or not levels.save_current_level():raise RuntimeError('Cannot save '+name)
    print('MAIN_NATIVE_OCEAN_SAVED',name)
