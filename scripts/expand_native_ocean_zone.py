"""Expand the unsaved native-water test zone to include the Lanikai view."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
execute("aa=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors(); zones=[a for a in aa if a.get_actor_label()=='Disposable native ocean zone']; oceans=[a for a in aa if a.get_actor_label()=='Disposable native ocean']; assert len(zones)==len(oceans)==1; z=zones[0]; b=oceans[0].get_water_body_component(); m=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).load_asset('/Water/Materials/WaterSurface/Water_Material_Ocean'); assert m; b.set_water_material(m); z.set_actor_location(unreal.Vector(60000,10000,82.5),False,True); z.set_editor_property('zone_extent',unreal.Vector2D(140000,90000)); z.set_editor_property('render_target_resolution',unreal.IntPoint(2048,1024)); b.set_editor_property('ocean_extents',unreal.Vector2D(140000,90000))")
print('Expanded disposable zone; graphical coverage and performance unverified')
