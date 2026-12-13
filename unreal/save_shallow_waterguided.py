"""Save the water-guided candidate only in the backed-up disposable project."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/RebuildCheck32').resolve():raise RuntimeError('Disposable only')
b=root/'.local/waterguided-tapered-map-backup'
if not all((b/(n+'.umap')).is_file() for n in ('L_BeachPreview','L_BeachMorning')):raise RuntimeError('Missing backups')
a=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors();candidate=[x for x in a if x.get_actor_label()=='Shallow waterguided trial'];old=[x for x in a if x.get_actor_label()=='SM_Shore_Gap_CUDEM_Provisional']
if len(candidate)!=1 or len(old)!=1 or old[0].get_actor_enable_collision():raise RuntimeError('Unexpected actors')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);m=candidate[0].static_mesh_component.get_editor_property('static_mesh')
if not assets.save_loaded_asset(m,False) or not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level():raise RuntimeError('Save failed')
print('WATERGUIDED_DISPOSABLE_SAVED')
