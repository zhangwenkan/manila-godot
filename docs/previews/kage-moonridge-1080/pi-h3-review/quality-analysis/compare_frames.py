from pathlib import Path
import av
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
old = ROOT / 'docs/previews/kage-moonridge/Kage-月下越脊.mp4'
new = HERE.parent / 'five-second-a/preview.mp4'
def frames(path, selected):
    result = {}
    with av.open(str(path)) as stream:
        for n, frame in enumerate(stream.decode(video=0)):
            if n in selected:
                result[n] = frame.to_image()
    return result
def comparison(indices, filename):
    previous = frames(old, indices)
    current = frames(new, indices)
    sheet = Image.new('RGB', (1280, 384 * len(indices)), '#15181e')
    draw = ImageDraw.Draw(sheet)
    for row, index in enumerate(indices):
        for col, (name, source) in enumerate([('Original H3 640x480', previous[index]), ('pi-H3 512x288', current[index])]):
            ratio = min(640/source.width, 360/source.height)
            picture = source.resize((round(source.width*ratio), round(source.height*ratio)), Image.Resampling.LANCZOS)
            x = col*640 + (640-picture.width)//2
            y = row*384+24
            sheet.paste(picture, (x,y))
            draw.text((col*640+10,row*384+6), f'{name} | {index/24:.3f}s | frame {index}', fill='white')
    sheet.save(HERE / filename, quality=94)
comparison([0, 24, 36, 42, 54, 66], 'motion-side-by-side.jpg')
comparison([0, 6, 12, 18, 24], 'petals-side-by-side.jpg')
print(str(HERE / 'motion-side-by-side.jpg'))
print(str(HERE / 'petals-side-by-side.jpg'))
