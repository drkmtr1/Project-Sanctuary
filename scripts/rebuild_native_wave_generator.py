"""Replace the trial generator and verify generated wave amplitudes."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
out=ROOT/'reports/local/native-wave-regeneration-check.json'
code="""import json, unreal
a=next(x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if x.get_actor_label()=='Disposable native ocean')
w=a.get_editor_property('water_waves')
g=unreal.GerstnerWaterWaveGeneratorSimple(outer=w)
for key,value in [('num_waves',4),('min_wavelength',500.),('max_wavelength',1800.),('min_amplitude',1.),('max_amplitude',4.)]:g.set_editor_property(key,value)
w.set_editor_property('gerstner_wave_generator',g)
a.set_water_waves(w)
items=w.get_editor_property('gerstner_waves')
report={'count':len(items),'amplitudes_cm':[v.get_editor_property('amplitude') for v in items],'max_height_cm':w.get_editor_property('max_wave_height')}
open(OUT,'w').write(json.dumps(report,indent=2))
""".replace('OUT',repr(str(out)))
execute(code)
report=json.loads(out.read_text())
print(json.dumps(report,indent=2))
if report['count']!=4 or max(report['amplitudes_cm'])>4.01:raise RuntimeError('Wave generator parameters have not propagated; do not interpret captures')
