"""Inspect only successful lab output; preserve a playable local review copy."""
from pathlib import Path
import argparse, datetime, hashlib, json, math, shutil, subprocess
import av
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parent
EVIDENCE=ROOT.parents[1]/'docs/previews/kage-moonridge-1080/pi-h3-review'

def inspect(path, expected):
    pictures=[]; changes=[]; means=[]; previous=None
    with av.open(str(path)) as container:
        stream=container.streams.video[0]
        report={'width':stream.width,'height':stream.height,'fps':str(stream.average_rate),
                'codec':stream.codec_context.name,'audio_streams':len(container.streams.audio)}
        wanted=set(np.linspace(0,expected-1,min(expected,8)).round().astype(int).tolist())
        count=0
        for count,frame in enumerate(container.decode(stream),1):
            array=frame.to_ndarray(format='rgb24')
            means.append(float(array.mean()))
            if previous is not None:changes.append(float(np.abs(array.astype(np.int16)-previous).mean()))
            previous=array.astype(np.int16)
            if count-1 in wanted:pictures.append((count-1,Image.fromarray(array)))
    report.update(decoded_frames=count,adjacent_frame_mean_absolute_differences=changes,
                  frame_mean_rgb=means,expected_frames=expected,
                  technical_pass=(count==expected and report['width']==512 and report['height']==288 and report['fps']=='24'))
    with av.open(str(path)) as container:
        if container.streams.audio:
            audio=container.streams.audio[0]
            audio_count=sum(frame.samples for frame in container.decode(audio))
            report.update(audio_sample_rate=audio.rate,decoded_audio_samples=audio_count,
                          audio_duration_seconds=audio_count/audio.rate)
    return report,pictures

def main(stage):
    directory=EVIDENCE/stage
    history=json.loads((directory/'history.json').read_text(encoding='utf-8'))
    assert history['status']['status_str']=='success' and history['status']['completed']
    records=[]
    def walk(value):
        if isinstance(value,dict):
            if str(value.get('filename','')).endswith('.mp4'):records.append(value)
            for child in value.values():walk(child)
        elif isinstance(value,list):
            for child in value:walk(child)
    walk(history['outputs'])
    paths={(ROOT/'output'/r.get('subfolder','')/r['filename']).resolve() for r in records}
    assert len(paths)==1,paths
    source=paths.pop()
    assert source.is_relative_to((ROOT/'output').resolve()) and source.exists()
    expected=5 if stage=='smoke-a' else 124
    report,pictures=inspect(source,expected)
    assert report['technical_pass'],report
    output=directory/'preview.mp4'
    if stage=='smoke-a':shutil.copy2(source,output)
    else:
        command=[imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-nostdin','-n','-i',str(source),
                 '-map','0:v:0','-map','0:a:0?','-frames:v','120','-t','5','-c:v','libx264',
                 '-preset','medium','-crf','14','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k',
                 '-movflags','+faststart',str(output)]
        result=subprocess.run(command,capture_output=True,text=True,encoding='utf-8',errors='replace')
        (directory/'export.log').write_text(result.stderr,encoding='utf-8')
        result.check_returncode()
        report['delivery'],pictures=inspect(output,120)
        assert report['delivery']['technical_pass']
    columns=2; rows=math.ceil(len(pictures)/columns)
    sheet=Image.new('RGB',(columns*512,rows*314),(24,26,31));draw=ImageDraw.Draw(sheet)
    for i,(frame,picture) in enumerate(pictures):
        x=(i%columns)*512;y=(i//columns)*314
        sheet.paste(picture,(x,y+26));draw.text((x+10,y+6),f'{stage} | frame {frame} | {frame/24:.3f}s',fill='white')
    sheet.save(directory/'contact-sheet.jpg',quality=93)
    report.update(source=str(source),preview=str(output),reviewed_at=datetime.datetime.now().astimezone().isoformat(),
                  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),visual_acceptance='pending human/model inspection',
                  purpose='512x288 compatibility sample, not the final 1080p deliverable')
    (directory/'media-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('preview','decoded_frames','width','height','fps','technical_pass')},ensure_ascii=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['smoke-a','five-second-a'])
    main(parser.parse_args().stage)
