"""Check saved palm source settings and both scene assignments."""
import json
from pathlib import Path
import unreal

root = Path(__file__).resolve().parents[1]
project = Path(unreal.SystemLibrary.get_project_directory()).resolve()
if project != (root / 'unreal/Sanctuary').resolve() and not project.is_relative_to(root / '.local'):
    raise RuntimeError('Unexpected project')
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
folder = '/Game/ThirdPartyLocal/FreeGame3D/CoconutPalm/'
material = assets.load_asset(folder + 'M_Coconut_Leaf')
textures = [assets.load_asset(folder + 'T_nature-palm-kit_tree-coconut-palm-LeafAtlas_' + k) for k in ('BaseColor', 'Normal', 'ORM')]
assert material and all(textures)
assert abs(material.get_editor_property('opacity_mask_clip_value') - .5) < .0001
assert all(t.get_editor_property('address_x') == unreal.TextureAddress.TA_CLAMP and t.get_editor_property('address_y') == unreal.TextureAddress.TA_CLAMP for t in textures)
report = {}
for level in ('/Game/GeneratedLocal/Maps/L_BeachPreview', '/Game/GeneratedLocal/Maps/L_BeachMorning'):
    if not levels.load_level(level):
        raise RuntimeError('Cannot load ' + level)
    palms = [a for a in actors.get_all_level_actors() if a.get_actor_label().startswith(('Sparse park palm ', 'Coconut palm representative '))]
    if len(palms) != 9:
        raise RuntimeError('Unexpected palm count')
    for palm in palms:
        component = palm.static_mesh_component
        names = [component.get_material(i).get_name() for i in range(component.get_num_materials()) if component.get_material(i)]
        if 'M_Coconut_Leaf' not in names or component.get_collision_enabled() != unreal.CollisionEnabled.NO_COLLISION:
            raise RuntimeError('Unexpected palm material or collision')
    report[level] = {'palms':len(palms), 'leaf_material':material.get_path_name()}
out = root / 'reports/local' / ('palm-vendor-settings-' + project.name.lower() + '-reload.json')
out.write_text(json.dumps({'cutoff':.5,'leaf_texture_wrap':'clamp','maps':report,'limitations':'Saved configuration and actor count only; physical gameplay and appearance are not fully validated.'},indent=2)+'\n')
print('PALM_VENDOR_SETTINGS_VERIFIED', out)
