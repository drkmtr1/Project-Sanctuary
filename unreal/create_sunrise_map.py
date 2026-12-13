"""Create a separate approximate early-morning version of the preview map.

Sun orientation approximates NOAA solar equations for 2026-06-21 06:30 HST
at the planning origin; this is a static artistic preset, not a weather model.
The source map must already be saved. Existing destination is never replaced.
"""
import unreal


def create_sunrise_preview():
    source='/Game/GeneratedLocal/Maps/L_BeachPreview'
    target='/Game/GeneratedLocal/Maps/L_BeachMorning'
    assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(['/Game/GeneratedLocal/Maps'],True)
    if not assets.does_asset_exist(source):raise RuntimeError('Saved daytime map is missing')
    if assets.does_asset_exist(target):raise RuntimeError('Refusing to replace morning map')
    if not assets.duplicate_asset(source,target):raise RuntimeError('Map duplication failed')
    if not assets.save_asset(target,False):raise RuntimeError('Cannot save duplicated morning map')
    if not levels.load_level(target):raise RuntimeError('Cannot load morning map')
    suns=[a for a in actors.get_all_level_actors() if isinstance(a,unreal.DirectionalLight)]
    skies=[a for a in actors.get_all_level_actors() if isinstance(a,unreal.SkyLight)]
    if len(suns)!=1 or len(skies)!=1:raise RuntimeError('Expected one sun and one skylight')
    suns[0].set_actor_rotation(unreal.Rotator(pitch=-7.88,yaw=157.37,roll=0),False)
    sky=skies[0].get_component_by_class(unreal.SkyLightComponent);sky.set_editor_property('intensity',1.8);sky.recapture_sky()
    if not levels.save_current_level():raise RuntimeError('Morning map save failed')
    print('CREATED_MORNING_MAP',target)
    return target
