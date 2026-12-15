"""Record per-editor-tick movement on the unsaved expanded shoreline trial."""
from pathlib import Path
import json
import sys

h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
execute('''import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
bed=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='CUDEM seabed - provisional');material=bed.static_mesh_component.get_material(0)
retained=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_LanikaiRetainedBedExpanded');replacement=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_LanikaiBedReplacementExpanded')
if not retained or not replacement:raise RuntimeError('Import trial first via compare_lanikai_bed_replacement.py --expanded-gaps')
bed.static_mesh_component.set_static_mesh(retained);bed.static_mesh_component.set_material(0,material)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary Lanikai bed replacement');c=a.static_mesh_component;c.set_static_mesh(replacement);c.set_material(0,material);c.set_collision_profile_name('BlockAll')
'''.replace('Trial_LanikaiRetainedBedExpanded','Trial_LanikaiRetainedBedCoast' if '--coast-gaps' in sys.argv else 'Trial_LanikaiRetainedBedExpanded').replace('Trial_LanikaiBedReplacementExpanded','Trial_LanikaiBedReplacementCoast' if '--coast-gaps' in sys.argv else 'Trial_LanikaiBedReplacementExpanded'));time.sleep(5)
if '--shared' in sys.argv:
 code='''import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
items=[('SM_Shore_1m_Provisional','SM_SharedShoreBlendTrial'),('Shallow waterguided trial','SM_SharedFillBlendTrial'),('SM_Coast_1m_Provisional','SM_SharedCoastBlendTrial'),('SM_E462_FarVisible','SM_SharedToeBlendTrial'),('SM_Lanikai_1m_Provisional','SM_SharedLanikaiBlendTrial'),('SM_Lanikai_Corner_Provisional','SM_SharedCornerBlendTrial')]
for label,name in items:
 a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()==label);mesh=assets.load_asset('/Game/GeneratedLocal/NOAA/'+name)
 if not mesh:raise RuntimeError('Import shared trial first')
 a.static_mesh_component.set_static_mesh(mesh)
'''
 if '--skip-lanikai' in sys.argv:code=code.replace(",('SM_Lanikai_1m_Provisional','SM_SharedLanikaiBlendTrial'),('SM_Lanikai_Corner_Provisional','SM_SharedCornerBlendTrial')",'')
 execute(code);time.sleep(5)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
output=ROOT/('reports/local/combined-no-lanikai-frame-walk.json' if '--skip-lanikai' in sys.argv else 'reports/local/combined-shore-frame-walk.json' if '--shared' in sys.argv else 'reports/local/coast-shore-frame-walk.json' if '--coast-gaps' in sys.argv else 'reports/local/expanded-shore-frame-walk.json');routes={}
try:
 paths=[('main-west',-13350,-17775),('main-far-west',-18850,-19275),('main-east',41150,12725),('main-far-east',43650,14225)] if '--coast-gaps' in sys.argv and '--lanikai-paths' not in sys.argv else [('west',110500,36600),('center',117323,39530),('east',124900,46900),('east-end',130000,59000)]
 for name,x,y in paths:
  execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True)");time.sleep(4)
  execute('''import unreal,time
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal._shore_p=unreal.GameplayStatics.get_player_character(w,0);unreal._shore_start=time.monotonic();unreal._shore_frames=[]
def _shore_tick(dt):
 p=unreal._shore_p;q=p.get_actor_location();t=time.monotonic()-unreal._shore_start
 if t<5:
  unreal._shore_frames.append({'t':t,'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()});p.add_movement_input(unreal.Vector(0,-1,0),1,False)
unreal._shore_callback=unreal.register_slate_post_tick_callback(_shore_tick)
''');time.sleep(5.5)
  execute("import json;unreal.unregister_slate_post_tick_callback(unreal._shore_callback);open("+repr(str(output))+",'w').write(json.dumps(unreal._shore_frames))")
  frames=json.loads(output.read_text());assert frames and abs(frames[0]['x']-x)<200 and abs(frames[0]['y']-y)<300,'Invalid spawn or reset'
  routes[name]=frames;print(name,'frames',len(frames),'airborne',sum(not a['grounded'] for a in frames),'metres',round((frames[0]['y']-frames[-1]['y'])/100,2),flush=True)
finally:
 execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
 output.write_text(json.dumps({'routes':routes,'limitation':'Slate post-tick samples, synthetic input; not physical-input, packaged performance or proof between frames.'},indent=2))
