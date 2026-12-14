"""Trace the existing disposable map around the sampled Lanikai fall.

Visibility traces identify collision surfaces, not capsule traversal or rendered
seabed. Run only against the explicitly checked disposable editor instance.
"""
from pathlib import Path
import json

helper = Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(helper.replace('.local/RebuildCheck9/RebuildCheck9.uproject', '.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
time.sleep(5)
output = ROOT / 'reports/local/lanikai-route-collision.json'
execute("""import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
rows=[]
for x in range(117000,117701,100):
 for y in range(36500,39001,100):
  h=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(x,y,3000),unreal.Vector(x,y,-5000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True)
  d=h.to_dict() if h else None
  rows.append({'x_cm':x,'y_cm':y,'z_cm':d['location'].z if d and d['blocking_hit'] else None})
open(OUTPUT,'w').write(json.dumps({'samples':rows,'limitations':'Visibility traces on a 1 m grid; not continuous capsule collision, water depth or rendered coverage.'},indent=2))
""".replace('OUTPUT',repr(str(output))))
data=json.loads(output.read_text())
missing=[p for p in data['samples'] if p['z_cm'] is None]
print('samples',len(data['samples']),'without visibility collision',len(missing))
print('route samples', [p for p in data['samples'] if p['x_cm']==117300 and 37000<=p['y_cm']<=38000])
