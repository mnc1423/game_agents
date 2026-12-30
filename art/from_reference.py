"""Turn the enlarged pictures in art/reference into clean dots, one pixel each: python art/from_reference.py

Finds the dot size, removes the black background and the small star in the corner, and closes the eyes for the -rest files.
Overwrites the standing and -rest drawings. Run art/animate.py afterwards.
"""
from pathlib import Path
import numpy as np
from PIL import Image
HERE=Path(__file__).parent; INK=(20,14,28); N4=((0,1),(1,0),(0,-1),(-1,0))
def prof(a,ax):
    g=np.abs(np.diff(a,axis=ax)).sum(-1).astype(float); g[g<60]=0; g=np.minimum(g,250)
    return g.sum(1-ax)
def score(d,p):
    n=len(d); best=(-9,0)
    k=np.arange(int(n/p)+1)
    for o in np.arange(0,p,.25):
        l=o+p*k; l=l[l<n-2]; i=l.astype(int); f=l-i
        v=(d[i]*(1-f)+d[i+1]*f).mean()/d.mean()
        if v>best[0]: best=(v,o)
    return best
out={}
for n in ('knight','cleric','mage','ranger'):
    a=np.array(Image.open(HERE/'reference'/(n+'_ref.png')).convert('RGB')).astype(int); dx,dy=prof(a,1),prof(a,0)
    r=sorted(((score(dx,p)[0]+score(dy,p)[0],p) for p in np.arange(8,13,.02)),reverse=True)[:1]; p=r[0][1]
    ox,oy=score(dx,p)[1],score(dy,p)[1]; print(n,'dot %.2f score %.2f'%(p,r[0][0]),ox,oy)
    X=[int(round(ox+1+p*i)) for i in range(-1,int((512-ox)/p)+1)]; Y=[int(round(oy+1+p*i)) for i in range(-1,int((512-oy)/p)+1)]
    o=np.zeros((len(Y)-1,len(X)-1,3),int)
    for j in range(len(Y)-1):
        for i in range(len(X)-1):
            c=a[max(0,Y[j]+3):max(1,Y[j+1]-2),max(0,X[i]+3):max(1,X[i+1]-2)].reshape(-1,3);
            if len(c): o[j,i]=np.median(c,axis=0)
    out[n]=o
P=dict(knight=(8.68,5.75,8.25),cleric=(10.46,3.25,8.5),mage=(11.62,5.75,3.0),ranger=(9.92,6.0,9.0))
for n,name in (('knight','knight'),('cleric','cleric'),('mage','wizard'),('ranger','ranger')):
    c=np.pad(out[n],((2,2),(2,2),(0,0))); h,w,_=c.shape; p,ox,oy=P[n]
    sx,sy=(392-ox)/p+1+2,(391-oy)/p+1+2; Y,X=np.mgrid[:h,:w]
    star=(np.hypot(X+.5-sx,Y+.5-sy)<26/p+1)&(np.ptp(c,axis=-1)<28)&(c.max(-1)>34)&(c.max(-1)<140)
    bg=c.max(-1)<17; seen=np.zeros((h,w),bool); st=[(0,0)]
    while st:
        a,b=st.pop()
        if 0<=a<h and 0<=b<w and not seen[a,b] and (bg[a,b] or star[a,b]): seen[a,b]=True; st+=[(a+i,b+j) for i,j in N4]
    on=~seen; lit=on&(c.max(-1)>=62)
    # an outline of exactly one dot: dark dots stay only beside something lit, or inside
    ring=np.zeros_like(on)
    for i in N4: ring|=np.roll(lit,i,(0,1))
    seen2=np.zeros((h,w),bool); st=[(0,0)]; soft=~lit&~ring
    while st:
        a,b=st.pop()
        if 0<=a<h and 0<=b<w and not seen2[a,b] and soft[a,b]: seen2[a,b]=True; st+=[(a+i,b+j) for i,j in N4]
    # gaps inside, such as between the bow and its string
    todo=bg&~seen2&~ring;
    for a0,b0 in np.argwhere(todo):
        if not todo[a0,b0]: continue
        part=[]; st=[(a0,b0)]
        while st:
            a,b=st.pop()
            if todo[a,b]: todo[a,b]=False; part.append((a,b)); st+=[(a+i,b+j) for i,j in N4]
        if len(part)>=3:
            for q in part: seen2[q]=True
    on=~seen2; dark=on&((c.max(-1)<48)|(ring&~lit&(c.max(-1)<62))|star); c[dark]=INK
    lone=on&(sum(np.roll(on,i,(0,1)).astype(int) for i in N4)<=1)&~lit; on&=~lone
    q=Image.fromarray(c.astype(np.uint8)); vals=c[on].astype(np.uint8)[None]
    pal=Image.fromarray(vals).quantize(48,method=Image.Quantize.MAXCOVERAGE,kmeans=2,dither=0); r=np.array(q.quantize(palette=pal,dither=0).convert('RGB')); r[dark]=INK
    o=np.zeros((h,w,4),np.uint8); o[on,:3]=r[on]; o[on,3]=255
    g=np.argwhere(on); im=Image.fromarray(o[g[:,0].min():g[:,0].max()+1,g[:,1].min():g[:,1].max()+1]); im.save(HERE/'characters'/f'{name}.png'); print(name,im.size,'star',star.sum())
EYES=dict(knight=((20,14),[(16,19),(22,24)],12,15,14),cleric=((21,14),[(17,19),(23,24)],12,15,15),wizard=((16,12),[(12,14),(18,19)],11,13,13),ranger=((18,12),[(14,16),(20,21)],11,13,13))
for n,(skin,eyes,top,bottom,line) in EYES.items():
    im=Image.open(HERE/'characters'/f'{n}.png'); c=im.getpixel(skin)
    for a,b in eyes:
        for y in range(top,bottom+1):
            for x in range(a,b+1): im.putpixel((x,y),(*INK,255) if y==line else c)
    im.save(HERE/'characters'/f'{n}-rest.png')
