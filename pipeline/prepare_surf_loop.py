"""Create a short crossfaded loop from the credited CC BY-SA 4.0 recording."""
from pathlib import Path
import wave
import numpy as np

root = Path(__file__).resolve().parents[1]
source = root / 'data/raw/commons_sea_waves/Sea_waves.wav'
out = root / 'data/derived/surf_ambience'
out.mkdir(parents=True, exist_ok=True)
with wave.open(str(source), 'rb') as f:
    channels, width, rate, count = f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes()
    if (channels, width, rate) != (2, 2, 48000):
        raise ValueError('Expected stereo 16-bit 48 kHz WAV')
    samples = np.frombuffer(f.readframes(count), dtype='<i2').reshape(-1, channels).astype(np.float64)
overlap = rate
fade = np.linspace(0, 1, overlap, endpoint=False)[:, None]
blend = samples[-overlap:] * (1-fade) + samples[:overlap] * fade
loop = np.concatenate([blend, samples[overlap:-overlap]], axis=0)
pcm = np.clip(np.rint(loop), -32768, 32767).astype('<i2')
with wave.open(str(out / 'sea_waves_loop.wav'), 'wb') as f:
    f.setnchannels(channels); f.setsampwidth(width); f.setframerate(rate); f.writeframes(pcm.tobytes())
print(f'{len(pcm)/rate:.2f}s loop; stereo {rate} Hz; 1s crossfade')
