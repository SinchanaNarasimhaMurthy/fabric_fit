from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np

PARTS = ["Top", "Belt", "Bottom", "Uncolored", "Jacket", "Waistcoat", "Sweater", "Coat", "Tie", "Accessory"]
MATERIALS = ["Cotton", "Silk", "Net", "Nylon", "Polyester", "Denim", "Linen",
             "Velvet", "Leather", "Wool", "Satin", "Plain"]


def menswear():
    im = Image.new("RGB", (600,700), "white")
    d = ImageDraw.Draw(im)
    def line(*points, width=3):
        d.line(points, "#34333e", width, joint="curve")
    for s in [-1,1]:
        def side(*points, width=3):
            line(*[(300+s*x,y) for x,y in points], width=width)
        side((0,35),(39,35),(54,51),(128,78),(191,195),(131,228),
             (101,177),(91,296),(0,296))
        side((39,35),(0,93),(32,113),(54,51))
        side((0,93),(0,296),width=2)
        side((101,177),(110,112),width=2)
        side((184,182),(124,215),width=2)
        side((91,296),(93,319),(0,319))
        side((93,319),(105,387),(92,659),(20,659),(0,404))
        side((20,644),(93,644),width=2)
        side((53,319),(64,349),(104,376),width=2)
        side((56,395),(54,621),width=1)
        side((55,296),(55,319),width=2)
    line((300,319),(300,404),width=2)
    line((340,144),(384,144),(381,185),(361,193),(342,185),(340,144),width=2)
    d.rectangle((281,297,319,318),outline="#34333e",width=3)
    for y in range(124,290,35):
        d.ellipse((304,y,310,y+6),fill="#34333e")
    return im


def panels(image, mask, threshold, gap):
    # Label horizontal runs of white space connected across consecutive rows.
    lines = image.convert("L").point(lambda v: 255 if v < threshold else 0)
    if gap:
        lines = lines.filter(ImageFilter.MaxFilter(2*gap+1)).filter(ImageFilter.MinFilter(2*gap+1))
    inside = (np.asarray(mask)>127) & (np.asarray(lines)==0)
    return connected_regions(inside)


def connected_regions(inside):
    labels = np.zeros(inside.shape, np.int32)
    parents = [0]
    def root(i):
        while i != parents[i]:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i
    for y,row in enumerate(inside):
        edges = np.flatnonzero(np.diff(np.r_[False,row,False]))
        for a,b in edges.reshape(-1,2):
            prev = labels[y-1,a:b]
            ids = set(prev[prev>0].tolist())
            if ids:
                idx = root(ids.pop())
                for other in ids:
                    parents[root(other)] = idx
            else:
                idx = len(parents)
                parents.append(idx)
            labels[y,a:b] = idx
    labels = np.array([root(i) for i in range(len(parents))])[labels]
    counts = np.bincount(labels.ravel())
    keep = np.flatnonzero(counts >= max(10,inside.sum()*.0003))
    keep = keep[keep!=0]
    lookup = np.zeros(len(counts),np.int32)
    lookup[keep] = np.arange(1,len(keep)+1)
    return lookup[labels]


def dress_mask(image, mask, threshold, gap, start=15):
    """Bridge open skirt folds using only the main connected silhouette."""
    if mask is None:
        mask = image.convert("L").point(lambda v: 255 if v < threshold else 0)
    radius = max(1, min(gap, 5))
    expanded = mask.filter(ImageFilter.MaxFilter(2*radius+1))
    ids = connected_regions(np.asarray(expanded)>127)
    counts = np.bincount(ids.ravel())
    if len(counts)<2:
        return None
    main = (ids==1+counts[1:].argmax()) & (np.asarray(mask)>127)
    rows = np.flatnonzero(main.any(axis=1))
    if not len(rows):
        return None
    first = rows[0]+round((rows[-1]-rows[0])*start/100)
    skirt = main[first:]
    # Only span rows that have outline pixels on both sides.
    skirt[:] = (np.maximum.accumulate(skirt,axis=1) &
                np.maximum.accumulate(skirt[:,::-1],axis=1)[:,::-1])
    return Image.fromarray(main.astype("uint8")*255).filter(ImageFilter.GaussianBlur(.65))


def waist(image, mask):
    x,y,r,b = mask.getbbox()
    h = b-y
    darkness = 255-np.asarray(image.convert("L"))[y:b,x:r]
    mid = darkness[:,darkness.shape[1]//3:2*darkness.shape[1]//3]
    if h < 40 or mid.shape[1]<4:
        return (42,46)
    score = mid.mean(axis=1)
    candidates = np.arange(int(.26*h),int(.61*h))
    best, pair = 0, (42,46)
    for i in candidates:
        for j in range(i+max(3,round(.018*h)),i+round(.075*h)):
            value = min(score[i],score[j]) - abs((j-i)/h-.04)*350
            if value>max(best,60):
                best,pair = value,(round(i*100/h),round(j*100/h))
    return pair


def separate(mask, labels, bounds, overrides, follow=True):
    _,top,_,bottom = mask.getbbox()
    lo,hi = [top+round(p*(bottom-top)/100) for p in bounds]
    rows = np.arange(labels.shape[0])[:,None]
    base = np.where(rows<lo,0,np.where(rows<hi,1,2))
    groups = np.broadcast_to(base,labels.shape).copy()
    info = {}
    yy,xx = np.nonzero(labels)
    ids = labels[yy,xx]
    order = np.argsort(ids,kind="stable")
    offsets = np.cumsum(np.bincount(ids,minlength=1))
    for n in range(1,len(offsets)):
        indices = order[offsets[n-1]:offsets[n]]
        ys,xs = yy[indices],xx[indices]
        if not len(ys):
            continue
        shares = np.bincount(base[ys,0],minlength=3)/len(ys)
        part = int(shares.argmax())
        # Keep a single unbroken garment splittable across the waist.
        if follow and (shares[part]>.80 or (hi>lo and shares[1]>.5) or
                       (shares[0]>.5 and shares[2]<.45 and ys.min()<lo-(bottom-top)*.15)):
            groups[ys,xs] = part
        if n in overrides:
            groups[ys,xs] = overrides[n]
        k = ((xs-xs.mean())**2+(ys-ys.mean())**2).argmin()
        info[n] = (int(xs[k]),int(ys[k]))
    return groups,info,(lo,hi)


def guide(image, groups, labels, centers, cuts):
    colors = np.array([[139,202,208],[244,183,88],[203,156,210],[220,220,220],[119,158,235],[210,142,101],[121,189,128],[158,155,197],[238,113,143],[235,210,120]])
    tint = np.where((labels>0)[...,None],colors[groups],255)
    result = Image.fromarray((np.asarray(image)*tint/255).astype('uint8'))
    draw = ImageDraw.Draw(result)
    for y in set(cuts):
        draw.line((0,y,image.width,y),fill="#aa3754",width=1)
    font = ImageFont.load_default(size=13)
    for n,(x,y) in centers.items():
        draw.rounded_rectangle((x-11,y-9,x+11,y+9),5,fill="#302334")
        draw.text((x,y),str(n),fill="white",anchor="mm",font=font)
    return result


def compose(image, mask, groups, styles, render):
    result = image.copy()
    for i,style in enumerate(styles):
        if not style or not style[2]:
            continue
        region = Image.fromarray(np.where(groups==i,np.asarray(mask),0).astype('uint8'))
        box = region.getbbox()
        if box:
            result.paste(render(result.crop(box),region.crop(box),*style),box)
    return result

