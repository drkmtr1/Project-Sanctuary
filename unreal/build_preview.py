"""Create the local prototype in a fresh UE 5.9 template project.

Run in the editor's Python environment after generating the local FBX files and
downloading the credited textures/audio. Refuses to replace an existing map.
"""
from pathlib import Path
import runpy
import unreal

ROOT = Path(__file__).resolve().parents[1]
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.MaterialEditingLibrary
MAP = '/Game/GeneratedLocal/Maps/L_BeachPreview'
unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(['/Game/GeneratedLocal', '/Game/ThirdPartyLocal'], True)
if assets.does_asset_exist(MAP):
    raise RuntimeError('Preview map exists; refusing to overwrite it')
unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(['/Water'], True)
if not assets.does_asset_exist('/Water/Textures/Normals/T_Water_TilingNormal_Waves_02'):
    raise RuntimeError('Enable the Unreal Water plugin and restart before building')


def import_file(source, folder, name, mesh=False):
    path = folder + '/' + name
    if assets.does_asset_exist(path):
        raise RuntimeError('Asset exists: ' + path)
    task = unreal.AssetImportTask()
    task.set_editor_property('filename', str(ROOT / source))
    task.set_editor_property('destination_path', folder)
    task.set_editor_property('destination_name', name)
    task.set_editor_property('automated', True)
    task.set_editor_property('save', True)
    if mesh:
        options = unreal.FbxImportUI()
        options.set_editor_property('import_materials', False)
        options.set_editor_property('import_textures', False)
        options.static_mesh_import_data.set_editor_property('auto_generate_collision', False)
        task.set_editor_property('options', options)
    tools.import_asset_tasks([task])
    asset = assets.load_asset(path)
    if not asset:
        raise RuntimeError('Import failed: ' + path)
    return asset


def new_material(name):
    path = '/Game/GeneratedLocal/Materials/' + name
    if assets.does_asset_exist(path):
        raise RuntimeError('Material exists: ' + path)
    return tools.create_asset(name, '/Game/GeneratedLocal/Materials', unreal.Material, unreal.MaterialFactoryNew())


def node(material, cls, x, y):
    return lib.create_material_expression(material, cls, x, y)


def connect(a, output, b, input_name):
    if not lib.connect_material_expressions(a, output, b, input_name):
        raise RuntimeError('Material expression connection failed')


def property_link(expression, output, prop):
    if not lib.connect_material_property(expression, output, prop):
        raise RuntimeError('Material property connection failed')


def finish(material):
    errors = lib.recompile_material(material)
    if errors:
        raise RuntimeError('Material compilation failed: ' + str(errors))
    assets.save_loaded_asset(material, False)


textures = {}
for key, stem in [('diff', 'sand_03_diff_2k'), ('normal', 'sand_03_nor_dx_2k'), ('rough', 'sand_03_rough_2k')]:
    tex = import_file('data/raw/polyhaven_sand03/' + stem + '.jpg', '/Game/ThirdPartyLocal/PolyHaven/Sand03', stem)
    if key == 'normal':
        tex.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
    if key != 'diff':
        tex.set_editor_property('srgb', False)
    assets.save_loaded_asset(tex, False)
    textures[key] = tex

sand = new_material('M_Sand03_Approx')
wp = node(sand, unreal.MaterialExpressionWorldPosition, -1000, 0)
mask = node(sand, unreal.MaterialExpressionComponentMask, -800, 0)
for key, value in [('r', True), ('g', True), ('b', False), ('a', False)]:
    mask.set_editor_property(key, value)
