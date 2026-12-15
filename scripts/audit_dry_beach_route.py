"""Check candidate straight walking corridors using editor visibility traces."""
from pathlib import Path
import json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')");time.sleep(5)
out=ROOT/'reports/local/dry-beach-route-audit.json'
execute('''import unreal,json
w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world();rows=[]
for n in (-120,-80,-40,0,40,80):
 for e in range(180,291,10):
  h=unreal.SystemLibrary.line_trace_single(w,unreal.Vector(e*100,-n*100,10000),unreal.Vector(e*100,-n*100,-5000),unreal.TraceTypeQuery.ECC_VISIBILITY,True,[],unreal.DrawDebugTrace.NONE,True);d=h.to_dict() if h else None;pt=d['location'] if d and d['blocking_hit'] else None;a=d['hit_actor'] if pt else None
  rows.append({'east_m':e,'north_m':n,'z_m':pt.z/100 if pt else None,'actor':a.get_actor_label() if a else None})
open(OUT,'w').write(json.dumps(rows,indent=2))
'''.replace('OUT',repr(str(out))))
rows=json.loads(out.read_text())
for n in (-120,-80,-40,0,40,80):
 r=[x for x in rows if x['north_m']==n];z=[x['z_m'] for x in r if x['z_m'] is not None]
 print('north',n,'hits',len(z),'min_m',round(min(z),2) if z else None,'max_m',round(max(z),2) if z else None,flush=True)
