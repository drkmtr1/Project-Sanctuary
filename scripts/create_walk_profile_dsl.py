"""Create a disposable auto-walk graph derived from the tracked character."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
source=(root/'unreal/blueprints/first-person-eventgraph.dsl').read_text(encoding='utf-8')
out=root/'.local/walk-profile-v28-character.dsl'
if out.exists(): raise FileExistsError('Refusing to overwrite existing profile graph')
tick='  (params (DeltaSeconds :type "Float (single-precision)"))\n'
begin='  (`WidgetBlueprintLibrary.SetInputMode_GameOnly` controller false))'
if source.count(tick)!=1 or source.count(begin)!=1: raise RuntimeError('Character graph structure changed')
source=source.replace(tick,tick+'  (self.Move 0.0 1.0)\n',1)
source=source.replace(begin,"""  (`WidgetBlueprintLibrary.SetInputMode_GameOnly` controller false)
  (`Controller.SetControlRotation` (`self.GetController`) (struct :`Yaw` -143.0))
  (`KismetSystemLibrary.Delay` 5.0)
  (`KismetSystemLibrary.ExecuteConsoleCommand` "HighResShot 1")
  (`KismetSystemLibrary.Delay` 30.0)
  (`Controller.SetControlRotation` (`self.GetController`) (struct :`Yaw` -165.0))
  (`KismetSystemLibrary.Delay` 35.0)
  (`Controller.SetControlRotation` (`self.GetController`) (struct :`Yaw` -175.0))
  (`KismetSystemLibrary.Delay` 5.0)
  (`KismetSystemLibrary.ExecuteConsoleCommand` "HighResShot 1"))""",1)
out.write_text(source,encoding='utf-8'); print('Created isolated profile DSL',out)
