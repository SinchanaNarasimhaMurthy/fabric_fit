from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageColor
import numpy as np


def sample():
    canvas = Image.new("RGB", (1800, 2100), "white")
    pen = ImageDraw.Draw(canvas)

    def path(start, *segments, width=2, ink="#443840"):
        p = np.array(start)
        points = [tuple(p * 3)]
        for segment in segments:
            a, b, c = np.reshape(segment, (3, 2))
            for t in np.linspace(0, 1, 51):
                s = 1 - t
                points.append(tuple(3 * (s**3*p + 3*s*s*t*a + 3*s*t*t*b + t**3*c)))
            p = c
        for side in (1, -1):
            pen.line([(900 + side*(x-900), y) for x, y in points], ink, width*3)

    path((300, 151), (330,124,358,125,354,46), (362,43,375,47,379,51),
         (370,124,398,143,405,150), (403,186,368,226,366,262),
         (425,337,471,493,543,617), (506,620,494,659,445,642),
         (398,671,361,637,333,651), (322,655,310,656,300,656), width=3)
    path((300,245), (322,245,349,243,368,242))
    path((300,268), (325,268,347,266,366,262))
    path((350,244), (351,211,390,157,353,129), width=1)
    path((300,164), (321,145,341,139,355,138), width=1)
    for start, end, stop in [(317,333,650),(331,397,586),(348,445,641),(359,502,605)]:
        path((start,267), (start+12,333,end-33,stop-109,end,stop),
             width=1, ink="#92848a")
    path((300,644), (369,619,390,664,445,630), (488,644,516,602,536,607), width=1)
    return canvas.resize((600,700), Image.Resampling.LANCZOS)


