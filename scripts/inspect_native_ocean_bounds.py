"""Record actual native ocean and zone bounds in the disposable scene."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
out=ROOT/'reports/local/native-ocean-bounds.json'
code="""import unreal,json
aa=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors(); z=next(x for x in aa if x.get_actor_label()=='Disposable native ocean zone'); a=next(x for x in aa if x.get_actor_label()=='Disposable native ocean'); b=a.get_water_body_component()
p=z.get_actor_location(); e=z.get_editor_property('zone_extent'); q=b.get_editor_property('ocean_extents'); c,r=a.get_actor_bounds(False)
data={'zone_location':[p.x,p.y,p.z],'zone_extent':[e.x,e.y],'ocean_extent':[q.x,q.y],'actor_bounds_center':[c.x,c.y,c.z],'actor_bounds_extent':[r.x,r.y,r.z]}
for key in ('saved_zone_location','center_on_water_zone'):
 try:
  v=b.get_editor_property(key);data[key]=[v.x,v.y] if hasattr(v,'x') else v
 except Exception as exc:data[key]=str(exc)
open(OUT,'w').write(json.dumps(data,indent=2))
""".replace('OUT',repr(str(out)))
execute(code); print(out.read_text())
