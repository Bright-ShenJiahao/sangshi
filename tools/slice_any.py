import sys,json,numpy as np
from PIL import Image
from scipy import ndimage
def load(p):
    a=np.array(Image.open(p).convert('RGBA')).astype(int);r,g,b=a[...,0],a[...,1],a[...,2]
    mag=(r>170)&(b>170)&(g<110)&(abs(r-b)<80)      # 洋红及偏洋红
    a[...,3]=np.where(mag,0,255);return a
def comps(a,gap=6,minpx=30):
    m=a[...,3]>0
    lab,n=ndimage.label(ndimage.binary_dilation(m,iterations=gap))
    out=[]
    for i,sl in enumerate(ndimage.find_objects(lab)):
        sub=(lab[sl]==i+1)&m[sl]
        if sub.sum()<minpx:continue
        ys,xs=np.nonzero(sub);y0,y1,x0,x1=ys.min()+sl[0].start,ys.max()+sl[0].start+1,xs.min()+sl[1].start,xs.max()+sl[1].start+1
        out.append([x0,y0,x1,y1,(lab[y0:y1,x0:x1]==i+1)])
    return out
def clean(a,box):
    x0,y0,x1,y1,own=box;c=a[y0:y1,x0:x1].copy();c[...,3]=np.where(own&(c[...,3]>0),255,0)
    # 洋红残边：和透明相邻、颜色偏粉的像素去掉（迭代2次）
    for _ in range(2):
        al=c[...,3]>0;edge=al&~ndimage.binary_erosion(al)
        r,g,b=c[...,0],c[...,1],c[...,2];pink=(r>140)&(b>120)&(g<r-60)&(g<b-40)
        c[...,3]=np.where(edge&pink,0,c[...,3])
    return Image.fromarray(c.astype(np.uint8))
def rows(bs,tol):
    bs=sorted(bs,key=lambda b:(b[1]+b[3])/2);R=[]
    for b in bs:
        cy=(b[1]+b[3])/2
        if R and abs(cy-R[-1][0])<tol:R[-1][1].append(b);R[-1][0]=np.mean([(q[1]+q[3])/2 for q in R[-1][1]])
        else:R.append([cy,[b]])
    return [sorted(r[1],key=lambda b:b[0]) for r in R]
