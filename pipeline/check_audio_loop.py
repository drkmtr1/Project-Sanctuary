"""Record basic WAV loop seam and level measurements; this is not listening QA."""
import json
from pathlib import Path
import wave
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'data/derived/surf_ambience/sea_waves_loop.wav'
with wave.open(str(path),'rb') as f:
    channels,width,rate,count=f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getnframes()
    if width!=2:raise ValueError('Expected 16-bit PCM')
    data=np.frombuffer(f.readframes(count),dtype='<i2').reshape(-1,channels).astype(np.float64)/32768
if len(data)<2:raise ValueError('WAV too short')
steps=np.abs(np.diff(data,axis=0))
report={'sample_rate_hz':rate,'channels':channels,'duration_s':len(data)/rate,
        'boundary_step_abs_per_channel':np.abs(data[0]-data[-1]).tolist(),
        'sample_step_p99_9_per_channel':np.quantile(steps,.999,axis=0).tolist(),
        'peak_abs':float(np.max(np.abs(data))),'rms_per_channel':np.sqrt(np.mean(data*data,axis=0)).tolist(),
        'samples_at_full_scale':int(np.sum(np.abs(data)>=.9999)),
        'limitation':'Amplitude and sample-step measurements only; clicks, loop naturalness, balance and playback have not been audibly reviewed.'}
out=ROOT/'reports/local/surf-loop-measurements.json';out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report,indent=2))
