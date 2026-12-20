"""Synthetic front-view garment panels and a nearest-neighbor classifier."""
import numpy as np
from PIL import Image, ImageDraw
from outfit import panels

LAYERS = {"Jacket & tie":4, "Waistcoat & tie":5, "Sweater":6, "Long coat":7}


def design(kind, seed=0):
    rng = np.random.default_rng(seed)
    layer = LAYERS[kind]
    labels = Image.new("L",(400,600),3)
    sketch = Image.new("RGB",labels.size,"white")
    pen, target = ImageDraw.Draw(sketch), ImageDraw.Draw(labels)
    width = int(rng.integers(68,88))
    waist = int(rng.integers(222,258))
    hem = waist + {4:48,5:21,6:3,7:138}[layer]
    neck = int(rng.integers(21,34))
    spread = int(rng.integers(18,52))
    def shape(part,*points):
        path = [(200+side*x,y) for x,y in points]
        target.polygon(path,fill=part)
        pen.polygon(path,fill="white",outline="#302b36",width=2)
    for side in (1,-1):
        shape(2,(0,waist),(width-9,waist),(width,320),(width-8,568),(12,568),(0,327))
        shape(1,(0,waist-10),(width-7,waist-10),(width-7,waist+8),(0,waist+8))
        sleeve = 0 if layer==5 else layer
        shape(sleeve,(width,56),(width+spread,158),(width+spread+7,295),
              (width+spread-28,300),(width-25,143))
        shape(sleeve,(width+spread+7,295),(width+spread+8,312),
              (width+spread-27,317),(width+spread-28,300))
    shape(0,(-neck,30),(neck,30),(width,56),(width-12,waist-10),
          (12,waist-10),(-12,waist-10),(-width+12,waist-10),(-width,56))
    if layer!=6:
        shape(8,(-12,42),(12,42),(7,64),(15,167),(0,187),(-15,167),(-7,64))
        shape(8,(-12,42),(12,42),(7,64),(-7,64))
    for side in (1,-1):
        shape(0,(0,42),(neck,30),(neck+8,42),(18,74))
    if layer==6:
        shape(6,(-neck-7,40),(0,91),(neck+7,40),(width,56),(width-9,hem),
              (-width+9,hem),(-width,56))
        shape(6,(-width+9,hem-16),(width-9,hem-16),(width-9,hem),(-width+9,hem))
    else:
        for side in (1,-1):
            shape(layer,(neck+6,40),(width,56),(width-12,waist-30),
                  (width-5,hem-10),(18,hem),(0,waist-36),(0,166))
            if layer!=5:
                shape(layer,(neck+6,40),(width-13,71),(width-28,77),
                      (width-12,91),(0,188),(0,166))
            shape(layer,(22,hem-64),(width-17,hem-70),(width-16,hem-59),(23,hem-53))
        for y in range(180,waist-30,21):
            pen.ellipse((196,y,204,y+8),fill="#302b36")
    return sketch, np.asarray(labels)


def features(ids, box):
    left,top,right,bottom = box
    y,x = np.nonzero(ids)
    n = ids[y,x]
    count = np.bincount(n,minlength=1)
    def axis(values,start,length):
        v = (values-start)/max(length,1)
        low,high = np.ones(len(count)),np.zeros(len(count))
        np.minimum.at(low,n,v)
        np.maximum.at(high,n,v)
        return np.bincount(n,weights=v,minlength=len(count))/count.clip(1), high-low
    cx,w = axis(x,left,right-left)
    cy,h = axis(y,top,bottom-top)
    return np.stack([abs(cx-.5)*1.45,cy*1.8,w,h,np.sqrt(count/max(1,(right-left)*(bottom-top)))],1)


def train(kind):
    rows,targets = [],[]
    for seed in range(1,17):
        image, truth = design(kind,seed)
        mask = Image.fromarray((truth!=3).astype("uint8")*255)
        ids = panels(image,mask,175,2)
        rows.extend(features(ids,mask.getbbox())[1:])
        hist = np.bincount((ids*10+truth).ravel(), minlength=10*(int(ids.max())+1))
        targets.extend(hist.reshape(-1,10)[1:].argmax(1))
    return np.array(rows),np.array(targets)


def predict(ids, mask, model, limits, figure=False):
    left,y,right,b = mask.getbbox()
    top,bottom = [y+int(p*(b-y)/100) for p in limits]
    yy,xx = np.nonzero(ids)
    valid = (yy>=top)&(yy<bottom)
    if not valid.any():
        return np.full(ids.shape,3)
    left,right = xx[valid].min(),xx[valid].max()+1
    rows,classes = model
    parts = np.full(int(ids.max())+1,3)
    for i,row in enumerate(features(ids,(left,top,right,bottom))[1:],1):
        if not 0<=row[1]<=1.8:
            continue
        if figure and row[0]>.37 and .49<row[1]/1.8<.66 and row[3]<.15:
            continue
        dist = np.linalg.norm(rows-row,axis=1)
        near = np.argsort(dist)[:5]
        parts[i] = np.bincount(classes[near],weights=1/(dist[near]+.001)).argmax()
    result = parts[ids]
    result[:top] = 3
    result[bottom:] = 3
    return result
