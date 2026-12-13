"""Create a disposable HUD Blueprint and inspect official DSL node schemas."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck36'))
execute("assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);path='/Game/GeneratedLocal/UI/BP_LocationHUDTrial';assert not assets.does_asset_exist(path);f=unreal.BlueprintFactory();f.set_editor_property('parent_class',unreal.HUD);bp=unreal.AssetToolsHelpers.get_asset_tools().create_asset('BP_LocationHUDTrial','/Game/GeneratedLocal/UI',unreal.Blueprint,f);assert bp;assert assets.save_loaded_asset(bp,False)")
asset='/Game/GeneratedLocal/UI/BP_LocationHUDTrial.BP_LocationHUDTrial'
nodes=('self.ReceiveDrawHUD','HUD.DrawText','HUD.DrawRect','HUD.GetOwningPawn','GameplayStatics.GetPlayerCameraManager','PlayerCameraManager.GetCameraRotation','KismetMathLibrary.ClampAxis','KismetStringLibrary.Conv_DoubleToString','KismetStringLibrary.Concat_StrStr','KismetTextLibrary.Conv_DoubleToText')
rows={}
for node in nodes:
 try:
  response=call('BlueprintToolsets.BlueprintDslToolset','Schema',{'assetPath':asset,'nodeType':node});rows[node]=response.get('result',{})
 except Exception as error:rows[node]={'error':str(error)}
(ROOT/'reports/local/location-hud-node-schema.json').write_text(json.dumps(rows,indent=2)+'\n')
print('Wrote node schemas for',len(nodes),'nodes')
