"""Sample movement across the unsaved shared-shore candidate at four points."""
from pathlib import Path
import json,math,sys
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
all_groups='--all-groups' in sys.argv;baseline='--baseline' in sys.argv
if not baseline:execute("""import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
items=[('SM_Shore_1m_Provisional','/Game/GeneratedLocal/NOAA/SM_SharedShoreBlendTrial'),('Shallow waterguided trial','/Game/GeneratedLocal/NOAA/SM_SharedFillBlendTrial')]
if ALL:items += [('SM_Coast_1m_Provisional','/Game/GeneratedLocal/NOAA/SM_SharedCoastBlendTrial'),('SM_E462_FarVisible','/Game/GeneratedLocal/NOAA/SM_SharedToeBlendTrial'),('SM_Lanikai_1m_Provisional','/Game/GeneratedLocal/NOAA/SM_SharedLanikaiBlendTrial'),('SM_Lanikai_Corner_Provisional','/Game/GeneratedLocal/NOAA/SM_SharedCornerBlendTrial')]
for label,path in items:
 a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()==label);m=assets.load_asset(path)
 if not m:raise RuntimeError('Unsaved trial mesh missing')
 a.static_mesh_component.set_static_mesh(m)
o=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Native ocean - provisional');o.get_water_body_component().call_method('FillWaterZoneWithOcean');o.get_water_body_component().call_method('FillWaterZoneWithOcean')
""".replace('ALL',str(all_groups)));time.sleep(5)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
state=ROOT/'reports/local/shared-shore-walk-state.json';rows={}
try:
 routes=[('e176',17600,-1900,0,-1),('e250',25000,3110,0,-1),('e300',30000,5610,0,-1),('e350',35000,7410,0,-1)]
 if all_groups:routes += [('coast',55000,13900,.997564,-.069756),('lanikai',117323,39530,0,-1)]
 if '--lanikai-only' in sys.argv:routes=[r for r in routes if r[0]=='lanikai']
 for tag,x,y,dx,dy in routes:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True)");time.sleep(4)
  execute("import unreal,time;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal._shared_p=unreal.GameplayStatics.get_player_character(w,0);unreal._shared_start=time.monotonic();exec(\"def _shared_tick(dt):\\n if time.monotonic()-unreal._shared_start<5: unreal._shared_p.add_movement_input(unreal.Vector("+str(dx)+","+str(dy)+",0),1,False)\");unreal._shared_handle=unreal.register_slate_post_tick_callback(_shared_tick)")
  samples=[]
  try:
   for i in range(5):
    time.sleep(1);execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(state))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))");samples.append(json.loads(state.read_text()))
  finally:execute('unreal.unregister_slate_post_tick_callback(unreal._shared_handle)')
  rows[tag]=samples;distance=math.dist([samples[0]['x'],samples[0]['y']],[samples[-1]['x'],samples[-1]['y']])/100;print('WALK',tag,'grounded',sum(q['grounded'] for q in samples),'distance_m',round(distance,2),flush=True)
finally:
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
 (ROOT/('reports/local/shared-baseline-walk.json' if baseline else 'reports/local/shared-all-walk.json' if all_groups else 'reports/local/shared-shore-walk.json')).write_text(json.dumps({'routes':rows,'limitation':'Discrete synthetic input checkpoints, not continuous collision or physical keyboard.'},indent=2))
