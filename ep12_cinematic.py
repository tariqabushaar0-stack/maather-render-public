"""Maather cinematic subtitle profile: original words and timing, no solid panel."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W,H=1080,1920
WHITE=(255,255,255,255)
GOLD=(245,207,126,255)
RTL=dict(direction="rtl",language="ar")
def _font(root,size):
    return ImageFont.truetype(str(root/"fonts/Amiri-Bold.ttf"),size,layout_engine=ImageFont.Layout.RAQM)
def _measure(d,t,f):
    return d.textlength(t,font=f,**RTL)
def _layout(root,words):
    d=ImageDraw.Draw(Image.new("L",(1,1)))
    for size in range(76,43,-1):
        f=_font(root,size)
        lines=[]; line=[]
        for word in words:
            if _measure(d,word,f)>820:break
            if line and _measure(d," ".join(line+[word]),f)>820:
                lines.append(line);line=[]
            line.append(word)
        else:
            if line:lines.append(line)
            if len(lines)<=2 and [w for l in lines for w in l]==words:
                return f,lines
    raise ValueError("Cinematic subtitle exceeds safe bounds")
def sub_state(root,lines,gold_idx,first_idx):
    words=" ".join(lines).split()
    if not words:raise ValueError("Empty subtitle")
    f,rows=_layout(root,words)
    t=Image.new("RGBA",(W,H));d=ImageDraw.Draw(t)
    advance=round(f.size*1.47);last=1540
    k=first_idx; bounds=[]
    for j,row in enumerate(rows):
        sp=_measure(d," ",f); widths=[_measure(d,w,f) for w in row]
        x=520+(sum(widths)+sp*(len(row)-1))/2
        y=last-(len(rows)-1-j)*advance
        for w,wd in zip(row,widths):
            box=d.textbbox((x,y),w,font=f,anchor="rs",stroke_width=2,**RTL)
            if not (75<=box[0] and box[2]<=1005 and 1100<=box[1] and box[3]<=1650):
                raise ValueError("Subtitle glyph outside safe area")
            d.text((x,y),w,font=f,anchor="rs",fill=GOLD if k==gold_idx else WHITE,
                   stroke_width=2,stroke_fill=(0,0,0,210),**RTL)
            bounds.append(box);x-=wd+sp;k+=1
    a=t.getchannel("A").filter(ImageFilter.GaussianBlur(5)).point(lambda v:int(v*.9))
    shadow=Image.new("RGBA",(W,H),(0,0,0,0));shadow.putalpha(a)
    t=Image.alpha_composite(shadow,t)
    y0=max(0,min(b[1] for b in bounds)-24);y1=min(H,max(b[3] for b in bounds)+24)
    return t.crop((0,y0,W,y1)),y0
def bottom():
    im=Image.new("RGBA",(1,H))
    for y in range(1120,H):
        # Soft rise behind the text, then plateau; no rectangle or edge.
        u=min(1,(y-1120)/630);a=round(222*u*u*(3-2*u))
        im.putpixel((0,y),(5,8,14,a))
    return im.resize((W,H))
def install(root,premium):
    premium.sub_state=lambda lines,gold_idx,first_idx:sub_state(root,lines,gold_idx,first_idx)
    premium.X.sub_state=premium.sub_state
    premium.bottom=bottom
    premium.B.bottom_png=bottom
