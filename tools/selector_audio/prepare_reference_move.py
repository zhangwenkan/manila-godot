"""Prepare a short reference-derived UI selection candidate, not a full soundtrack.

Input: mono 48 kHz PCM decoding of user-supplied BV1Pe411f7sL.
The character changes at video PTS 5.390; its entrance VFX begins after 5.65.
Only 5.357-5.577 seconds are used. A preceding local noise spectrum reduces
stationary score, with conservative subtraction so the brief gesture survives.
Listening approval is still needed: source separation cannot guarantee no score.
"""
from pathlib import Path
import argparse
import hashlib
import json
import wave
import numpy as np
from scipy import signal

ROOT = Path(__file__).resolve().parents[2]
RATE = 48000


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('reference',type=Path)
    parser.add_argument('--output',type=Path,default=ROOT/'character_preview/cinematic/audio/roster_move.wav')
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    with wave.open(str(args.reference),'rb') as source:
        assert source.getframerate()==RATE and source.getnchannels()==1 and source.getsampwidth()==2
        audio=np.frombuffer(source.readframes(source.getnframes()),dtype='<i2').astype(np.float64)/32768
    start,end=5.357,5.577
    segment=audio[round(start*RATE):round(end*RATE)]
    background=audio[round(5.06*RATE):round(5.31*RATE)]
    window=768; hop=96
    _,_,noise=signal.stft(background,RATE,nperseg=window,noverlap=window-hop)
    f,t,spectrum=signal.stft(segment,RATE,nperseg=window,noverlap=window-hop)
    bed=np.percentile(np.abs(noise)**2,45,axis=1)[:,None]
    power=np.abs(spectrum)**2
    gain=np.sqrt(np.maximum(power-1.15*bed,0)/(power+1e-12))
    # Smooth the mask to avoid isolated ringing bins; retain a low residual floor.
    gain=np.maximum(signal.convolve2d(gain,np.ones((3,3))/9,mode='same',boundary='symm'),.12)
    _,clean=signal.istft(spectrum*gain,RATE,nperseg=window,noverlap=window-hop)
    clean=clean[:len(segment)]
    clean=signal.sosfiltfilt(signal.butter(3,[150,12500],fs=RATE,btype='bandpass',output='sos'),clean)
    def smooth(x):
        x=np.clip(x,0,1); return x*x*(3-2*x)
    time=np.arange(len(clean))/RATE
    fade=smooth(time/.004)*smooth((end-start-time)/.035)
    clean=(clean-np.mean(clean))*fade
    clean*=.66/max(np.max(np.abs(clean)),1e-6)
    pcm=np.round(clean*32767).astype('<i2')
    with wave.open(str(args.output),'wb') as target:
        target.setparams((1,2,RATE,len(pcm),'NONE','not compressed'))
        target.writeframes(pcm.tobytes())
    report=dict(source='User-supplied Bilibili BV1Pe411f7sL',source_sha256=hashlib.sha256(args.reference.read_bytes()).hexdigest(),
        source_interval_seconds=[start,end],video_switch_pts=5.390,output_seconds=len(pcm)/RATE,
        process='local spectral background reduction, 150-12500 Hz bandpass, fades, peak .66',
        subjective_listening=False,isolated_sfx_guaranteed=False,
        output_sha256=hashlib.sha256(args.output.read_bytes()).hexdigest())
    args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    main()
