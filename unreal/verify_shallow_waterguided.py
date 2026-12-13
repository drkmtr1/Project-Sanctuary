"""Verify reloaded water-guided shallow candidate in both disposable maps."""
from pathlib import Path
import json,unreal
root=Path(__file__).resolve().parents[1]
project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
if project!=(root/'unreal/Sanctuary').resolve() and not project.is_relative_to(root/'.local'):raise RuntimeError('Unexpected project')
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);result={}
for name in ('L_BeachPreview','L_BeachMorning'):
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+name):raise RuntimeError('Load failed')
 aa=actors.get_all_level_actors();x=[v for v in aa if v.get_actor_label()=='Shallow waterguided trial'];old=[v for v in aa if v.get_actor_label()=='SM_Shore_Gap_CUDEM_Provisional']
 if len(x)!=1 or len(old)!=1:raise RuntimeError('Missing candidate')
 c=x[0].static_mesh_component;m=c.get_editor_property('static_mesh');nav=c.get_editor_property('can_ever_affect_navigation')
 if old[0].get_actor_enable_collision() or not x[0].get_actor_enable_collision() or nav:raise RuntimeError('Unexpected collision or navigation state')
 result[name]={'mesh':m.get_name(),'collision':str(c.get_collision_profile_name()),'old_collision_enabled':old[0].get_actor_enable_collision(),'navigation_enabled':nav,'material':c.get_material(0).get_name()}
(root/('reports/local/shallow-waterguided-'+project.name.lower()+'-reload.json')).write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print('WATERGUIDED_RELOAD_OK')
