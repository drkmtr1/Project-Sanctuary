"""Sample synthetic walks across the west trial in the disposable candidate."""
from pathlib import Path
import json

h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
execute('''import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);aa=actors.get_all_level_actors()
bed=next(a for a in aa if a.get_actor_label()=='CUDEM seabed - provisional');m=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_WestRetainedBed');assert m;c=bed.static_mesh_component;mat=c.get_material(0);c.set_static_mesh(m);c.set_material(0,mat)
m=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_WestInlandTerrain');assert m
sand=next(a for a in aa if a.get_actor_label()=='SM_Beach_5m_Cutout').static_mesh_component.get_material(0)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary west inland terrain');c=a.static_mesh_component;c.set_static_mesh(m);c.set_material(0,sand);c.set_collision_profile_name('BlockAll')
''');time.sleep(5)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
output=ROOT/'reports/local/west-inland-frame-walk.json';routes={}
try:
 for name,x,y,dx,dy in [('east-end',-5500,111000,0,1),('middle',-15000,111000,0,1),('west',-40000,111000,0,1),('north-source-edge',-99000,-59000,0,-1)]:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True)");time.sleep(4)
  execute('''import unreal,time
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal._shore_p=unreal.GameplayStatics.get_player_character(w,0);unreal._shore_start=time.monotonic();unreal._shore_frames=[]
def _shore_tick(dt):
 p=unreal._shore_p;q=p.get_actor_location();t=time.monotonic()-unreal._shore_start
 if t<5:
  unreal._shore_frames.append({'t':t,'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()});p.add_movement_input(unreal.Vector(DX,DY,0),1,False)
unreal._shore_callback=unreal.register_slate_post_tick_callback(_shore_tick)
'''.replace('DX',str(dx)).replace('DY',str(dy)));time.sleep(5.5)
  execute("import json;unreal.unregister_slate_post_tick_callback(unreal._shore_callback);open("+repr(str(output))+",'w').write(json.dumps(unreal._shore_frames))")
  frames=json.loads(output.read_text());assert frames and abs(frames[0]['x']-x)<200 and abs(frames[0]['y']-y)<300,'Invalid spawn or reset'
  routes[name]=frames;print(name,'frames',len(frames),'airborne',sum(not a['grounded'] for a in frames),'distance_m',round(((frames[-1]['x']-frames[0]['x'])**2+(frames[-1]['y']-frames[0]['y'])**2)**.5/100,2),flush=True)
finally:
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
 output.write_text(json.dumps({'routes':routes,'limitation':'Slate post-tick samples with synthetic input; not physical input or proof between ticks.'},indent=2))
