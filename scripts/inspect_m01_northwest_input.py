"""Read the Northwest Shore cook project's configured control assets in Unreal Python."""

import json
from pathlib import Path

import unreal


project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
if project.name != 'NWShoreShipping-release':
    raise RuntimeError(f'Expected the Northwest Shore Shipping cook project, got {project}')
root = project.parent.parent
output = root / 'reports/local/m01-northwest-launcher/configured-input.json'
config = (project / 'Config/DefaultInput.ini').read_text(encoding='utf-8-sig')
legacy = [line for line in config.splitlines() if line.startswith('+AxisMappings=') and 'KeyboardLook' in line]
if len(legacy) != 4:
    raise RuntimeError('Expected both arrow-key look axes in the project config')

registry = unreal.AssetRegistryHelpers.get_asset_registry()
registry.search_all_assets(True)
context_type = unreal.TopLevelAssetPath('/Script/EnhancedInput', 'InputMappingContext')
expected_contexts = {'/Game/Input/IMC_Default', '/Game/Input/IMC_MouseLook'}
enhanced = {}
for asset in registry.get_assets_by_class(context_type):
    if str(asset.package_name) not in expected_contexts:
        continue
    context = asset.get_asset()
    defaults = context.get_editor_property('default_key_mappings')
    enhanced[str(asset.package_name)] = [
        {'action': mapping.get_editor_property('action').get_name(), 'key': mapping.get_editor_property('key').export_text()}
        for mapping in defaults.get_editor_property('mappings')
    ]
if set(enhanced) != expected_contexts or not all(enhanced.values()):
    raise RuntimeError('Expected configured default and mouse-look Enhanced Input contexts')

controller = unreal.load_asset('/Game/FirstPerson/Blueprints/BP_FirstPersonPlayerController')
character = unreal.load_asset('/Game/FirstPerson/Blueprints/BP_FirstPersonCharacter')
if not (controller and character):
    raise RuntimeError('Expected the candidate first-person controller and character')

output.parent.mkdir(parents=True, exist_ok=True)
with output.open('x', encoding='utf-8') as stream:
    json.dump({'project': str(project), 'enhanced_input': enhanced,
               'legacy_keyboard_look': legacy, 'controller': controller.get_path_name(),
               'character': character.get_path_name(), 'limits': 'Read-only asset inspection. No keys were injected.'}, stream, indent=2)
unreal.log(f'Northwest Shore input mappings written to {output}')
