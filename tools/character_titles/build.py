"""Build the six lossless selection titles. Requires Pillow, NumPy and Noto Sans SC (variable).
Pass the font path as the first argument if it is not installed in Windows/Fonts.
Flag rasters in flags/ are from https://flagcdn.com/w320/{country}.png.
"""
from math import sqrt
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parents[1] / "character_preview/cinematic/titles"
FONT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("C:/Windows/Fonts/NotoSansSC-VF.ttf")
SCALE = 3
SIZE = (704, 366)
LANCZOS = Image.Resampling.LANCZOS
BICUBIC = Image.Resampling.BICUBIC

# Each outline has a 100-unit cap height. Extra contours cut the counters out of the face.
GLYPHS = {
    "A": (76, "M 0 100 L 25 0 L 52 0 L 76 100 L 51 100 L 47 82 L 28 82 L 24 100 Z", "M 31 63 L 43 63 L 37 32 Z"),
    "B": (70, "M 3 0 L 38 0 Q 68 0 68 25 Q 68 42 54 48 Q 72 53 71 72 Q 70 100 39 100 L 3 100 Z", "M 28 19 L 28 40 L 35 40 Q 45 40 45 29 Q 45 19 35 19 Z", "M 28 58 L 28 80 L 37 80 Q 47 80 47 69 Q 47 58 37 58 Z"),
    "C": (69, "M 69 25 Q 67 0 39 0 Q 6 0 4 29 Q 1 47 2 72 Q 3 101 34 101 Q 60 101 69 76 L 46 70 Q 43 81 36 81 Q 27 81 27 68 L 28 33 Q 28 21 37 21 Q 45 21 46 33 Z"),
    "E": (58, "M 2 100 L 2 0 L 58 0 L 54 22 L 27 22 L 27 39 L 52 39 L 49 59 L 27 59 L 27 79 L 59 79 L 55 100 Z"),
    "F": (59, "M 3 100 L 3 0 L 60 0 L 56 22 L 28 22 L 28 42 L 54 42 L 51 63 L 28 63 L 28 100 Z"),
    "G": (74, "M 72 27 L 49 33 Q 47 21 39 21 Q 29 21 29 35 L 28 66 Q 28 80 39 80 Q 48 80 48 68 L 48 62 L 37 62 L 40 45 L 72 45 L 72 84 Q 61 102 37 102 Q 3 102 3 72 L 4 32 Q 5 0 39 0 Q 68 0 72 27 Z"),
    "I": (30, "M 3 100 L 3 0 L 28 0 L 28 100 Z"),
    "J": (62, "M 37 0 L 62 0 L 62 68 Q 62 101 30 101 Q 6 101 0 83 L 13 66 Q 19 80 28 80 Q 37 80 37 68 Z"),
    "K": (74, "M 3 100 L 3 0 L 28 0 L 28 37 L 49 0 L 77 0 L 48 45 L 77 100 L 48 100 L 32 65 L 28 72 L 28 100 Z"),
    "L": (58, "M 3 100 L 3 0 L 28 0 L 28 78 L 60 78 L 56 100 Z"),
    "M": (85, "M 2 100 L 2 0 L 27 0 L 43 43 L 58 0 L 83 0 L 83 100 L 59 100 L 59 51 L 45 84 L 39 84 L 25 51 L 25 100 Z"),
    "N": (69, "M 3 100 L 3 0 L 25 0 L 48 47 L 48 0 L 71 0 L 71 100 L 50 100 L 26 53 L 26 100 Z"),
    "O": (74, "M 39 0 Q 72 0 72 33 L 71 69 Q 71 101 37 101 Q 3 101 3 69 L 4 33 Q 4 0 39 0 Z", "M 38 21 Q 29 21 29 35 L 28 66 Q 28 80 37 80 Q 47 80 47 66 L 48 35 Q 48 21 38 21 Z"),
    "R": (72, "M 3 100 L 3 0 L 39 0 Q 69 0 69 28 L 69 35 Q 68 53 53 60 L 74 100 L 46 100 L 31 67 L 28 67 L 28 100 Z", "M 28 21 L 28 47 L 35 47 Q 45 47 45 35 L 45 31 Q 45 21 35 21 Z"),
    "S": (69, "M 66 16 L 54 32 Q 43 20 33 20 Q 26 20 26 27 Q 26 33 41 40 Q 68 52 68 71 Q 68 101 33 101 Q 11 101 0 85 L 14 68 Q 24 81 36 81 Q 44 81 44 74 Q 44 68 30 61 Q 3 49 3 29 Q 3 0 34 0 Q 54 0 66 16 Z"),
    "T": (70, "M 0 22 L 4 0 L 72 0 L 68 22 L 47 22 L 47 100 L 22 100 L 22 22 Z"),
    "U": (75, "M 3 0 L 28 0 L 28 66 Q 28 79 38 79 Q 48 79 48 66 L 48 0 L 73 0 L 73 68 Q 73 101 38 101 Q 3 101 3 68 Z"),
    "Y": (74, "M 0 0 L 27 0 L 38 36 L 50 0 L 76 0 L 50 61 L 50 100 L 25 100 L 25 61 Z"),
    "Z": (68, "M 3 22 L 6 0 L 68 0 L 68 16 L 34 78 L 67 78 L 63 100 L 0 100 L 0 83 L 35 22 Z"),
    " ": (18,),
}

