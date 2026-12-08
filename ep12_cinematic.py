"""Maather cinematic subtitle profile: original words and timing, no solid panel."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from functools import lru_cache
W,H=1080,1920
WHITE=(255,255,255,255)
GOLD=(255,198,53,255)
RTL=dict(direction="rtl",language="ar")
def _font(root,size):
    return ImageFont.truetype(str(root/"fonts/Amiri-Bold.ttf"),size,layout_engine=ImageFont.Layout.RAQM)
def _measure(d,t,f):
    return d.textlength(t,font=f,**RTL)
def _rows(root,words,size):
    f=_font(root,size);d=ImageDraw.Draw(Image.new("L",(1,1)))
    rows=[];row=[];used=0;space=_measure(d," ",f)
    for w in words:
        wd=_measure(d,w,f)
        if wd>850:return None
        if row and used+space+wd>850:
            rows.append(row);row=[];used=0
        used+=wd+(space if row else 0);row.append(w)
    if row:rows.append(row)
    return (f,rows) if len(rows)<=2 else None

def _layout(root,words):
    for size in range(94,43,-1):
        result=_rows(root,words,size)
        if result:return result
    raise ValueError("Cinematic subtitle exceeds safe bounds")

@lru_cache(maxsize=512)
def _pages(root,words):
    # Keep the original timed chunk. Only paginate the visible text when it
    # cannot fit at a comfortably readable size; never retime the word audio.
    for size in range(94,83,-1):
        if _rows(root,words,size):return [(0,len(words),size)]
    pages=[];start=0
    while start<len(words):
        end=start+1
        while end<=len(words) and _rows(root,words[start:end],84):end+=1
        stop=end-1
        if stop==start:
            f,_=_layout(root,words[start:start+1]);stop=start+1;size=f.size
        else:size=84
        pages.append((start,stop,size));start=stop
    return pages

def sub_state(root,lines,gold_idx,first_idx):
    words=" ".join(lines).split()
    if not words:raise ValueError("Empty subtitle")
    active=gold_idx-first_idx
    pages=_pages(root,tuple(words))
    start,stop,size=next((p for p in pages if p[0]<=active<p[1]),pages[0])
    f,rows=_rows(root,words[start:stop],size)
    t=Image.new("RGBA",(W,H));d=ImageDraw.Draw(t)
    sp=_measure(d," ",f);placements=[];row_bounds=[];k=first_idx+start
    for row in rows:
        widths=[_measure(d,w,f) for w in row];x=540+(sum(widths)+sp*(len(row)-1))/2
        row_items=[]
        for w,wd in zip(row,widths):
            box=d.textbbox((x,0),w,font=f,anchor="rs",stroke_width=2,**RTL)
            row_items.append((x,w,k,box));x-=wd+sp;k+=1
        placements.append(row_items);row_bounds.append((min(v[3][1] for v in row_items),max(v[3][3] for v in row_items)))
    baselines=[0]*len(rows);baselines[-1]=1645-row_bounds[-1][1]
    for j in range(len(rows)-2,-1,-1):
        baselines[j]=baselines[j+1]+row_bounds[j+1][0]-18-row_bounds[j][1]
    bounds=[]
    for y,row in zip(baselines,placements):
        for x,w,k,box in row:
            box=(box[0],box[1]+y,box[2],box[3]+y)
            if not (75<=box[0] and box[2]<=1005 and 1100<=box[1] and box[3]<=1650):
                raise ValueError("Subtitle glyph outside safe area")
            d.text((x,y),w,font=f,anchor="rs",fill=GOLD if k==gold_idx else WHITE,
                   stroke_width=1,stroke_fill=GOLD if k==gold_idx else WHITE,**RTL)
            bounds.append(box)
    a=t.getchannel("A").filter(ImageFilter.GaussianBlur(5)).point(lambda v:int(v*.9))
    shadow=Image.new("RGBA",(W,H),(0,0,0,0));shadow.putalpha(a)
    t=Image.alpha_composite(shadow,t)
    y0=max(0,min(b[1] for b in bounds)-24);y1=min(H,max(b[3] for b in bounds)+24)
    return t.crop((0,y0,W,y1)),y0
def bottom():
    im=Image.new("RGBA",(1,H))
    for y in range(1150,H):
        # Soft rise behind the text, then plateau; no rectangle or edge.
        u=min(1,(y-1150)/550);a=round(235*u*u*(3-2*u))
        im.putpixel((0,y),(5,8,14,a))
    return im.resize((W,H))
def install(root,premium):
    premium.sub_state=lambda lines,gold_idx,first_idx:sub_state(root,lines,gold_idx,first_idx)
    premium.X.sub_state=premium.sub_state
    premium.bottom=bottom
    premium.B.bottom_png=bottom
