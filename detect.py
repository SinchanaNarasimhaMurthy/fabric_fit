"""Find the dress in a coloured fashion illustration (OpenCV GrabCut)."""
import cv2
import numpy as np
from PIL import Image


def dress_mask(image, exclude_skin=True):
    rgb = np.asarray(image.convert("RGB"))
    scale = min(1, 600/max(image.size))
    if min(image.size)*scale < 8:
        return None
    small = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    h, w = small.shape[:2]
    # Estimate paper from the top and sides. A train can occupy the bottom edge.
    lab = cv2.cvtColor(small,cv2.COLOR_RGB2LAB).astype(np.float32)
    rim = np.zeros((h,w),bool)
    rim[:max(1,h//40)] = True
    rim[:int(.9*h),:max(1,w//40)] = True
    rim[:int(.9*h),-max(1,w//40):] = True
    paper = np.median(lab[rim],axis=0)
    distance = np.linalg.norm(lab-paper,axis=2)
    start = np.where(distance>14,cv2.GC_PR_FGD,cv2.GC_PR_BGD).astype(np.uint8)
    start[rim & (distance<10)] = cv2.GC_BGD
    if np.count_nonzero(start==cv2.GC_PR_FGD)<5:
        return None
    mode = cv2.GC_INIT_WITH_MASK
    if np.count_nonzero(start==cv2.GC_BGD)<5:
        mode = cv2.GC_INIT_WITH_RECT
    box = (int(.06*w),int(.04*h),int(.88*w),int(.92*h))
    cv2.setRNGSeed(1)
    bg, fg = np.zeros((1,65)), np.zeros((1,65))
    cv2.grabCut(cv2.cvtColor(small, cv2.COLOR_RGB2BGR), start, box, bg, fg, 6, mode)
    found = (start == cv2.GC_FGD) | (start == cv2.GC_PR_FGD)
    # Remove typical skin tones.
    _, cr, cb = cv2.split(cv2.cvtColor(small, cv2.COLOR_RGB2YCrCb))
    hsv = cv2.cvtColor(small, cv2.COLOR_RGB2HSV)
    skin = (cr>138)&(cr<173)&(cb>85)&(cb<127)&(hsv[...,0]>3)&(hsv[...,0]<22)&(hsv[...,1]<150)&(hsv[...,2]>110)
    if exclude_skin:
        found &= ~skin
    mask = found.astype(np.uint8)*255
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3,3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if count < 2:
        return None
    areas = stats[1:, cv2.CC_STAT_AREA]
    keep = 1 + np.flatnonzero(areas > areas.max()*.08)
    mask = np.isin(labels, keep).astype(np.uint8)*255
    return Image.fromarray(mask).resize(image.size, Image.Resampling.NEAREST)
