"""Try small generated Gerstner waves on the unsaved native ocean."""
from pathlib import Path
import json
import unreal
root=Path(__file__).resolve().parents[1]
if not Path(unreal.SystemLibrary.get_project_directory()).resolve().is_relative_to(root/'.local'):raise RuntimeError('Use disposable project')
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
ocean=[a for a in actors if a.get_actor_label()=='Disposable native ocean']
if len(ocean)!=1:raise RuntimeError('Expected disposable ocean')
ocean=ocean[0]
waves=unreal.GerstnerWaterWaves(outer=ocean)
generator=unreal.GerstnerWaterWaveGeneratorSimple(outer=waves)
for key,value in [('num_waves',4),('min_wavelength',500.),('max_wavelength',1800.),('min_amplitude',1.),('max_amplitude',4.)]:generator.set_editor_property(key,value)
waves.set_editor_property('gerstner_wave_generator',generator)
ocean.set_water_waves(waves)
rows=waves.get_editor_property('gerstner_waves')
if len(rows)!=4 or max(w.get_editor_property('amplitude') for w in rows)>4.01:raise RuntimeError('Generator settings did not propagate')
report={'generator':{'count':generator.get_editor_property('num_waves'),'min_wavelength_cm':generator.get_editor_property('min_wavelength'),'max_wavelength_cm':generator.get_editor_property('max_wavelength'),'min_amplitude_cm':generator.get_editor_property('min_amplitude'),'max_amplitude_cm':generator.get_editor_property('max_amplitude')},'generated_wave_count':len(rows),'generated_amplitudes_cm':[w.get_editor_property('amplitude') for w in rows],'wave_max_height_cm':waves.get_editor_property('max_wave_height'),'limit':'Unsaved artistic test settings, not measured sea state.'}
(root/'reports/local/native-ocean-small-waves.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print('NATIVE_SMALL_WAVES',report)
