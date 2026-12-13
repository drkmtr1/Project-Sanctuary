"""Inspect disposable seabed actor bounds and location for sanity checking."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
out=ROOT/'reports/local/native-seabed-bounds.json'
execute("import json; a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Disposable CUDEM seabed'); p=a.get_actor_location(); c,e=a.get_actor_bounds(False); open("+repr(str(out))+",'w').write(json.dumps({'actor':[p.x,p.y,p.z],'center':[c.x,c.y,c.z],'extent':[e.x,e.y,e.z]},indent=2))")
print(out.read_text())
