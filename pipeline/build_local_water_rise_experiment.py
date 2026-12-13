"""Build a visual-only 5 cm water-rise trial near sampled shoreline patches."""
from pathlib import Path
root=Path(__file__).resolve().parents[1]
path=root/'pipeline/build_water_transition_experiment.py'
source=path.read_text(encoding='utf-8')
source=source.replace('water_flat_control.fbx','water_local_rise_flat_unused.fbx').replace('water_transition.fbx','water_local_rise.fbx')
source=source.replace('xs = [-10000, 1100, 1150, 1280, 1330, 10000]','xs = [-10000, 100, 120, 200, 220, 1100, 1150, 1280, 1330, 10000]')
source=source.replace('ys = [-10000, 295, 345, 465, 515, 10000]','ys = [-10000, -100, -80, -20, 0, 295, 345, 465, 515, 10000]')
old="vertices.append((x, -y, -0.06 if inside and not flat_control else 0.0))"
new="vertices.append((x, -y, -0.06 if inside and not flat_control else (0.05 if 120 <= x <= 200 and -80 <= y <= -20 and not flat_control else 0.0)))"
if old not in source: raise RuntimeError('Water builder changed unexpectedly')
exec(compile(source.replace(old,new),str(path),'exec'),{'__file__':str(path)})
