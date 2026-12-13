"""Spawn an unsaved official Water Body Ocean in a disposable static-mesh map."""
from pathlib import Path
import json
import unreal
root=Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'): raise RuntimeError('Use disposable project')
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
all_actors=actors.get_all_level_actors()
if any(isinstance(a,unreal.LandscapeProxy) for a in all_actors): raise RuntimeError('This test assumes no Landscape')
if any(isinstance(a,unreal.WaterBodyOcean) or isinstance(a,unreal.WaterZone) for a in all_actors): raise RuntimeError('Existing native water; refusing duplicate')
old=[a for a in all_actors if a.get_actor_label()=='Ocean plane - datum and material approximation']
if len(old)!=1: raise RuntimeError('Expected one existing ocean')
old[0].set_actor_hidden_in_game(True)
zone=actors.spawn_actor_from_class(unreal.WaterZone,unreal.Vector(14500,-4000,82.5)); zone.set_actor_label('Disposable native ocean zone')
zone.set_editor_property('zone_extent',unreal.Vector2D(50000,50000))
zone.set_editor_property('render_target_resolution',unreal.IntPoint(1024,1024))
ocean=actors.spawn_actor_from_class(unreal.WaterBodyOcean,unreal.Vector(14500,-3900,82.5)); ocean.set_actor_label('Disposable native ocean')
ocean.set_actor_enable_collision(False)
body=ocean.get_water_body_component(); body.set_editor_property('affects_landscape',False); body.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION); body.set_water_zone_override(zone)
spline=ocean.get_water_spline(); spline.clear_spline_points(False)
for p in ((-50,-50,0),(50,-50,0),(50,50,0),(-50,50,0)):
    spline.add_spline_point(unreal.Vector(*p),unreal.SplineCoordinateSpace.LOCAL,False)
for i in range(4): spline.set_spline_point_type(i,unreal.SplinePointType.LINEAR,False)
spline.set_closed_loop(True,True)
if hasattr(spline,'k2_synchronize_and_broadcast_data_change'): spline.k2_synchronize_and_broadcast_data_change()
body.set_editor_property('ocean_extents',unreal.Vector2D(50000,50000))
report={'zone_extent':[50000,50000],'resolution':[1024,1024],'collision':str(body.get_collision_enabled()),'spline_points':spline.get_number_of_spline_points(),'material':str(body.get_water_material()),'waves':str(body.get_water_waves()),'water_info':str(body.get_editor_property('water_info_material')),'sync_method_exposed':hasattr(spline,'k2_synchronize_and_broadcast_data_change'),'limits':'Unsaved visual-only native ocean test; depth, water-info and terrain support are unverified.'}
out=root/'reports/local/native-ocean-setup.json'; out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8'); print('NATIVE_OCEAN_TRIAL',report)
