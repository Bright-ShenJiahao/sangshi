import sys,os,json,numpy as np
sys.path.insert(0,'/home/claude/tools');from slice_any import load,comps,clean
from PIL import Image
def run(src,cells,outdir,gap=3,fix=None):
    a=load(src);bs=comps(a,gap,8);os.makedirs(outdir,exist_ok=True);H,W=a.shape[:2];res={};miss=0
    for name,(x0,y0,x1,y1) in cells.items():
        own=np.zeros((H,W),bool);hit=0
        for b in bs:
            cx,cy=(b[0]+b[2])/2,(b[1]+b[3])/2
            if x0<=cx<x1 and y0<=cy<y1:own[b[1]:b[3],b[0]:b[2]]|=b[4];hit+=1
        if not hit:print('EMPTY',name);continue
        ys,xs=np.nonzero(own);X0,X1,Y0,Y1=xs.min(),xs.max()+1,ys.min(),ys.max()+1
        im=clean(a,[X0,Y0,X1,Y1,own[Y0:Y1,X0:X1]])
        if fix:im=fix(name,im)
        im.save(f'{outdir}/{name}.png');res[name]=im.size
    used=set()
    for b in bs:
        cx,cy=(b[0]+b[2])/2,(b[1]+b[3])/2
        if not any(x0<=cx<x1 and y0<=cy<y1 for (x0,y0,x1,y1) in cells.values()):miss+=1;print('UNASSIGNED',b[:4],int(b[4].sum()))
    return res
def montage(d,out,bg=(60,110,70)):
    fs=sorted(os.listdir(d));ims=[(f,Image.open(os.path.join(d,f))) for f in fs if f.endswith('.png')]
    W=1600;x=y=10;rh=0;pos=[]
    for f,im in ims:
        if x+im.width>W:x=10;y+=rh+24;rh=0
        pos.append((f,im,x,y));x+=im.width+14;rh=max(rh,im.height)
    M=Image.new('RGBA',(W,y+rh+30),bg+(255,))
    from PIL import ImageDraw,ImageFont;d2=ImageDraw.Draw(M);ft=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',12)
    for f,im,x,y in pos:M.alpha_composite(im.convert('RGBA'),(x,y));d2.text((x,y+im.height+2),f[:-4],fill='white',font=ft)
    M.convert('RGB').save(out)
