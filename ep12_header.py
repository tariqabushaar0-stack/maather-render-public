"""Trusted cinematic EP12 header: shaped Arabic, adaptive glyph-safe layout."""
from pathlib import Path
import re
from PIL import Image, ImageDraw, ImageFont

MARGIN=100
RTL=dict(direction="rtl",language="ar")
GOLD=(255,198,53,255)
WHITE=(255,255,255,255)
CREAM=(250,244,232,255)

def font(root,name,size):
    return ImageFont.truetype(str(root/"fonts"/name),size,layout_engine=ImageFont.Layout.RAQM)

def extent(d,text,f):
    return d.textbbox((0,0),text,font=f,stroke_width=2,**RTL)

def width(d,text,f):
    a,_,b,_=extent(d,text,f)
    return max(b-a,d.textlength(text,font=f,**RTL))

def wrap(d,text,f,maxw):
    lines=[];cur=""
    for w in text.split():
        if width(d,w,f)>maxw:return None
        t=(cur+" "+w).strip()
        if width(d,t,f)>maxw:
            lines.append(cur);cur=w
        else:cur=t
    if cur:lines.append(cur)
    return lines

# Presentation labels only. The complete citation in the episode stays intact.
_SOURCE_LABELS = {
    "صحيح البخاري": "صحيح البخاري",
    "البخاري، الصحيح": "صحيح البخاري",
    "صحيح مسلم": "صحيح مسلم",
    "مسلم، الصحيح": "صحيح مسلم",
    "ابن هشام، السيرة النبوية": "سيرة ابن هشام",
    "السيرة النبوية لابن هشام": "سيرة ابن هشام",
    "سيرة ابن هشام": "سيرة ابن هشام",
    "ابن إسحاق، السيرة": "سيرة ابن إسحاق",
    "ابن كثير، البداية والنهاية": "البداية والنهاية",
    "ابن عبد البر، الاستيعاب في معرفة الأصحاب": "الاستيعاب",
    "البيهقي، دلائل النبوة": "دلائل النبوة",
    "البلاذري، أنساب الأشراف": "أنساب الأشراف",
    "الترمذي، الجامع": "جامع الترمذي",
    "النووي، المنهاج شرح صحيح مسلم بن الحجاج": "شرح النووي لصحيح مسلم",
    "الزهري، خبر حصار بني هاشم وقطع الأسواق عنهم": "خبر الزهري",
}

def short_source(source):
    clean=" ".join(source.split()).strip()
    # Match only complete leading bibliographic fields, not mentions in notes.
    normalized=re.sub(r"\s*[,،]\s*", "، ", clean)
    for prefix,label in sorted(_SOURCE_LABELS.items(),key=lambda v:-len(v[0])):
        if normalized==prefix or normalized.startswith(prefix+"،"):
            return label
    # Unlisted sources keep their own first bibliographic field, not an invented title.
    return re.split(r"[،,؛;]",clean,maxsplit=1)[0].strip().rstrip(".") or clean

def text_plan(root,sc):
    root=Path(root);d=ImageDraw.Draw(Image.new("L",(1,1)))
    fields=("date","title","source")
    for k in fields:
        if not isinstance(sc[k],str) or not sc[k].strip():
            raise ValueError("Empty EP12 header "+k)
    sc={**sc,"source":short_source(sc["source"])}
    for ts in (138,130,122,114,106,98,90,82,74,66,60):
        for ss in (56,52,48,44,40,38,36):
            for ds in (60,56,52,48,44,40,38):
                fonts={"date":font(root,"Amiri-Bold.ttf",ds),
                       "title":font(root,"Amiri-Bold.ttf",ts),
                       "source":font(root,"Amiri-Regular.ttf",ss)}
                groups={k:wrap(d,sc[k],fonts[k],880) for k in fields}
                if not all(groups.values()) or any(len(groups[k])>n for k,n in zip(fields,(2,2,1))):continue
                y=105;lines=[];divider=None
                for k in fields:
                    f=fonts[k]
                    if k=="title":y+=9
                    if k=="source":
                        divider=y+15;y=divider+24
                    for t in groups[k]:
                        a,b,c,e=extent(d,t,f);x=540-(a+c)/2;top=y-b
                        lines.append((k,t,f,x,top,(x+a,y,x+c,top+e)))
                        y=top+e+7
                if y<=620 and all(MARGIN<=r[5][0]<r[5][2]<=980 for r in lines):
                    return {"original":False,"lines":lines,"divider":divider}
    raise ValueError("EP12 header cannot fit without reducing below approved font floor")

def render_header(root,sc,original,premium):
    p=text_plan(root,sc)
    end=max(480,min(740,int(p["lines"][-1][5][3]+165)))
    grad=Image.new("RGBA",(1,1920))
    for y in range(end):
        # Fade from a deep navy at the upper edge to fully transparent.
        u=1-y/end
        grad.putpixel((0,y),(5,8,14,round(232*min(1,u/.50)**0.85)))
    base=grad.resize((1080,1920))
    t=Image.new("RGBA",base.size);g=ImageDraw.Draw(t)
    colors={"date":GOLD,"title":WHITE,"source":CREAM}
    for k,s,f,x,y,_ in p["lines"]:
        g.text((x,y),s,font=f,fill=colors[k],stroke_width=2 if k=="title" else 1,stroke_fill=colors[k],**RTL)
    cy=p["divider"]
    # Symmetric slim gold rule with tapered ends and a geometric central knot.
    for sign in (-1,1):
        g.polygon([(540+sign*20,cy-3),(540+sign*250,cy),(540+sign*20,cy+3)],fill=GOLD)
    for dx in (-7,7):
        g.line([(540+dx,cy-10),(550+dx,cy),(540+dx,cy+10),(530+dx,cy),(540+dx,cy-10)],fill=GOLD,width=2)
    g.line([(540,cy-15),(555,cy),(540,cy+15),(525,cy),(540,cy-15)],fill=GOLD,width=2)
    return Image.alpha_composite(base,premium.shadow(t,6,.85))
