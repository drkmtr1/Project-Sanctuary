"""Trace four shore-to-water transects in the disposable Lanikai map."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck35'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
time.sleep(6)
out=ROOT/'reports/local/lanikai-dark-seam-transects.json'
code='''
import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world();rows=[]
for x,center in ((118000,38600),(119500,39100),(121800,40600),(123900,42200)):
 for y in range(center-2000,center+1201,100):
  hit=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(x,y,3000),unreal.Vector(x,y,-5000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True)
  d=hit.to_dict() if hit else None;a=d['hit_actor'] if d else None
  rows.append({'x_cm':x,'y_cm':y,'z_cm':round(d['location'].z,2) if d else None,'actor':a.get_actor_label() if a else None})
open(OUT,'w').write(json.dumps({'samples':rows,'limitation':'Static 1 m collision transects in disposable editor; water itself is noncolliding and visual appearance needs separate verification.'},indent=2))
'''.replace('OUT',repr(str(out)))
execute(code)
for row in json.loads(out.read_text())['samples']:
 if row['x_cm']==119500:print(row,flush=True)
