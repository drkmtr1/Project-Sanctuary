"""List existing disposable-map mesh labels to identify terrain components."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
out=ROOT/'reports/local/native-ocean-terrain-candidates.json'
execute("import json; aa=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors(); rows=[{'label':a.get_actor_label(),'mesh':str(a.static_mesh_component.get_editor_property('static_mesh'))} for a in aa if isinstance(a,unreal.StaticMeshActor) and a.static_mesh_component.get_editor_property('static_mesh')]; open("+repr(str(out))+",'w').write(json.dumps(rows,indent=2))")
print(out.read_text(encoding='utf-8'))
