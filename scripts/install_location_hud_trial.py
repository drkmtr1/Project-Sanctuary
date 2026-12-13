"""Compile and install the location HUD only in disposable RebuildCheck36."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck36'))
asset='/Game/GeneratedLocal/UI/BP_LocationHUDTrial.BP_LocationHUDTrial'
dsl=(ROOT/'unreal/blueprints/sanctuary-location-hud-eventgraph.dsl').read_text(encoding='utf-8')
print('WRITE',call('BlueprintToolsets.BlueprintDslToolset','Write',{'assetPath':asset,'scope':'EventGraph','dsl':dsl}).get('result',{}),flush=True)
print('COMPILE',call('BlueprintToolsets.BlueprintToolset','CompileBlueprint',{'blueprint':{'refPath':asset}}).get('result',{}),flush=True)
code='''
import unreal
from pathlib import Path
root=Path(ROOT);assert Path(unreal.SystemLibrary.get_project_directory()).resolve()==(root/'.local/RebuildCheck36').resolve()
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);hud=assets.load_asset('/Game/GeneratedLocal/UI/BP_LocationHUDTrial');mode=assets.load_asset('/Game/FirstPerson/Blueprints/BP_FirstPersonGameMode')
assert hud and mode and hud.generated_class() and mode.generated_class()
cdo=unreal.get_default_object(mode.generated_class());cdo.set_editor_property('hud_class',hud.generated_class())
assert cdo.get_editor_property('hud_class')==hud.generated_class()
assert assets.save_loaded_asset(hud,False) and assets.save_loaded_asset(mode,False)
print('LOCATION_HUD_TRIAL_INSTALLED')
'''.replace('ROOT',repr(str(ROOT)))
execute(code)
print('Installed HUD trial')
