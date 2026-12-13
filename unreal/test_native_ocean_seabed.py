"""Add existing source-supported CUDEM seabed to the disposable native trial.

The seabed uses local MSL rather than the land DEM's NAVD88; this is not a
validated datum conversion or complete bathymetry. No collision is added.
"""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'):raise RuntimeError('Use disposable project')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem); actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
path='/Game/GeneratedLocal/NOAA/SM_NativeSeabed_Trial'
if assets.does_asset_exist(path) or any(a.get_actor_label()=='Disposable CUDEM seabed' for a in actors.get_all_level_actors()):raise RuntimeError('Refusing to overwrite seabed trial')
source=root/'data/derived/noaa_cudem_9428/bay_seabed_10m.fbx'
if not source.is_file():raise RuntimeError('Missing previously generated CUDEM seabed')
task=unreal.AssetImportTask(); task.filename=str(source); task.destination_path='/Game/GeneratedLocal/NOAA'; task.destination_name='SM_NativeSeabed_Trial'; task.automated=True; task.save=False
options=unreal.FbxImportUI(); options.import_materials=False; options.import_textures=False; options.static_mesh_import_data.auto_generate_collision=False; task.options=options
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]); mesh=assets.load_asset(path)
if not mesh:raise RuntimeError('Seabed import failed')
actor=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0)); actor.set_actor_label('Disposable CUDEM seabed')
actor.static_mesh_component.set_static_mesh(mesh); actor.static_mesh_component.set_collision_profile_name('NoCollision'); actor.static_mesh_component.set_cast_shadow(False)
sand=assets.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx')
if not sand:raise RuntimeError('Missing existing sand material')
actor.static_mesh_component.set_material(0,sand)
sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem); handles=sub.k2_gather_subobject_data_for_instance(actor)
if not handles:raise RuntimeError('Missing actor handle')
sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=handles[0],new_class=unreal.WaterTerrainComponent))
if len(actor.get_components_by_class(unreal.WaterTerrainComponent))!=1:raise RuntimeError('Missing water terrain marker')
print('CUDEM_SEABED_TRIAL_READY; no collision, source-coverage only, datum unaligned')
