"""Extract connected sprite pixels (not fixed-grid crops). Requires Pillow.

Layout hints identify semantic groups only. Magenta holes and chroma fringe are removed
globally; only selected component pixels are copied. Run: python tools/slice_sheets.py
"""
from pathlib import Path
from collections import deque
import json
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]

def components(path):
    im=Image.open(path).convert('RGBA'); w,h=im.size; px=list(im.getdata()); mask=bytearray(w*h)
    for i,(r,g,b,a) in enumerate(px):
        key=r>70 and b>70 and min(r,b)-g>40 and abs(r-b)<105
        if a and not key: mask[i]=1
        else: px[i]=(0,0,0,0)
    im.putdata(px); seen=bytearray(w*h); out=[]
    for start in range(w*h):
        if not mask[start] or seen[start]: continue
        seen[start]=1; q=deque([start]); pts=[]
        while q:
            n=q.popleft(); pts.append(n); x=n%w; y=n//w
            for dy in (-1,0,1):
                for dx in (-1,0,1):
                    xx=x+dx; yy=y+dy
                    if 0<=xx<w and 0<=yy<h:
                        k=yy*w+xx
                        if mask[k] and not seen[k]: seen[k]=1; q.append(k)
        xs=[n%w for n in pts]; ys=[n//w for n in pts]
        out.append(dict(points=pts,box=(min(xs),min(ys),max(xs)+1,max(ys)+1),area=len(pts)))
    return im,out

def isolate(im,c,others,scale=1):
    w,h=im.size; x0,y0,x1,y1=c['box']; pts=list(c['points'])
    for d in others:
        if d is c or d['area']>c['area']*.15: continue
        a,b,e,f=d['box']
        if a>=x0-3 and e<=x1+max(8,(y1-y0)*.15) and b>=y0 and f<=y1 and a>x1-5:
            pts+=d['points']; x1=max(x1,e)
    out=Image.new('RGBA',(x1-x0,y1-y0)); src=im.load(); dst=out.load()
    for n in pts:
        x=n%w; y=n//w
        if x0<=x<x1 and y0<=y<y1: dst[x-x0,y-y0]=src[x,y]
    if scale!=1: out=out.resize((max(1,round(out.width*scale)),max(1,round(out.height*scale))),Image.Resampling.NEAREST)
    return out

def pack(frames,path):
    width=512; x=y=row=0; meta={}; atlas=Image.new('RGBA',(width,512))
    for name,im in frames:
        if x+im.width+2>width: x=0; y+=row+2; row=0
        if y+im.height>atlas.height:
            bigger=Image.new('RGBA',(width,atlas.height*2)); bigger.paste(atlas,(0,0)); atlas=bigger
        atlas.paste(im,(x,y)); meta[name]=[x,y,im.width,im.height]; x+=im.width+2; row=max(row,im.height)
    atlas=atlas.crop((0,0,width,y+row+2)); path.parent.mkdir(parents=True,exist_ok=True); atlas.save(path); return meta

def dump(path,obj): path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')

def foot_anchor(im):
    # Horizontal centre of actual foot pixels, not the gun-extended bounding box.
    alpha=im.getchannel('A'); y1=im.height-1
    xs=[x for y in range(max(0,y1-max(2,im.height//9)),im.height) for x in range(im.width) if alpha.getpixel((x,y))>0]
    return [(min(xs)+max(xs)+1)/2 if xs else im.width/2,im.height-1]

def main():
    im,cc=components(ROOT/'art/src/hero_sheet.png'); W,H=im.size
    bodies=[c for c in cc if c['area']>500 and c['box'][3]-c['box'][1]>H*.07]; rows=[]
    for lo,hi in [(0,1/3),(1/3,2/3),(2/3,1)]:
        row=sorted([c for c in bodies if lo*H<(c['box'][1]+c['box'][3])/2<hi*H],key=lambda c:c['box'][0])
        if len(row)!=13: raise ValueError(f'Hero: expected 13 per row, found {len(row)}')
        rows.append(row)
    scale=58/(rows[0][0]['box'][3]-rows[0][0]['box'][1]); frames=[]; directions={}
    for direction,row in zip(['front','side','back'],rows):
        directions[direction]={}; i=0
        for action,count in [('idle',2),('run',4),('cast',2),('roll',3),('hurt',1),('dead',1)]:
            names=[]
            for j in range(count):
                name=f'{direction}/{action}/{j}'; frames.append((name,isolate(im,row[i],cc,scale))); i+=1; names.append(name)
            directions[direction][action]=names
    coords=pack(frames,ROOT/'art/hero/atlas.png'); feet={n:foot_anchor(sprite) for n,sprite in frames}
    for direction in directions:
        for action,names in directions[direction].items():
            directions[direction][action]=[coords[n]+feet[n] for n in names]
    dump(ROOT/'art/hero/atlas.json',directions)
    zi,zc=components(ROOT/'art/src/zombie_sheet.png'); W,H=zi.size
    names=['idle0','idle1']+[f'walk{i}' for i in range(6)]+['windup','strike','hurt','fall','down','recover']
    allframes=[]; atlas={}; anchors={}
    for kind,lo,hi,height in [('slow',.44,.65,56),('fast',.77,1,54)]:
        cand=[c for c in zc if c['area']>220 and lo*W<c['box'][0]<hi*W and c['box'][3]<H*.65 and c['box'][3]-c['box'][1]>15]
        cand.sort(key=lambda c:(c['box'][1]+c['box'][3])/2); groups=[]
        for c in cand:
            cy=(c['box'][1]+c['box'][3])/2
            if groups and abs(cy-groups[-1][0])<H*.035: groups[-1][1].append(c)
            else: groups.append([cy,[c]])
        ordered=[c for _,g in groups for c in sorted(g,key=lambda c:c['box'][0])]
        if len(ordered)!=14: raise ValueError(f'{kind}: expected 14, got {len(ordered)}: {[c["box"] for c in ordered]}')
        scale=height/(ordered[0]['box'][3]-ordered[0]['box'][1]); fs=[]; anchors[kind]={}
        for name,c in zip(names,ordered):
            sprite=isolate(zi,c,zc,scale); fs.append((name,sprite)); anchors[kind][name]=foot_anchor(sprite); allframes.append((kind+'/'+name,sprite))
        atlas[kind]=pack(fs,ROOT/f'art/zombie/{kind}.png')
    dump(ROOT/'art/zombie/atlas.json',atlas); dump(ROOT/'art/zombie/frames.json',anchors)
    dump(ROOT/'art/zombie/combined.json',pack(allframes,ROOT/'art/zombie/combined.png'))
    portraits=sorted([c for c in zc if c['area']>4000 and c['box'][1]>H*.68],key=lambda c:c['box'][0])
    if len(portraits)!=3: raise ValueError(f'Expected 3 portraits, found {len(portraits)}')
    for path,c in zip(['art/hero/portrait.png','art/zombie/slow_face.png','art/zombie/fast_face.png'],portraits):
        sprite=isolate(zi,c,[]); sprite=sprite.resize((100,round(sprite.height*100/sprite.width)),Image.Resampling.NEAREST); sprite.save(ROOT/path)
    print('Extracted 39 hero frames, 28 zombie frames, 3 portraits; shared zombie atlas ready.')

if __name__=='__main__': main()
