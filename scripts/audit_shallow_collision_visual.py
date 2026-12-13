"""Compare candidate collision with the underlying visible seabed at sample points."""
from pathlib import Path
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('RebuildCheck9','RebuildCheck32'))
out=ROOT/'reports/local/shallow-collision-visual-audit.json'
code='''import unreal,json
A=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors();w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world();floor=next(x for x in A if x.get_actor_label()=='CUDEM seabed - provisional');new=next(x for x in A if x.get_actor_label()=='Shallow capped trial');old=next(x for x in A if x.get_actor_label()=='SM_Shore_Gap_CUDEM_Provisional');c=floor.static_mesh_component;m=c.get_editor_property('static_mesh');b=m.get_editor_property('body_setup');previous=b.get_editor_property('collision_trace_flag');b.set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
def trace(x,y):
 h=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(x,y,3000),unreal.Vector(x,y,-5000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True);d=h.to_dict() if h else None
 return {'z_cm':round(d['location'].z,1),'actor':d['hit_actor'].get_actor_label()} if d and d['blocking_hit'] and d['hit_actor'] else None
rows=[]
try:
 for x,ys in [(14500,[-5500,-6500,-7500,-8500,-9500]),(19000,[-1500,-2500,-3500,-4500,-5500])]:
  for y in ys:
   new.set_actor_enable_collision(True);old.set_actor_enable_collision(False);c.set_collision_profile_name('NoCollision');collision=trace(x,y)
   new.set_actor_enable_collision(False);old.set_actor_enable_collision(True);c.set_collision_profile_name('BlockAll');visual=trace(x,y)
   rows.append({'x':x,'y':y,'collision':collision,'visual_source':visual,'difference_cm':round(collision['z_cm']-visual['z_cm'],1) if collision and visual else None})
finally:
 new.set_actor_enable_collision(True);old.set_actor_enable_collision(False);c.set_collision_profile_name('NoCollision');b.set_editor_property('collision_trace_flag',previous)
open(OUT,'w').write(json.dumps({'samples':rows,'limitation':'Collision traces of source meshes, not direct visibility or continuous coverage. The water shader affects the visual result.'},indent=2));print('SHALLOW_VISUAL_AUDIT',rows)
'''.replace('OUT',repr(str(out)))
execute(code);print(out.read_text())
