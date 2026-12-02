"""Original deterministic UI Foley/synthesis; no samples or third-party recordings.

Run from any directory with Python 3. Outputs 48 kHz mono PCM WAVs used by Godot.
"""
from pathlib import Path
import array
import hashlib
import json
import math
import random
import sys
import wave

RATE = 48000
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'character_preview/cinematic/audio'


def smooth(value):
    value = min(1.0, max(0.0, value))
    return value * value * (3.0 - 2.0 * value)


def render(kind):
    duration = .15 if kind == 'move' else .52
    rng = random.Random(20261129 if kind == 'move' else 29112026)
    signal = []
    slow_noise = fast_noise = 0.0
    for i in range(round(duration * RATE)):
        t = i / RATE
        noise = rng.uniform(-1.0, 1.0)
        fast_noise += .48 * (noise - fast_noise)
        slow_noise += .055 * (noise - slow_noise)
        band = fast_noise - slow_noise
        if kind == 'move':
            # Dry tactile tick, a brief rising air flick, then a soft glass ping.
            tick = .45 * band * math.exp(-t / .008)
            flick = .15 * band * math.exp(-((t - .018) / .014) ** 2)
            ping = .28 * math.sin(math.tau * (1450*t + 720*.016*(1-math.exp(-t/.016))))
            ping *= math.exp(-t/.027) * smooth(t/.0015)
            body = .17 * math.sin(math.tau*(310*t+160*.008*(1-math.exp(-t/.008)))) * math.exp(-t/.013)
            sample = tick + flick + ping + body
        else:
            # A low latch and metallic catch resolve into a restrained fifth.
            latch = .44 * math.sin(math.tau*(95*t+120*.018*(1-math.exp(-t/.018)))) * math.exp(-t/.040)
            catch = .31 * band * math.exp(-t/.012)
            ping = 0.0
            for offset, freq, weight, decay in [(.024, 784, .17, .095), (.042, 1176, .13, .12), (.058, 1568, .07, .105)]:
                age = max(0.0, t-offset)
                ping += weight * math.sin(math.tau*freq*age) * math.exp(-age/decay) * smooth(age/.003)
            sample = latch + catch + ping
        sample *= smooth(t/.0008) * smooth((duration-t)/.020)
        signal.append(sample)
    # Fade-integrated DC correction keeps both endpoints at digital silence.
    weights = [smooth(i/RATE/.005)*smooth((duration-i/RATE)/.020) for i in range(len(signal))]
    correction = sum(signal)/sum(weights)
    signal = [s-correction*w for s,w in zip(signal,weights)]
    gain = (.68 if kind == 'move' else .79) / max(abs(s) for s in signal)
    pcm = array.array('h', (round(s*gain*32767) for s in signal))
    if sys.byteorder != 'little':
        pcm.byteswap()
    path = OUT / f'roster_{kind}.wav'
    with wave.open(str(path), 'wb') as output:
        output.setparams((1,2,RATE,len(signal),'NONE','not compressed'))
        output.writeframes(pcm.tobytes())
    return dict(file=path.name, duration=duration, frames=len(signal), sample_rate=RATE,
                peak=max(abs(s*gain) for s in signal),
                rms=math.sqrt(sum((s*gain)**2 for s in signal)/len(signal)),
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind', choices=('move','lock','both'), default='lock',
                        help='Default preserves the newer reference-derived move sound.')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    report = [render(kind) for kind in (('move','lock') if args.kind=='both' else (args.kind,))]
    print(json.dumps(report, indent=2))
