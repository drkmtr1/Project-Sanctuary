"""Find ground and gaps near the experimental floor and native-ocean boundary."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck36'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
out=ROOT/'reports/local/lanikai-outer-boundary-traces.json'
code='''
import json,unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world();rows=[]
for x in (127000,129000,131000,133000):
 for y in range(46000,65001,200):
  h=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(x,y,3000),unreal.Vector(x,y,-5000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True)
  d=h.to_dict() if h else None;a=d['hit_actor'] if d else None
  rows.append({'x_cm':x,'y_cm':y,'z_cm':round(d['location'].z,1) if d else None,'actor':a.get_actor_label() if a else None})
open(OUT,'w').write(json.dumps({'samples':rows,'limitation':'Selected static collision traces; ocean is noncolliding and visual diagnosis is separate.'},indent=2))
'''.replace('OUT',repr(str(out)))
execute(code)
for x in (127000,129000,131000,133000):
 rows=[r for r in json.loads(out.read_text())['samples'] if r['x_cm']==x and r['z_cm'] is not None]
 print(x,rows[:1],flush=True)