def pixels(point):
    return tuple(round(value * SCALE) for value in point)

def mask(size=SIZE):
    return Image.new("L", pixels(size))

def path_points(path):
    tokens = iter(path.split())
    def point():
        return np.array((float(next(tokens)), float(next(tokens))))
    points = []
    for command in tokens:
        if command in ("M", "L"):
            points.append(point())
        elif command == "Q":
            start, control, end = points[-1], point(), point()
            for t in np.linspace(0, 1, 15)[1:]:
                points.append((1-t)**2 * start + 2*t*(1-t)*control + t*t*end)
    return points

def english_line(image, text, left, top, width, height):
    draw = ImageDraw.Draw(image)
    advance = sum(GLYPHS[c][0] + 4 for c in text) - 4
    slant = height * .15
    origin = 0
    for char in text:
        step, *contours = GLYPHS[char]
        for index, path in enumerate(contours):
            polygon = []
            for x, y in path_points(path):
                t = (origin+x) / advance
                level = y / 100
                cap = top + .062*height*t
                base = top + height*(1-.225*t)
                polygon.append(pixels((left+t*(width-slant)+slant*(1-level), cap+(base-cap)*level)))
            draw.polygon(polygon, fill=255 if index == 0 else 0)
        origin += step + 4

def bold_ink(text):
    font = ImageFont.truetype(str(FONT), 148*SCALE)
    font.set_variation_by_axes([900])
    bounds = font.getbbox(text, anchor="lt")
    ink = Image.new("L", (bounds[2]-bounds[0], bounds[3]-bounds[1]))
    ImageDraw.Draw(ink).text((-bounds[0],-bounds[1]), text, font=font, fill=255, anchor="lt")
    return ink.crop(ink.getbbox())

def chinese_line(text, left, top, width, height):
    ink = bold_ink(text).resize(pixels((width,height)), LANCZOS)
    ink = ink.transform(pixels((width+20,height+.08*width+9)), Image.Transform.AFFINE,
                        (1,.105,-15*SCALE,.065,1,-(.065*width+3)*SCALE), resample=BICUBIC)
    result = mask()
    result.paste(ink, pixels((left,top)))
    return result

def shift(image, x, y):
    result = Image.new("L", image.size)
    result.paste(image, pixels((x,y)))
    return result

def outline(image, radius):
    r = round(radius*SCALE)
    arr = np.asarray(image)
    padded = np.pad(arr,r)
    result = arr.copy()
    h,w = result.shape
    for y in range(-r,r+1):
        span = round(sqrt(r*r-y*y))
        for x in range(-span,span+1):
            np.maximum(result,padded[r+y:r+y+h,r+x:r+x+w],out=result)
    return Image.fromarray(result)

def rgb(color):
    return tuple(bytes.fromhex(color))

def mix(a,b,t):
    return tuple(round(x*(1-t)+y*t) for x,y in zip(a,b))

BAND_COLORS = {
    "us": "a54718", "es": "a9344a", "ph": "925a19",
    "cn": "1844c7", "tz": "106f56", "jp": "46445e",
}