scale = node(sand, unreal.MaterialExpressionMultiply, -600, 0)
scale.set_editor_property('const_b', 0.005)
connect(wp, '', mask, ''); connect(mask, '', scale, 'A')
for row, (key, prop, sampler) in enumerate([
    ('diff', unreal.MaterialProperty.MP_BASE_COLOR, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
    ('normal', unreal.MaterialProperty.MP_NORMAL, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
    ('rough', unreal.MaterialProperty.MP_ROUGHNESS, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR),
]):
    sample = node(sand, unreal.MaterialExpressionTextureSample, -300, row * 220)
    sample.set_editor_property('texture', textures[key]); sample.set_editor_property('sampler_type', sampler)
    connect(scale, '', sample, 'Coordinates')
    property_link(sample, 'R' if key == 'rough' else 'RGB', prop)
finish(sand)
terrain = runpy.run_path(str(ROOT / 'unreal/create_terrain_material.py'))['create_terrain_material'](ROOT)
terrain = runpy.run_path(str(ROOT / 'unreal/create_soft_canopy_material.py'))['create_soft_canopy_material'](ROOT)
terrain = runpy.run_path(str(ROOT / 'unreal/create_park_lawn_material.py'))['create_park_lawn_material'](ROOT)
refine_fine_sand = runpy.run_path(str(ROOT / 'unreal/refine_fine_sand.py'))['refine_fine_sand']
for material, is_terrain in ((terrain, True), (sand, False)):
    refine_fine_sand(material, is_terrain)
    if not assets.save_loaded_asset(material, False):
        raise RuntimeError('Could not save fine sand material')
runpy.run_path(str(ROOT / 'unreal/create_island_tree_01.py'))
runpy.run_path(str(ROOT / 'unreal/create_island_tree_02.py'))['create_island_tree_02'](ROOT)
island_material = runpy.run_path(str(ROOT / 'unreal/create_island_material.py'))['create_island_material']()
palm_mesh = runpy.run_path(str(ROOT / 'unreal/create_coconut_palm.py'))['create_coconut_palm'](ROOT)
runpy.run_path(str(ROOT / 'unreal/create_information_widget.py'))['create_information_widget']()

water = new_material('M_Water_WavePreview')
color = node(water, unreal.MaterialExpressionConstant3Vector, -300, 0)
color.set_editor_property('constant', unreal.LinearColor(0.008, 0.12, 0.16, 1))
property_link(color, '', unreal.MaterialProperty.MP_BASE_COLOR)
rough = node(water, unreal.MaterialExpressionConstant, -300, 150)
rough.set_editor_property('r', 0.23); property_link(rough, '', unreal.MaterialProperty.MP_ROUGHNESS)
uv = node(water, unreal.MaterialExpressionTextureCoordinate, -800, 300)
uv.set_editor_property('u_tiling', 1000.0); uv.set_editor_property('v_tiling', 1000.0)
pan = node(water, unreal.MaterialExpressionPanner, -600, 300)
pan.set_editor_property('speed_x', 0.02); pan.set_editor_property('speed_y', 0.008)
wave = node(water, unreal.MaterialExpressionTextureSample, -400, 300)
normal = assets.load_asset('/Water/Textures/Normals/T_Water_TilingNormal_Waves_02')
if not normal:
    raise RuntimeError('Unreal Water normal texture is unavailable')
wave.set_editor_property('texture', normal); wave.set_editor_property('sampler_type', unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
connect(uv, '', pan, 'Coordinate'); connect(pan, '', wave, 'Coordinates')
flat = node(water, unreal.MaterialExpressionConstant3Vector, -250, 500)
flat.set_editor_property('constant', unreal.LinearColor(0, 0, 1, 1))
blend = node(water, unreal.MaterialExpressionLinearInterpolate, 0, 300)
blend.set_editor_property('const_alpha', 0.35)
connect(flat, '', blend, 'A'); connect(wave, 'RGB', blend, 'B')
property_link(blend, '', unreal.MaterialProperty.MP_NORMAL); finish(water)

meshes = []
for name, source, collidable in [
    ('SM_Shore_1m_Provisional', 'data/derived/noaa_10335_shore/shore_1m.fbx', True),
    ('SM_Shore_Gap_CUDEM_Provisional', 'data/derived/noaa_cudem_9428/shore_gap_fallback.fbx', True),
    ('SM_Shore_West_Seam_Provisional', 'data/derived/noaa_10335_shore/west_seam.fbx', True),
    ('SM_Shore_South_Seam_Provisional', 'data/derived/noaa_10335_shore/south_seam.fbx', True),
    ('SM_Shore_East_Seam_Provisional', 'data/derived/noaa_10335_east_seam_experiment/east_seam.fbx', True),
    ('SM_Coast_5m_Cutout_Provisional', 'data/derived/noaa_10335_coast_detail_experiment_compact/coast_5m_cutout.fbx', True),
    ('SM_Coast_1m_Provisional', 'data/derived/noaa_10335_coast_detail_experiment_compact/coast_1m_inset.fbx', True),
    ('SM_Coast_Connector_Provisional', 'data/derived/noaa_10335_coast_detail_experiment_compact/coast_1m_5m_connector.fbx', True),
    ('SM_AOI_10m_Provisional', 'data/derived/noaa_10335_lanikai_cutout_experiment/aoi_10m.fbx', True),
    ('SM_Lanikai_1m_Provisional', 'data/derived/noaa_10335_lanikai_experiment/lanikai_1m_inset.fbx', True),
    ('SM_Lanikai_Corner_Provisional', 'data/derived/noaa_10335_lanikai_corner_experiment/shore_corner_triangles.fbx', True),
    ('SM_Lanikai_Stitch_Provisional', 'data/derived/noaa_10335_lanikai_experiment/lanikai_stitch.fbx', True),
    ('SM_Mokulua_Provisional', 'data/derived/noaa_cudem_9428/mokulua_land.fbx', False),
]:
    mesh = import_file(source, '/Game/GeneratedLocal/NOAA', name, mesh=True)
    if collidable:
        mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag', unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        assets.save_loaded_asset(mesh, False)
    meshes.append((name, mesh, collidable))

sound = import_file('data/derived/surf_ambience/sea_waves_loop.wav', '/Game/ThirdPartyLocal/Commons', 'SeaWaves_Loop')
sound.set_editor_property('looping', True); assets.save_loaded_asset(sound, False)
if not levels.new_level(MAP):
    raise RuntimeError('Failed to create preview map')
for name, mesh, collidable in meshes:
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
    actor.set_actor_label('SM_Beach_5m_Cutout' if name == 'SM_Coast_5m_Cutout_Provisional' else name); actor.static_mesh_component.set_static_mesh(mesh)
    if name in ('SM_Shore_1m_Provisional', 'SM_Shore_Gap_CUDEM_Provisional', 'SM_Shore_West_Seam_Provisional', 'SM_Shore_South_Seam_Provisional', 'SM_Shore_East_Seam_Provisional', 'SM_Coast_5m_Cutout_Provisional', 'SM_Coast_1m_Provisional', 'SM_Coast_Connector_Provisional', 'SM_AOI_10m_Provisional', 'SM_Lanikai_1m_Provisional', 'SM_Lanikai_Corner_Provisional', 'SM_Lanikai_Stitch_Provisional'):
        actor.static_mesh_component.set_material(0, terrain)
    if name == 'SM_Mokulua_Provisional':
        actor.static_mesh_component.set_material(0, island_material)
    if not collidable:
        actor.static_mesh_component.set_collision_profile_name('NoCollision')
runpy.run_path(str(ROOT / 'unreal/place_coconut_palms.py'))['place_coconut_palms'](palm_mesh)
runpy.run_path(str(ROOT / 'unreal/place_sparse_park_palms.py'))['place_sparse_park_palms'](ROOT, palm_mesh)
runpy.run_path(str(ROOT / 'unreal/place_island_tree_01.py'))['place_island_tree_01'](ROOT)
runpy.run_path(str(ROOT / 'unreal/place_island_tree_02.py'))['place_island_tree_02'](ROOT)
runpy.run_path(str(ROOT / 'unreal/place_extra_coastal_trees.py'))['place_extra_coastal_trees'](ROOT)
runpy.run_path(str(ROOT / 'unreal/place_coastal_grove.py'))['place_coastal_grove'](ROOT)
runpy.run_path(str(ROOT / 'unreal/place_park_tree_cluster.py'))['place_park_tree_cluster'](ROOT)
shrub_module=runpy.run_path(str(ROOT / 'unreal/create_searsia_cluster.py'))
shrub_module['create_assets'](ROOT)
shrub_module['place_cluster']()
runpy.run_path(str(ROOT / 'unreal/place_ridge_shrubs.py'))['place_ridge_shrubs'](ROOT)
runpy.run_path(str(ROOT / 'unreal/create_picnic_table.py'))['create_picnic_table'](ROOT)
runpy.run_path(str(ROOT / 'unreal/place_picnic_table.py'))['place_picnic_table'](ROOT)
# Artistic waterline: 76 cm is chosen for appearance, not a measured tide or datum conversion.
ocean = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 76))
ocean.set_actor_label('Ocean plane - datum and material approximation')
water_mesh = import_file('data/derived/water_transition_experiment/water_patch_raise_trial.fbx',
                         '/Game/GeneratedLocal/Water', 'SM_ArtisticWater_PatchRaise', mesh=True)
ocean.static_mesh_component.set_static_mesh(water_mesh)
ocean.static_mesh_component.set_material(0, water)
ocean.static_mesh_component.set_collision_profile_name('NoCollision')
ocean.static_mesh_component.set_cast_shadow(False)
runpy.run_path(str(ROOT / 'unreal/create_artistic_foam.py'))['create_artistic_foam'](ROOT)
runpy.run_path(str(ROOT / 'unreal/create_native_ocean.py'))['create_native_ocean'](ROOT, import_file)
runpy.run_path(str(ROOT / 'unreal/create_shallow_waterguided.py'))['create_shallow_waterguided'](ROOT, import_file)
actors.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(19000, 0, 500))
# Match the established preview orientation explicitly: Rotator's positional
# argument order is roll, pitch, yaw, not pitch, yaw, roll.
sun = actors.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 1000), unreal.Rotator(roll=-40, pitch=-45, yaw=0))
sun.get_components_by_class(unreal.DirectionalLightComponent)[0].set_editor_property('atmosphere_sun_light', True)
# Artistic 0.9-degree source produces gentler frond penumbras; not the measured solar disk.
sun.get_components_by_class(unreal.DirectionalLightComponent)[0].set_editor_property('light_source_angle', 0.9)
actors.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 1000))
actors.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
actors.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0))
ambient = actors.spawn_actor_from_class(unreal.AmbientSound, unreal.Vector(0, 0, 0))
ambient.set_actor_label('Generic sea ambience - CC BY-SA 4.0')
audio = ambient.get_components_by_class(unreal.AudioComponent)[0]
audio.set_sound(sound); audio.set_volume_multiplier(0.35); audio.set_editor_property('auto_activate', True)
if not levels.save_current_level():
    raise RuntimeError('Failed to save preview map')
print('Created local preview:', MAP)
runpy.run_path(str(ROOT / 'unreal/create_sunrise_map.py'))['create_sunrise_preview']()
runpy.run_path(str(ROOT / 'unreal/configure_camera_limits.py'))['configure_camera_limits']()
