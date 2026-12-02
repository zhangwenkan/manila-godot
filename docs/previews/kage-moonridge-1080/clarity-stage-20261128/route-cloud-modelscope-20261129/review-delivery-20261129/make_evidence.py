from pathlib import Path
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parent
chosen = [8, 22, 58, 90, 108, 119]
canvas = Image.new('RGB', (1280, 1140), '#17191e')
draw = ImageDraw.Draw(canvas)
for k, frame in enumerate(chosen):
    x, y = k%2*640, k//2*380
    img = Image.open(root/'frames'/f'{frame:04d}.png')
    canvas.paste(img.resize((640,360),Image.Resampling.LANCZOS),(x,y))
    draw.text((x+8,y+362), f'{frame/24:.3f}s  |  frame {frame}', fill='white')
canvas.save(root/'review-evidence.jpg',quality=95)
