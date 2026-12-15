"""Inspect the unresolved northern source edge of the west terrain trial."""
from pathlib import Path
import json

h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
execute('''import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);aa=actors.get_all_level_actors()
bed=next(a for a in aa if a.get_actor_label()=='CUDEM seabed - provisional');m=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_WestRetainedBed');assert m;c=bed.static_mesh_component;mat=c.get_material(0);c.set_static_mesh(m);c.set_material(0,mat)
m=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_WestInlandTerrain');assert m;sand=next(a for a in aa if a.get_actor_label()=='SM_Beach_5m_Cutout').static_mesh_component.get_material(0)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary west inland terrain');c=a.static_mesh_component;c.set_static_mesh(m);c.set_material(0,sand);c.set_collision_profile_name('BlockAll')
''');time.sleep(5)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
try:
 for name,x,y,yaw in [('north',-99000,-59000,-90),('northwest',-104000,-69000,-90),('along',-97000,-61000,180)]:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-14,yaw={yaw},roll=0));unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime 20')");time.sleep(5)
  pose=ROOT/'reports/local/west-source-edge-pose.json';execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(pose))+",'w').write(json.dumps({'x':q.x,'y':q.y,'grounded':p.character_movement.is_moving_on_ground()}))")
  p=json.loads(pose.read_text());assert p['grounded'] and abs(p['x']-x)<200 and abs(p['y']-y)<200,f'Invalid pose {p}'
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1280});images=[a for a in r['result']['content'] if a.get('type')=='image'];assert len(images)==1
  (ROOT/f'reports/local/west-source-edge-{name}.png').write_bytes(base64.b64decode(images[0]['data']));print('CAPTURED',name,flush=True)
finally:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
