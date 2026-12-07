"""Create short original material sounds for the election props."""
import math
import random
import struct
import wave
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
ASSETS=ROOT/'demo/tropical_harbor_3d/assets/auction'
RATE=48000
rng=random.Random(8312)
for kind,duration in [('detent',.065),('paper',.29),('latch',.18),('token',.32)]:
    samples=[]
    filtered=0.0
    for index in range(round(RATE*duration)):
        t=index/RATE
        noise=rng.uniform(-1,1)
        filtered=.72*filtered+.28*noise
        if kind=='paper':
            envelope=math.sin(math.pi*t/duration)**1.3
            value=(noise-filtered)*envelope*.21*(.65+.35*math.sin(t*57)**2)
        elif kind=='detent':
            value=math.exp(-t*95)*(.22*filtered+.22*math.sin(2*math.pi*1050*t)+.12*math.sin(2*math.pi*1730*t))
        else:
            frequencies=[430,1070,1930] if kind=='token' else [260,740,1390]
            value=sum(math.sin(2*math.pi*f*t)*math.exp(-t*(22+i*12))*.12/(1+i*.5) for i,f in enumerate(frequencies))
            value+=filtered*.25*math.exp(-t*90)
            # A subdued second contact as the token settles in its well.
            if kind=='token' and t>.10:
                value+=.065*math.sin(2*math.pi*850*(t-.10))*math.exp(-(t-.10)*65)
        value*=min(1,t/.001)*min(1,(duration-t)/.008)
        samples.append(max(-32767,min(32767,round(value*32767))))
    with wave.open(str(ASSETS/('election_'+kind+'.wav')),'wb') as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(RATE)
        output.writeframes(struct.pack('<'+'h'*len(samples),*samples))
    print(kind,len(samples))
