"""Sample paired E760 wave phases with and without fine-terrain shadows."""
from pathlib import Path

path=Path(__file__).with_name('diagnose_continuous_shore_material.py')
source=path.read_text(encoding='utf-8')
old="[('baseline','pass'),('no-shadow','fine.static_mesh_component.set_cast_shadow(False)'),('bed-material','fine.static_mesh_component.set_cast_shadow(True);fine.static_mesh_component.set_material(0,floor.static_mesh_component.get_material(0))')]"
variants=[]
for phase in (0,5,10,15,20,25):
 for shadow in (True,False):
  tag=f'{phase:02d}-'+('shadow' if shadow else 'no-shadow')
  variants.append((tag, f"unreal.SystemLibrary.execute_console_command(w,'r.Water.OverrideWavesTime {phase}');fine.static_mesh_component.set_cast_shadow({shadow})"))
assert old in source
source=source.replace(old,repr(variants)).replace('continuous-material-','continuous-shadow-phase-')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