def raised_flag(country):
    # Work at the same supersampling resolution as the lettering. Both the
    # silhouette and the flag artwork follow the same fold.
    with Image.open(HERE / "flags" / (country + ".png")) as original:
        source = original.convert("RGB")
    width = 43.0
    height = width * source.height / source.width
    size = pixels((60, 47))
    y, x = (np.indices((size[1], size[0]), dtype=float) + .5) / SCALE
    left = (60 - width) / 2
    u = (x - left) / width
    phase = 2 * np.pi * u - .35
    top = 21 - height / 2 - .145 * height * np.sin(phase)
    span = height * (1 - .065 * np.clip(u, 0, 1))
    v = (y - top) / span

    # Prefilter the original before mapping it onto the face, including the
    # small stars, stripes and coat of arms. The free end turns away slightly.
    source = source.resize(pixels((width, height)), LANCZOS)
    sample_u = np.clip(u + .017 * np.sin(2*np.pi*u), 0, 1)
    sx = np.clip((sample_u * source.width).astype(int), 0, source.width-1)
    sy = np.clip((v * source.height).astype(int), 0, source.height-1)
    pigment = np.asarray(source)[sy, sx].astype(float)
    distance = np.minimum.reduce((x-left, left+width-x, y-top, top+span-y))
    coverage = np.clip(.5 + SCALE * distance, 0, 1)
    alpha = Image.fromarray(np.uint8(255 * coverage))

    light = np.cos(phase)
    face = pigment * (.93 + .155 * light[..., None])
    face += (6 * np.maximum(light, 0))[..., None]
    # Light catches the raised upper and hoist edges. The underside keeps
    # the pigment of each stripe instead of acquiring a dark uniform border.
    rim = np.clip(1 - np.minimum(y-top, (x-left)*1.4) / 1.05, 0, 1)
    face += (np.array([255,246,224]) - face) * (.46 * rim[..., None])
    face *= (1 - .13 * np.clip(1 - (top+span-y)/.8, 0, 1))[..., None]
    side = np.clip(pigment * .47 + [12,10,16], 0, 255).astype("uint8")

    icon = Image.new("RGBA", size)
    shadow = Image.new("RGBA", size, (12,9,19))
    shadow.putalpha(alpha.filter(ImageFilter.GaussianBlur(1.15*SCALE)).point(lambda a: round(a*.68)))
    icon.alpha_composite(shadow, pixels((1.3,3.5)))
    edge = Image.fromarray(side).convert("RGBA")
    edge.putalpha(alpha)
    for step in range(round(1.9*SCALE), 0, -1):
        icon.alpha_composite(edge, (round(step*.35), step))
    front = Image.fromarray(np.clip(face,0,255).astype("uint8")).convert("RGBA")
    front.putalpha(alpha)
    icon.alpha_composite(front)
    return icon

