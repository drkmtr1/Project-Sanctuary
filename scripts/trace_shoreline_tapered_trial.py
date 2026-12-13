"""Sample beach-to-water collision transects in a disposable reconstructed scene."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck32'))
out=ROOT/'reports/local/shoreline-collision-transects-tapered-trial.json'
code='''import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); rows=[]
for x in (8000,14500,19000,25000):
 for y in range(3000,-14001,-200):
  hit=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(x,y,3000),unreal.Vector(x,y,-5000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True)
  d=hit.to_dict() if hit else None
  rows.append({'x_cm':x,'y_cm':y,'z_cm':round(d['location'].z,2) if d else None,'actor':d['hit_actor'].get_actor_label() if d and d['hit_actor'] else None})
open(OUT,'w').write(json.dumps({'water_z_cm':82.5,'samples':rows,'limitation':'Vertical collision traces at selected coordinates only; not surveyed bathymetry or an actual walk.'},indent=2))
'''.replace('OUT',repr(str(out)))
execute(code)
r=json.loads(out.read_text());print('Samples:',len(r['samples']))
for x in (8000,14500,19000,25000):
 a=[v for v in r['samples'] if v['x_cm']==x];print(x,[(v['y_cm'],v['z_cm'],v['actor']) for v in a if v['z_cm'] is None or abs(v['z_cm']-82.5)<45][:15])
