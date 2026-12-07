"""Deterministic original sound bed; periodic synthesis avoids loop seam clicks."""
from pathlib import Path
import numpy as np
import wave, json
ROOT=Path(__file__).resolve().parents[2]
rate=22050;seconds=32;n=rate*seconds
t=np.arange(n)/rate
f=np.fft.rfftfreq(n,1/rate)
rng=np.random.default_rng(20261207)
def band(low,high):
    shape=(1-np.exp(-(f/low)**4))*np.exp(-(f/high)**2)/np.sqrt(np.maximum(f,20))
    z=(rng.normal(size=len(f))+1j*rng.normal(size=len(f)))*shape
    z[0]=0;z[-1]=z[-1].real
    x=np.fft.irfft(z,n);return x/np.std(x)
shared=band(90,1200)
envelope=.62+.19*np.sin(t*2*np.pi*3/seconds)+.11*np.sin(t*2*np.pi*7/seconds+1.2)
left=.12*shared*envelope+.018*band(450,2400)
right=.10*np.roll(shared,63)*envelope+.018*band(450,2400)
samples=np.column_stack([left,right])
pcm=np.clip(samples*32767,-32768,32767).astype('<i2')
target=ROOT/'demo/tropical_harbor_3d/assets/auction/deck_sea_air.wav'
with wave.open(str(target),'wb') as w:
    w.setnchannels(2);w.setsampwidth(2);w.setframerate(rate);w.writeframes(pcm.tobytes())
report={'seconds':seconds,'sample_rate':rate,'channels':2,'source':'Original deterministic periodic filtered noise synthesis; not a field recording.',
        'peak':float(np.abs(samples).max()),'rms':float(np.sqrt(np.mean(samples**2))),
        'seam_step_pcm':(pcm[0].astype(int)-pcm[-1].astype(int)).tolist()}
(ROOT/'docs/previews/deck-life-20261207/audio-check.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report))