def plate(role, country):
    # Geometry in the reference's unrotated plane. Only the flag tile projects
    # above the ribbon. The far end tapers to a single narrow shadow.
    color = rgb(BAND_COLORS[country])
    shade = mix(color,(3,7,22),.65)
    bottom = mix(color,(5,11,33),.32)
    glint = mix(color,(201,225,255),.42)
    letters = bold_ink(role)
    cap_height = 24
    cap_width = round(cap_height*letters.width/letters.height*.78)
    letters = letters.resize(pixels((cap_width,cap_height)),LANCZOS)
    letters = letters.transform(pixels((cap_width+9,cap_height)), Image.Transform.AFFINE,
                                (1,.27,-.27*cap_height*SCALE,0,1,0), resample=BICUBIC)
    end = 81 + cap_width + 23
    size = (end+3,64)
    im = Image.new("RGBA",pixels(size))
    def polygon(points, fill):
        ImageDraw.Draw(im).polygon([pixels(p) for p in points],fill=fill)
    def face(points, start, finish, horizontal):
        alpha = mask(size)
        ImageDraw.Draw(alpha).polygon([pixels(p) for p in points],fill=255)
        length = alpha.width if horizontal else alpha.height
        ramp = np.linspace(start,finish,length).astype(np.uint8)
        line = ramp[None,:,:] if horizontal else ramp[:,None,:]
        layer = Image.fromarray(line).resize(im.size,Image.Resampling.BILINEAR)
        im.paste(layer,(0,0),alpha)

    polygon([(3,58),(25,11),(end,14),(end-8,52.5),(end-11,55),(4,60)],shade)
    face([(5,56.5),(25,10),(end,13.5),(end-8.4,51),(end-10,53),(6,57)],
         mix(color,shade,.16),mix(color,(110,145,220),.065), True)
    polygon([(65,10.5),(end,13.5),(end-1,14.5),(65,11.7)],mix(color,glint,.63))
    polygon([(70,55.8),(end-10,52),(end-11,54),(68,57.3)],bottom)

    # One lit upper-left edge and a narrow dark lower edge, as on the rabbit tile.
    polygon([(1.5,57.7),(24,3.5),(78.5,5),(64,54.8),(4,59.3)],shade)
    face([(4.5,55.5),(25.5,4.3),(78.5,5),(64,53.4),(5,57.5)],
         mix(color,glint,.84),bottom,False)
    face([(10,52),(27.4,8.4),(74.7,8.8),(61.5,50.5)],
         mix(color,shade,.05),mix(color,shade,.38),True)
    polygon([(27.4,8.4),(74.7,8.8),(73.8,11),(29,10.2),(13.5,49),(10,52)],
            mix(color,(4,12,35),.36))
    polygon([(25.5,4.3),(78.5,5),(77,6),(26.8,6.1),(8.3,52.8)],glint)

    im.alpha_composite(raised_flag(country), pixels((13,8)))
    text_xy = pixels((80,21))
    im.paste(mix(shade,(12,10,24),.28),(text_xy[0],text_xy[1]+round(1.4*SCALE)),letters)
    im.paste((255,250,234),text_xy,letters)
    return im.rotate(7.5,BICUBIC,expand=True)

# English line composition, Chinese bounds, raised plaque origin and material color.
ART = {
    "jack": ([("JACK",12,11,548,184)], "杰克",(63,224,211,96), "COWBOY","us",(309,230),"995124"),
    "carmen": ([("CARMEN",12,11,676,184)], "卡门",(81,224,228,101), "CAPTAIN","es",(345,224),"a85162"),
    "lakan": ([("LAKAN",44,9,385,101),("BAUTISTA",12,112,590,101)], "拉坎·巴蒂斯塔",(38,236,365,65), "MERCHANT","ph",(427,219),"91632e"),
    "li": ([("LI YUNLONG",12,22,670,163)], "李云龙",(62,222,267,87), "GENERAL","cn",(370,218),"526b82"),
    "izefia": ([("IZEFIA",12,11,607,182)], "伊泽菲亚",(51,224,309,78), "MUSICIAN","tz",(391,217),"377768"),
    "kage": ([("KAGE",12,11,550,184)], "影",(74,224,111,99), "NINJA","jp",(224,229),"545361"),
}

def build(key, spec):
    lines, chinese, bounds, role, country, badge_pos, material = spec
    en = mask()
    for line in lines:
        english_line(en,*line)
    cn = chinese_line(chinese,*bounds)
    ink = rgb(material)
    edge = mix(ink,(21,14,24),.79)
    bevel = mix(ink,(36,24,31),.45)
    core = ImageChops.lighter(outline(en,3.8),outline(cn,2.4))
    art = Image.new("RGBA", core.size)
    for depth in range(12,-1,-1):
        color = mix(edge,bevel,(12-depth)/21)
        art.paste(color,(0,0),shift(core,-depth*.7,depth))
    face = ImageChops.lighter(en,cn)
    art.paste(mix(ink,(229,192,159),.34),(0,0),shift(face,-.9,1.4))
    art.paste((255,246,228),(0,0),en)
    art.paste((255,240,222),(0,0),cn)
    art.alpha_composite(plate(role,country),pixels(badge_pos))
    image = art.resize(tuple(s*2 for s in SIZE),LANCZOS)
    image.save(OUTPUT/(key+".webp"),lossless=True,method=6)

if __name__ == "__main__":
    OUTPUT.mkdir(parents=True,exist_ok=True)
    for key, spec in ART.items():
        build(key,spec)
