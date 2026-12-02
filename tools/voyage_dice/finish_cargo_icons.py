"""Pack the four original Blender icon renders with small-size drawn contours."""
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def finish(source, destination, preview):
    atlas = Image.new('RGBA', (1024, 256))
    names = ('jade', 'silk', 'ginseng', 'nutmeg')
    inks = ('#164c37', '#163e6a', '#7b5529', '#603c24')
    for column, (name, ink) in enumerate(zip(names, inks)):
        render = Image.open(source / (name + '.png')).convert('RGBA')
        bounds = render.getchannel('A').getbbox()
        assert bounds and min(bounds) > 0 and bounds[2] < render.width and bounds[3] < render.height, name
        piece = render.crop(bounds)
        piece.thumbnail((216, 216), Image.Resampling.LANCZOS)
        tile = Image.new('RGBA', (256, 256))
        tile.alpha_composite(piece, ((256-piece.width)//2, (256-piece.height)//2))
        alpha = tile.getchannel('A')
        yy, xx = np.indices((256, 256)) / 256
        pressure = np.clip(.12 + .60*yy + .21*xx + .14*np.sin(xx*11+yy*9), 0, 1)
        stroke_mask = Image.composite(alpha.filter(ImageFilter.MaxFilter(7)),
                                      alpha.filter(ImageFilter.MaxFilter(3)),
                                      Image.fromarray((pressure*255).astype('uint8')))
        stroke = Image.new('RGBA', tile.size, ink)
        stroke.putalpha(stroke_mask)
        # The thin light edge keeps the small sculpture legible over dark water.
        rim = Image.new('RGBA', tile.size, '#fff4d6')
        rim.putalpha(stroke_mask.filter(ImageFilter.MaxFilter(3)))
        result = Image.alpha_composite(rim, stroke)
        pixels = np.array(tile)
        wash = 1.6*np.sin(xx*19+column)*np.cos(yy*16-column)
        pixels[:,:,:3] = np.clip(pixels[:,:,:3] + wash[:,:,None],0,255).astype('uint8')
        result.alpha_composite(Image.fromarray(pixels))
        atlas.alpha_composite(result, (column*256,0))
    destination.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(destination, optimize=True)
    sheet = Image.new('RGB', (1024, 380), '#eee8d7')
    sheet.paste(atlas, (0,0), atlas)
    draw = ImageDraw.Draw(sheet)
    for column, name in enumerate(names):
        draw.text((column*256+102,248),name.upper(),fill='#274650')
        small = atlas.crop((column*256,0,(column+1)*256,256)).resize((48,48),Image.Resampling.LANCZOS)
        draw.rounded_rectangle((column*256+44,282,column*256+212,366),12,fill='#237888')
        sheet.paste(small,(column*256+74,300),small)
        draw.text((column*256+136,316),'48 px',fill='white')
    sheet.save(preview, quality=94)


if __name__ == '__main__':
    finish(*(Path(arg) for arg in sys.argv[1:]))
