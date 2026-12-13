"""Trace possible near-water terrain at the Lanikai viewpoint in a disposable editor."""
from pathlib import Path

header = Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9', 'RebuildCheck35'))
out = ROOT / 'reports/local/user-shore-triangle-traces.json'
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
time.sleep(8)
code = '''
import json, unreal
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
rows=[]
for x in range(118000,126001,200):
 for y in range(38000,45001,200):
  hit=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(x,y,1000),unreal.Vector(x,y,-1000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True)
  if hit:
   d=hit.to_dict(); z=d['location'].z; a=d['hit_actor']
   if 65 <= z <= 105: rows.append({'x_cm':x,'y_cm':y,'z_cm':round(z,2),'actor':a.get_actor_label() if a else None})
open(OUT,'w').write(json.dumps({'samples':rows,'limitation':'2 m collision grid, approximate Lanikai area; does not identify exact screenshot pixels or water surface phase.'},indent=2))
'''.replace('OUT', repr(str(out)))
execute(code)
print('near-water samples:', len(json.loads(out.read_text())['samples']))
