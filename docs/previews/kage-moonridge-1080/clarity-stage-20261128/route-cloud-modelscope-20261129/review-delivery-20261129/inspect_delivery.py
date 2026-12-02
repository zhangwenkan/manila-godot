from pathlib import Path
from fractions import Fraction
import hashlib
import json
import wave
import av
import numpy as np
from PIL import Image, ImageDraw

SOURCE = Path('C:/Users/derwyn king/Downloads/94af86d4-dcdb-4404-813e-2751164fae3e.mp4')
OUT = Path(__file__).resolve().parent
(OUT / 'frames').mkdir(exist_ok=True)
frames, pts, diffs = [], [], []
with av.open(str(SOURCE)) as media:
    s = media.streams.video[0]
    video = {'codec': s.codec_context.name, 'width': s.width, 'height': s.height,
             'average_rate': str(s.average_rate), 'time_base': str(s.time_base),
             'declared_frames': s.frames, 'stream_duration': float(s.duration*s.time_base) if s.duration else None}
    for i, f in enumerate(media.decode(s)):
        img = f.to_image()
        frames.append(img)
        pts.append(float(f.pts*f.time_base))
        img.save(OUT / 'frames' / f'{i:04d}.png')
        if i:
            a,b = np.asarray(frames[i-1],dtype=np.float32),np.asarray(img,dtype=np.float32)
            diffs.append(float(np.abs(a-b).mean()))
video.update(decoded_frames=len(frames), pts_first=pts[0], pts_last=pts[-1],
             pts_step_max_error=max(abs((b-a)-1/24) for a,b in zip(pts,pts[1:])),
             duration_at_24fps=len(frames)/24,
             identical_adjacent_frames=[i+1 for i,d in enumerate(diffs) if d==0],
             largest_mean_pixel_changes=sorted(enumerate(diffs,1),key=lambda x:x[1],reverse=True)[:8])
for page,start in enumerate(range(0,len(frames),40)):
    indices=list(range(start,min(start+40,len(frames)),2))
    cw,ch,label=384,216,24
    sheet=Image.new('RGB',(cw*4,(ch+label)*5),(20,20,24))
    draw=ImageDraw.Draw(sheet)
    for k,i in enumerate(indices):
        x,y=(k%4)*cw,(k//4)*(ch+label)
        sheet.paste(frames[i].resize((cw,ch),Image.Resampling.LANCZOS),(x,y))
        draw.text((x+8,y+ch+4),f'frame {i:03d} | {pts[i]:.3f}s',fill='white')
    sheet.save(OUT/f'sequence-{page+1}.jpg',quality=94)

audio={}
with av.open(str(SOURCE)) as media:
    if media.streams.audio:
        s=media.streams.audio[0]
        audio={'codec':s.codec_context.name,'sample_rate':s.codec_context.sample_rate,
               'layout':s.codec_context.layout.name,'duration':float(s.duration*s.time_base) if s.duration else None}
        resampler=av.AudioResampler(format='s16',layout='stereo',rate=32000)
        chunks=[]
        for f in media.decode(s):
            for out in resampler.resample(f):
                chunks.append(out.to_ndarray().reshape(-1,2))
        for out in resampler.resample(None):
            chunks.append(out.to_ndarray().reshape(-1,2))
        arr=np.concatenate(chunks)
        audio.update(decoded_samples_per_channel=len(arr),decoded_seconds=len(arr)/32000,
                     peak=float(np.abs(arr.astype(np.float32)).max()/32768),
                     rms=float(np.sqrt(np.mean((arr.astype(np.float32)/32768)**2))))
        with wave.open(str(OUT/'audio-review.wav'),'wb') as wav:
            wav.setnchannels(2);wav.setsampwidth(2);wav.setframerate(32000);wav.writeframes(arr.tobytes())
report={'source':str(SOURCE),'bytes':SOURCE.stat().st_size,'sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'video':video,'audio':audio,'full_decode_success':True,'cloud_job_provenance_not_embedded_or_verified':True}
(OUT/'media-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
