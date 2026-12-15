"""Reopen and verify both saved combined shoreline trial maps."""
from pathlib import Path
import json
h=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(h.replace('.local/RebuildCheck9/RebuildCheck9.uproject','.local/ProductionCheckE462/Sanctuary.uproject'))
out=ROOT/'reports/local/combined-disposable-verification.json'
execute('''import unreal,json
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);rows={}
expected={'SM_Shore_1m_Provisional':'SM_SharedShoreBlendTrial','Shallow waterguided trial':'SM_SharedFillBlendTrial','SM_Coast_1m_Provisional':'SM_SharedCoastBlendTrial','SM_E462_FarVisible':'SM_SharedToeBlendTrial','CUDEM seabed - provisional':'Trial_LanikaiRetainedBedCoast','Combined shoreline replacement':'Trial_LanikaiBedReplacementCoast'}
for level in ('L_BeachPreview','L_BeachMorning'):
 if not levels.load_level('/Game/GeneratedLocal/Maps/'+level):raise RuntimeError('Cannot reopen '+level)
 aa=actors.get_all_level_actors();row={}
 for label,name in expected.items():
  matches=[a for a in aa if a.get_actor_label()==label]
  if len(matches)!=1:raise RuntimeError('Actor count '+label)
  c=matches[0].static_mesh_component;m=c.get_editor_property('static_mesh');path=m.get_path_name() if m else None
  if not path or name not in path:raise RuntimeError('Wrong mesh '+label+' '+str(path))
  row[label]={'mesh':path,'collision_profile':str(c.get_collision_profile_name()),'collision_type':str(m.get_editor_property('body_setup').get_editor_property('collision_trace_flag'))}
 if row['Combined shoreline replacement']['collision_profile']!='BlockAll':raise RuntimeError('Replacement collision profile wrong')
 rows[level]=row
open(OUT,'w').write(json.dumps(rows,indent=2));print('COMBINED_VERIFIED')
'''.replace('OUT',repr(str(out))))
rows=json.loads(out.read_text());print('Verified maps:',', '.join(rows))
