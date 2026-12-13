"""Install the validated location HUD into a backed-up local main project."""
from pathlib import Path
import sys
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
header=header.replace("ROOT / '.local/RebuildCheck9/RebuildCheck9.uproject'", "ROOT / 'unreal/Sanctuary/Sanctuary.uproject'")
exec(header)
backup=ROOT/'.local/location-hud-main-backup/BP_FirstPersonGameMode.uasset'
if not backup.is_file():raise RuntimeError('Required GameMode backup is missing')
asset='/Game/GeneratedLocal/UI/BP_SanctuaryLocationHUD.BP_SanctuaryLocationHUD'
resume='--resume-existing' in sys.argv
execute("assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);path='/Game/GeneratedLocal/UI/BP_SanctuaryLocationHUD';exists=assets.does_asset_exist(path);assert not exists or "+str(resume)+", 'HUD already exists; refusing overwrite';bp=assets.load_asset(path) if exists else None;f=unreal.BlueprintFactory();f.set_editor_property('parent_class',unreal.HUD);bp=bp or unreal.AssetToolsHelpers.get_asset_tools().create_asset('BP_SanctuaryLocationHUD','/Game/GeneratedLocal/UI',unreal.Blueprint,f);assert bp;assert assets.save_loaded_asset(bp,False)")
time.sleep(15)
dsl=(ROOT/'unreal/blueprints/sanctuary-location-hud-eventgraph.dsl').read_text(encoding='utf-8')
call('BlueprintToolsets.BlueprintDslToolset','Write',{'assetPath':asset,'scope':'EventGraph','dsl':dsl})
result=call('BlueprintToolsets.BlueprintToolset','CompileBlueprint',{'blueprint':{'refPath':asset}})
diagnostics=result.get('result',{}).get('structuredContent',{}).get('returnValue')
if diagnostics:raise RuntimeError('HUD compile diagnostics: '+str(diagnostics))
execute("assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);hud=assets.load_asset('/Game/GeneratedLocal/UI/BP_SanctuaryLocationHUD');mode=assets.load_asset('/Game/FirstPerson/Blueprints/BP_FirstPersonGameMode');assert hud and mode and hud.generated_class() and mode.generated_class();cdo=unreal.get_default_object(mode.generated_class());cdo.set_editor_property('hud_class',hud.generated_class());assert cdo.get_editor_property('hud_class')==hud.generated_class();assert assets.save_loaded_asset(hud,False) and assets.save_loaded_asset(mode,False)")
print('Main HUD installed; gameplay and packaging require separate verification.')
