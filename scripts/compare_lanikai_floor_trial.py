"""Capture disposable gameplay with smoothed terrain and a candidate floor."""
from pathlib import Path
import sys
walk='--walk' in sys.argv
morning='--morning' in sys.argv
wide='--wide-ends' in sys.argv
refresh='--refresh-water' in sys.argv
ends='--ends' in sys.argv
path=Path(__file__).with_name('compare_lanikai_smooth_trial.py')
source=path.read_text(encoding='utf-8')
tag=('Wide' if wide else 'Floor')+('Ends' if ends else 'Morning' if morning else 'Walk' if walk else 'AB')+('Refresh' if refresh else '')
source=source.replace("'Trial_'+stem", "'Trial_"+tag+"_'+stem").replace('/NOAA/Trial_', '/NOAA/Trial_'+tag+'_')
insert='''
floor_code="""
import unreal
from pathlib import Path
root=Path(ROOT)
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);tools=unreal.AssetToolsHelpers.get_asset_tools();actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
path='/Game/GeneratedLocal/NOAA/Trial_TAG_LanikaiShallowFloor'
if assets.does_asset_exist(path):raise RuntimeError('Refusing to replace trial asset')
task=unreal.AssetImportTask();task.set_editor_property('filename',str(root/'data/derived/noaa_10335_lanikai_shallow_floor_experiment/lanikai_shallow_floor.fbx'));task.set_editor_property('destination_path','/Game/GeneratedLocal/NOAA');task.set_editor_property('destination_name','Trial_TAG_LanikaiShallowFloor');task.set_editor_property('automated',True);task.set_editor_property('save',False)
options=unreal.FbxImportUI();options.set_editor_property('import_materials',False);options.set_editor_property('import_textures',False);options.static_mesh_import_data.set_editor_property('auto_generate_collision',False);task.set_editor_property('options',options)
tools.import_asset_tasks([task]);mesh=assets.load_asset(path)
if not mesh:raise RuntimeError('Floor import failed')
mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Lanikai shallow floor trial');c=a.static_mesh_component;c.set_static_mesh(mesh);c.set_material(0,assets.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx'));c.set_collision_profile_name('BlockAll');c.set_cast_shadow(False)
""".replace('ROOT',repr(str(ROOT)))
execute(floor_code)
'''
insert=insert.replace('TAG',tag)
if wide:insert=insert.replace('noaa_10335_lanikai_shallow_floor_experiment','noaa_10335_lanikai_shallow_floor_wide_ends_experiment')
if refresh:
    insert += '''\nexecute("a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Native ocean - provisional'); c=a.get_water_body_component(); c.call_method('FillWaterZoneWithOcean'); c.call_method('FillWaterZoneWithOcean')")\n'''
source=source.replace('time.sleep(3)\nexecute(',insert+'\ntime.sleep(3)\nexecute(')
source=source.replace('user-shore-triangle-smooth-pie-', 'user-shore-triangle-floor-pie-')
if wide:source=source.replace('user-shore-triangle-floor-pie-', 'user-shore-triangle-wide-pie-')
if morning:
    source=source.replace('L_BeachPreview','L_BeachMorning').replace('-pie-', '-morning-pie-')
if refresh:source=source.replace('-pie-', '-refresh-pie-')
if ends:
    source=source.replace('((117323,39000),(119500,39100),(121800,40600))','((114500,35500),(115500,36500),(124500,42800),(125500,43800))').replace('-pie-', '-ends-pie-')
if walk:
    walk_code='''
 import threading
 out=ROOT/'reports/local/lanikai-floor-walk-state.json'; samples=[];errors=[]
 h2,_=send({'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'Sanctuary-lanikai-walk','version':'1'}}}); session2=h2['Mcp-Session-Id']
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(119500,39800,500),False,True);unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=0,yaw=-90,roll=0))");time.sleep(2)
 def hold():
  try: send({'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'call_tool','arguments':{'toolset_name':'InputToolset.InputToolset','tool_name':'ApplyInput','arguments':{'request':{'entries':[{'key':{'keyName':'W'},'value':{'x':1,'y':0,'z':0}}],'durationSeconds':8}}}}},session2)
  except Exception as e: errors.append(str(e))
 worker=threading.Thread(target=hold);worker.start()
 for i in range(8):
  time.sleep(1);execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(out))+",'w').write(json.dumps({'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()}))");samples.append(json.loads(out.read_text()))
 worker.join();(ROOT/'reports/local/lanikai-floor-walk-trial.json').write_text(json.dumps({'samples':samples,'errors':errors,'limitation':'Eight sampled points on one synthetic route; not continuous grounding or full-coast coverage.'},indent=2));print('WALK',samples,errors,flush=True)
'''
    source=source.replace('try:\n for x,y', 'try:\n'+walk_code+'\n for x,y')
exec(compile(source,str(path),'exec'))
