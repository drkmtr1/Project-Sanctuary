"""Save the native-ocean candidate only in an explicitly backed-up .local project."""
from pathlib import Path
import runpy
import unreal
root=Path(__file__).resolve().parents[1]
project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
if not project.is_relative_to(root/'.local'):raise RuntimeError('Use a disposable project')
backup=root/'.local/native-ocean-rebuild29-backup-20261212'
if project.name!='RebuildCheck29' or not all((backup/(name+'.umap')).is_file() for name in ('L_BeachPreview','L_BeachMorning')):raise RuntimeError('Expected matching map backups')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem); actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
seabed=assets.load_asset('/Game/GeneratedLocal/NOAA/SM_NativeSeabed_Trial')
if not seabed or not assets.save_loaded_asset(seabed,False):raise RuntimeError('Cannot save disposable seabed mesh')
for name in ('L_BeachPreview','L_BeachMorning'):
    if not levels.load_level('/Game/GeneratedLocal/Maps/'+name):raise RuntimeError('Cannot load '+name)
    if any(a.get_actor_label()=='Disposable native ocean' for a in actors.get_all_level_actors()):raise RuntimeError('Candidate already installed')
for name in ('L_BeachPreview','L_BeachMorning'):
    if not levels.load_level('/Game/GeneratedLocal/Maps/'+name):raise RuntimeError('Cannot load '+name)
    for script in ('test_native_ocean_trial.py','add_native_water_terrain_trial.py','tune_native_waves_trial.py'):
        runpy.run_path(str(root/'unreal'/script))
    aa=actors.get_all_level_actors(); zone=next(a for a in aa if a.get_actor_label()=='Disposable native ocean zone'); ocean=next(a for a in aa if a.get_actor_label()=='Disposable native ocean'); body=ocean.get_water_body_component()
    zone.set_actor_location(unreal.Vector(60000,10000,82.5),False,True); zone.set_editor_property('zone_extent',unreal.Vector2D(140000,90000)); zone.set_editor_property('render_target_resolution',unreal.IntPoint(2048,1024)); body.set_editor_property('ocean_extents',unreal.Vector2D(140000,90000)); body.call_method('FillWaterZoneWithOcean')
    floor=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0)); floor.set_actor_label('Disposable CUDEM seabed'); floor.static_mesh_component.set_static_mesh(seabed); floor.static_mesh_component.set_collision_profile_name('NoCollision'); floor.static_mesh_component.set_cast_shadow(False)
    sand=assets.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx'); assert sand; floor.static_mesh_component.set_material(0,sand)
    sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem); handles=sub.k2_gather_subobject_data_for_instance(floor); assert handles; sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=handles[0],new_class=unreal.WaterTerrainComponent))
    if len(floor.get_components_by_class(unreal.WaterTerrainComponent))!=1:raise RuntimeError('Seabed marker missing')
    body.call_method('FillWaterZoneWithOcean')
    if not levels.save_current_level():raise RuntimeError('Cannot save '+name)
    print('DISPOSABLE_NATIVE_OCEAN_SAVED',name)
