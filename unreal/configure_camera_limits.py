"""Allow near-vertical look in the local First Person camera manager."""
import unreal

def configure_camera_limits():
    assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    bp=assets.load_asset('/Game/FirstPerson/Blueprints/BP_FirstPersonCameraManager')
    if not bp: raise RuntimeError('Missing first-person camera manager')
    default=unreal.get_default_object(bp.generated_class())
    before=(default.get_editor_property('view_pitch_min'),default.get_editor_property('view_pitch_max'))
    default.set_editor_property('view_pitch_min',-89.0)
    default.set_editor_property('view_pitch_max',89.0)
    if not assets.save_loaded_asset(bp,False): raise RuntimeError('Unable to save camera manager')
    return before

if __name__ == '__main__':
    print('CAMERA_PITCH_LIMITS_CHANGED',configure_camera_limits())
