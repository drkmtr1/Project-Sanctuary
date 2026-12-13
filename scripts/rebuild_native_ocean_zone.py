"""Rebuild native ocean render data after the zone has reached its final size."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute("aa=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors(); a=[x for x in aa if x.get_actor_label()=='Disposable native ocean']; assert len(a)==1; b=a[0].get_water_body_component(); b.call_method('FillWaterZoneWithOcean')")
print('Requested native ocean render-data rebuild')