def ignore_frame(image, threshold):
    """Remove paired border lines from the detection copy, keeping pixel coordinates."""
    dark = np.asarray(image.convert("L")) < threshold

    def bounds(lines):
        depth = max(1, len(lines)//7)
        near = np.flatnonzero(lines[:depth])
        far = np.flatnonzero(lines[::-1][:depth])
        if not len(near) or not len(far):
            return 0, len(lines)
        def thickness(indices):
            breaks = np.flatnonzero(np.diff(indices)>2)
            return int(indices[breaks[0] if len(breaks) else -1])+1
        return thickness(near), len(lines)-thickness(far)

    top,bottom = bounds(dark.mean(axis=1)>.72)
    left,right = bounds(dark.mean(axis=0)>.72)
    if (left,top,right,bottom)==(0,0,*image.size):
        return image
    # Removing the horizontal bars can leave very thin vertical rails.
    if top and not left:
        left,right = bounds(dark[top:bottom].mean(axis=0)>.72)
    clean = Image.new("RGB",image.size,"white")
    clean.paste(image.crop((left,top,right,bottom)),(left,top))
    return clean


def silhouette(image, threshold, gap):
    ink = image.convert("L").point(lambda v: 255 if v < threshold else 0)
    padded = ImageOps.expand(ink, gap+2)
    if gap:
        padded = padded.filter(ImageFilter.MaxFilter(2*gap+1))
    ImageDraw.floodfill(padded, (0,0), 128)
    filled = padded.point(lambda v: 0 if v == 128 else 255)
    if gap:
        filled = filled.filter(ImageFilter.MinFilter(2*gap+1))
    region = ImageOps.crop(filled, gap+2)
    if np.count_nonzero(np.asarray(region) > np.asarray(ink)) < image.width*image.height*.005:
        return None
    return region.filter(ImageFilter.GaussianBlur(.65))


BLENDS = ["Top to bottom", "Side to side", "Diagonal", "Centre outwards"]


def render(image, mask, fabric, color, opacity, scale, ruffles, photo=None, repeat=True, blend=None):
    left, top, right, bottom = mask.getbbox()
    y, x = np.indices((image.height, image.width), dtype=np.float32)
    h = (y-top)/max(bottom-top,1)
    u = (x-(left+right)/2)/max(right-left,1)
    wave = 46*u/(.49+.55*h) + .6*np.sin(7*h+u*8)
    folds = np.sin(wave)
    edge = np.clip((h-.68-.025*np.cos(wave))*30,0,1)
    r = ruffles/100
    a = (x+3*folds)*100/scale
    b = (y+edge*r*6*folds)*100/scale
    shade = .94+.07*folds
    if fabric == "Cotton":
        grain = np.random.default_rng(12).normal(0,.036,x.shape)
        shade += .054*(np.sin(a*2)+np.sin(b*2))+grain
    elif fabric == "Silk":
        shade += .16*folds+.43*np.exp(-10*(folds-.67)**2)+.04*np.cos(b*.6)
    elif fabric == "Nylon":
        shade += .22*np.maximum(folds,0)**6+.045*np.cos(2*a+b)
    elif fabric == "Polyester":
        shade += .1*np.cos(wave*2)+.04*np.sin(2*b)*np.cos(2*a)
    elif fabric == "Denim":
        shade += .14*np.sin(1.7*a+1.2*b)+.08*np.cos(a*2.7)
    elif fabric == "Linen":
        shade += .09*np.sin(a*1.5+.3*np.sin(b/6))+.1*np.cos(b*1.3)
    elif fabric == "Velvet":
        shade += -.16+.23*folds+.13*np.cos(wave*.5)
    elif fabric == "Leather":
        shade += .12*np.cos(wave)+np.random.default_rng(6).normal(0,.055,x.shape)
    elif fabric == "Wool":
        shade += .14*np.sin(a*.8+np.abs(np.cos(b*.42))*2)+.065*np.cos(b*2)
    elif fabric == "Satin":
        shade += .33*np.cos(wave*.65)+.17*np.cos(wave*1.3)
    elif fabric == "Plain":
        shade.fill(1)
    elif fabric == "Net":
        mesh = np.maximum(np.cos((a+b)*.74),np.cos((a-b)*.74))
        opacity = opacity*(.31+.69*np.clip((mesh-.58)*4,0,1))
    shade += r*edge*(.23*np.sin(wave*2)+.1*np.cos(wave*4))
    shade -= r*.24*np.exp(-((h-.68-.025*np.cos(wave))/.009)**2)
    rgb = np.array(ImageColor.getrgb(color), dtype=np.float32)
    if blend:
        shades, direction = blend
        stops = np.array([ImageColor.getrgb(c) for c in (color, *shades)])
        t = dict(zip(BLENDS, (h, u+.5, (h+u+.5)/2, np.abs(u)*2)))[direction]
        places = np.linspace(0, 1, len(stops))
        rgb = np.stack([np.interp(t, places, stops[:,k]) for k in range(3)], -1).astype(np.float32)
    if photo is not None:
        if repeat:
            # Scale the longest side to limit memory even for panoramic photos.
            factor = max(1,round(min(image.size)*scale/300))/max(photo.size)
            size = tuple(max(1,round(v*factor)) for v in photo.size)
            tile = np.asarray(photo.resize(size, Image.Resampling.LANCZOS))
            pattern = tile[np.arange(image.height)[:,None]%size[1],np.arange(image.width)%size[0]]
        else:
            pattern = np.asarray(ImageOps.fit(photo,image.size,Image.Resampling.LANCZOS))
        coverage = pattern[...,3:4].astype(np.float32)/255
        rgb = pattern[...,:3]*coverage + rgb*(1-coverage)
    dye = shade[...,None]*rgb + np.maximum(shade[...,None]-1,0)*105
    alpha = (np.asarray(mask,dtype=np.float32)/255*opacity/100)[...,None]
    result = np.asarray(image)*(1-alpha+alpha*np.clip(dye,0,255)/255)
    return Image.fromarray(np.rint(result).astype("uint8"))



def flatten_paper(image):
    """Even out grey or shadowed paper on the detection copy."""
    gray = np.asarray(image.convert("L"))
    paper = Image.fromarray(gray).filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(15))
    even = gray.astype(np.float32)*255/np.maximum(np.asarray(paper, dtype=np.float32), 1)
    return Image.fromarray(np.clip(even,0,255).astype("uint8")).convert("RGB")
