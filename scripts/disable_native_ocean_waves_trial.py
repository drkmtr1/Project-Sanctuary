"""Disable stock waves only in the unsaved native-ocean diagnostic."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute("a=[x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Disposable native ocean']; assert len(a)==1; a[0].set_water_waves(None)")
print('Disabled native waves in unsaved trial')
