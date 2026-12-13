"""Save the vetted day-only shallow trial in a backed-up disposable project."""
from pathlib import Path
import unreal
root=Path(__file__).resolve().parents[1]
if Path(unreal.SystemLibrary.get_project_directory()).resolve()!=(root/'.local/RebuildCheck32').resolve():raise RuntimeError('Unexpected project')
if not (root/'.local/shallow-tapered-backup-20261213/L_BeachPreview.umap').is_file():raise RuntimeError('Missing backup')
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors();old=[a for a in actors if a.get_actor_label()=='SM_Shore_Gap_CUDEM_Provisional'];new=[a for a in actors if a.get_actor_label()=='Shallow tapered trial']
if len(old)!=1 or len(new)!=1 or old[0].get_actor_enable_collision():raise RuntimeError('Unexpected trial actors')
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);mesh=new[0].static_mesh_component.get_editor_property('static_mesh')
if not assets.save_loaded_asset(mesh,False):raise RuntimeError('Mesh save failed')
if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level():raise RuntimeError('Map save failed')
print('SAVED_DISPOSABLE_SHALLOW_DAY_TRIAL')
