"""Create a reproducible native ocean using the provisional local CUDEM seabed.

The seabed uses local MSL, while the land DEM uses NAVD88. This is an artistic
preview, not a datum transformation, a measured tide or a surveyed shoreline.
"""
from pathlib import Path
import unreal

def create_native_ocean(root, import_file, seabed=None):
    root=Path(root)
    project=Path(unreal.SystemLibrary.get_project_directory()).resolve()
    if project!=(root/'unreal/Sanctuary').resolve() and not project.is_relative_to(root/'.local'):raise RuntimeError('Unexpected project')
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    aa=actors.get_all_level_actors()
    if any(isinstance(a,unreal.LandscapeProxy) or isinstance(a,unreal.WaterZone) or isinstance(a,unreal.WaterBodyOcean) for a in aa):raise RuntimeError('Expected static terrain and no native water')
    old=[a for a in aa if a.get_actor_label()=='Ocean plane - datum and material approximation']
    if len(old)!=1:raise RuntimeError('Expected the previous ocean actor')
    if not (root/'data/derived/noaa_cudem_9428/bay_seabed_10m.fbx').is_file():raise RuntimeError('Missing provisional CUDEM seabed FBX')
    if seabed is None:
        seabed=import_file('data/derived/noaa_cudem_9428/bay_seabed_10m.fbx','/Game/GeneratedLocal/NOAA','SM_NativeSeabed_Provisional',mesh=True)
    old[0].set_actor_hidden_in_game(True)
    zone=actors.spawn_actor_from_class(unreal.WaterZone,unreal.Vector(60000,9600,82.5));zone.set_actor_label('Native ocean zone - provisional')
    zone.set_editor_property('zone_extent',unreal.Vector2D(144000,91200));zone.set_editor_property('render_target_resolution',unreal.IntPoint(2048,1024))
    if abs(zone.get_editor_property('water_mesh').get_editor_property('tile_size')-2400.)>.1:raise RuntimeError('Unexpected native water tile size')
    ocean=actors.spawn_actor_from_class(unreal.WaterBodyOcean,unreal.Vector(14500,-3900,82.5));ocean.set_actor_label('Native ocean - provisional');ocean.set_actor_enable_collision(False)
    body=ocean.get_water_body_component();body.set_editor_property('affects_landscape',False);body.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION);body.set_water_zone_override(zone)
    spline=ocean.get_water_spline();spline.clear_spline_points(False)
    for point in ((-50,-50,0),(50,-50,0),(50,50,0),(-50,50,0)):spline.add_spline_point(unreal.Vector(*point),unreal.SplineCoordinateSpace.LOCAL,False)
    for i in range(4):spline.set_spline_point_type(i,unreal.SplinePointType.LINEAR,False)
    spline.set_closed_loop(True,True);spline.k2_synchronize_and_broadcast_data_change()
    waves=unreal.GerstnerWaterWaves(outer=ocean);generator=unreal.GerstnerWaterWaveGeneratorSimple(outer=waves)
    # Keep horizontal displacement proportionate to these small vertical waves.
    # Larger default steepness produced intermittent flipped-looking shore patches.
    for key,value in [('num_waves',4),('min_wavelength',500.),('max_wavelength',1800.),('min_amplitude',1.),('max_amplitude',4.),('small_wave_steepness',0.05),('large_wave_steepness',0.05)]:generator.set_editor_property(key,value)
    waves.set_editor_property('gerstner_wave_generator',generator);ocean.set_water_waves(waves)
    amplitudes=[w.get_editor_property('amplitude') for w in waves.get_editor_property('gerstner_waves')]
    if len(amplitudes)!=4 or max(amplitudes)>4.01:raise RuntimeError('Native wave generator did not update')
    terrain=[a for a in aa if isinstance(a,unreal.StaticMeshActor) and (a.get_actor_label().startswith('SM_Shore_') or a.get_actor_label().startswith('SM_Coast_') or a.get_actor_label() in ('SM_Beach_5m_Cutout','SM_AOI_10m_Provisional','NOAA background 10m - provisional missing cells','SM_Lanikai_1m_Provisional','SM_Lanikai_Corner_Provisional','SM_Lanikai_Stitch_Provisional','SM_Mokulua_Provisional','Mokulua CUDEM - provisional MSL datum'))]
    if len(terrain)!=13:raise RuntimeError('Unexpected terrain count: '+str(len(terrain)))
    floor=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0));floor.set_actor_label('CUDEM seabed - provisional');floor.static_mesh_component.set_static_mesh(seabed);floor.static_mesh_component.set_collision_profile_name('NoCollision');floor.static_mesh_component.set_cast_shadow(False)
    sand=assets.load_asset('/Game/GeneratedLocal/Materials/M_Sand03_Approx')
    if not sand:raise RuntimeError('Missing existing sand material')
    floor.static_mesh_component.set_material(0,sand)
    sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    for actor in terrain+[floor]:
        if actor.get_components_by_class(unreal.WaterTerrainComponent):raise RuntimeError('Terrain marker already exists')
        handles=sub.k2_gather_subobject_data_for_instance(actor)
        if not handles:raise RuntimeError('Missing actor subobject handle')
        sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=handles[0],new_class=unreal.WaterTerrainComponent))
        if len(actor.get_components_by_class(unreal.WaterTerrainComponent))!=1:raise RuntimeError('Terrain marker failed')
    body.set_editor_property('ocean_extents',unreal.Vector2D(144000,91200));body.call_method('FillWaterZoneWithOcean');body.call_method('FillWaterZoneWithOcean')
    print('NATIVE_OCEAN_PROVISIONAL_CREATED',amplitudes)
    return ocean
