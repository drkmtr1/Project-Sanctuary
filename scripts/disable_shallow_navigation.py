from pathlib import Path
h=Path('scripts/compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0];exec(h.replace('RebuildCheck9','RebuildCheck32'))
execute("a=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors();c=next(x for x in a if x.get_actor_label()=='Shallow tapered trial').static_mesh_component;c.set_editor_property('can_ever_affect_navigation',False);print('NAV_DISABLED',c.get_editor_property('can_ever_affect_navigation'))")
