"""Compare the trial waterline at fixed wave phases and without the water pass."""
from pathlib import Path
import sys

helper=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(helper.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
level='L_BeachMorning' if '--morning' in sys.argv else 'L_BeachPreview'
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/"+level+"')");time.sleep(5)
execute('''import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
bed=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='CUDEM seabed - provisional');material=bed.static_mesh_component.get_material(0)
retained=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_LanikaiRetainedBedClearance');replacement=assets.load_asset('/Game/GeneratedLocal/NOAA/Trial_LanikaiBedReplacementClearance')
if not retained or not replacement:raise RuntimeError('Import trial first using compare_lanikai_bed_replacement.py --clearance')
bed.static_mesh_component.set_static_mesh(retained);bed.static_mesh_component.set_material(0,material)
a=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));a.set_actor_label('Temporary Lanikai bed replacement');c=a.static_mesh_component;c.set_static_mesh(replacement);c.set_material(0,material);c.set_collision_profile_name('BlockAll')
'''.replace('Trial_LanikaiRetainedBedClearance','Trial_LanikaiRetainedBedCoast' if '--combined' in sys.argv else 'Trial_LanikaiRetainedBedMulti' if '--multi-gap' in sys.argv else 'Trial_LanikaiRetainedBedSeam' if '--seam-blend' in sys.argv else 'Trial_LanikaiRetainedBedClearance').replace('Trial_LanikaiBedReplacementClearance','Trial_LanikaiBedReplacementCoast' if '--combined' in sys.argv else 'Trial_LanikaiBedReplacementMulti' if '--multi-gap' in sys.argv else 'Trial_LanikaiBedReplacementSeam' if '--seam-blend' in sys.argv else 'Trial_LanikaiBedReplacementClearance'));time.sleep(5)
if '--combined' in sys.argv:
 execute('''import unreal
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
items=[('SM_Shore_1m_Provisional','SM_SharedShoreBlendTrial'),('Shallow waterguided trial','SM_SharedFillBlendTrial'),('SM_Coast_1m_Provisional','SM_SharedCoastBlendTrial'),('SM_E462_FarVisible','SM_SharedToeBlendTrial')]
for label,name in items:
 a=next(a for a in actors.get_all_level_actors() if a.get_actor_label()==label);mesh=assets.load_asset('/Game/GeneratedLocal/NOAA/'+name)
 if not mesh:raise RuntimeError('Missing shared seam mesh')
 a.static_mesh_component.set_static_mesh(mesh)
''');time.sleep(5)
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()');time.sleep(9)
try:
 execute("unreal._lanikai_shadow_quality=unreal.SystemLibrary.get_console_variable_int_value('r.ShadowQuality')")
 position=(17600,-1900,400) if '--main' in sys.argv else (121300,41500,500) if '--east-gap' in sys.argv else (117323,37500,500)
 yaw=19 if '--main' in sys.argv else 0
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector("+','.join(map(str,position))+"),False,True);pc=unreal.GameplayStatics.get_player_controller(w,0);pc.set_control_rotation(unreal.Rotator(pitch=-20,yaw="+str(yaw)+",roll=0))");time.sleep(5)
 execute("import json;w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);q=p.get_actor_location();open("+repr(str(ROOT/'reports/local/lanikai-line-pose.json'))+",'w').write(json.dumps({'x':q.x,'y':q.y,'grounded':p.character_movement.is_moving_on_ground()}))")
 import json
 pose=json.loads((ROOT/'reports/local/lanikai-line-pose.json').read_text());assert pose['grounded'] and abs(pose['x']-position[0])<200 and abs(pose['y']-position[1])<200, f'Invalid capture pose {pose}'
 execute('''import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();pc=unreal.GameplayStatics.get_player_controller(w,0);width,height=pc.get_viewport_size();rows=[]
for u in (.615,.620,.625,.630,.635,.640,.645,.650,.655,.660):
 for v in (.55,.57,.59,.61,.63,.65,.67):
  start,direction=pc.deproject_screen_position_to_world(width*u,height*v);hit=unreal.SystemLibrary.line_trace_single(w,start,start+direction*100000,unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True);h=hit.to_dict() if hit else None;pt=h['location'] if h and h['blocking_hit'] else None;a=h['hit_actor'] if pt else None
  rows.append({'u':u,'v':v,'start_cm':[start.x,start.y,start.z],'direction':[direction.x,direction.y,direction.z],'hit_cm':[pt.x,pt.y,pt.z] if pt else None,'actor':a.get_actor_label() if a else None})
open(OUT,'w').write(json.dumps({'rays':rows,'limitation':'Visibility rays omit noncolliding terrain and are approximate screen projections.'},indent=2))
'''.replace('OUT',repr(str(ROOT/'reports/local/lanikai-line-rays.json'))))
 for tag,cmd in ([] if '--rays-only' in sys.argv else [(f'motion-{i:02d}','r.Water.OverrideWavesTime -1') for i in range(12)] if '--motion' in sys.argv else [('lighting-before','r.Water.OverrideWavesTime 20'),('lighting-no-shadows','r.ShadowQuality 0'),('lighting-unlit','viewmode unlit')] if '--lighting-only' in sys.argv else [('same-material-before','r.Water.OverrideWavesTime 20'),('same-material-after','material')] if '--material-only' in sys.argv else [('no-water','r.Water.SingleLayer 0'),('no-water-no-land-shadow',None)] if '--shadow-only' in sys.argv else [('phase0','r.Water.OverrideWavesTime 0'),('phase6','r.Water.OverrideWavesTime 6'),('phase20','r.Water.OverrideWavesTime 20'),('phase35','r.Water.OverrideWavesTime 35'),('no-water','r.Water.SingleLayer 0')]):
  if cmd=='material':execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();aa=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.Actor);land=next(a for a in aa if a.get_actor_label()=='SM_Lanikai_1m_Provisional');floor=next(a for a in aa if a.get_actor_label()=='Temporary Lanikai bed replacement');floor.static_mesh_component.set_material(0,land.static_mesh_component.get_material(0))")
  elif cmd:execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,"+repr(cmd)+")")
  else:execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();a=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w,unreal.Actor) if a.get_actor_label()=='SM_Lanikai_1m_Provisional');a.static_mesh_component.set_cast_shadow(False)")
  time.sleep(1 if '--motion' in sys.argv else 4)
  r=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':f'/Game/GeneratedLocal/Maps/UEDPIE_0_{level}.{level}'},'maxResolution':1280});images=[x for x in r['result']['content'] if x.get('type')=='image'];assert len(images)==1
  prefix='combined-main-motion' if '--combined' in sys.argv and '--main' in sys.argv else 'combined-lanikai-motion' if '--combined' in sys.argv else 'lanikai-east-line' if '--east-gap' in sys.argv else 'lanikai-line'
  (ROOT/f'reports/local/{prefix}-{level}-{tag}.png').write_bytes(base64.b64decode(images[0]['data']));print('CAPTURED',tag,flush=True)
finally:
 execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime -1');unreal.SystemLibrary.execute_console_command(w,'r.Water.SingleLayer 1');unreal.SystemLibrary.execute_console_command(w,'r.ShadowQuality '+str(unreal._lanikai_shadow_quality));unreal.SystemLibrary.execute_console_command(w,'viewmode lit');unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()")
