"""Inventory rendered static-mesh actors in the copied v44 map for mask audits."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(6)
out=ROOT/'reports/local/v44-rendered-terrain-actors.json'
execute('''import unreal,json
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);rows=[]
for a in actors.get_all_level_actors():
 if not isinstance(a,unreal.StaticMeshActor):continue
 c=a.static_mesh_component;mesh=c.get_editor_property('static_mesh');loc=a.get_actor_location();rot=a.get_actor_rotation();scale=a.get_actor_scale3d();center,extent=a.get_actor_bounds(False)
 rows.append({'label':a.get_actor_label(),'mesh':mesh.get_path_name() if mesh else None,'visible':c.is_visible(),'hidden_editor':a.is_hidden_ed(),'hidden_in_game':a.get_editor_property('hidden'),'location_cm':[loc.x,loc.y,loc.z],'rotation_deg':[rot.pitch,rot.yaw,rot.roll],'scale':[scale.x,scale.y,scale.z],'center_cm':[center.x,center.y,center.z],'extent_cm':[extent.x,extent.y,extent.z]})
open(OUT,'w').write(json.dumps(rows,indent=2))
'''.replace('OUT',repr(str(out))))
print('INVENTORY',out)
