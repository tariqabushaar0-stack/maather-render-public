"""Trusted EP12 header fit correction. Original renderer, typefaces and colors retained.

No source text is shortened or changed. Keep original rendering for fitting
headers. Overflowing headers wrap source lines and use bounded font fitting.
This module is worker-owned, not a file accepted from an episode ZIP.
"""
from PIL import Image, ImageDraw, ImageFont

MARGIN=100
def font(root,name,size):
    return ImageFont.truetype(str(root/"fonts"/name),size,layout_engine=ImageFont.Layout.RAQM)
def extent(d,text,f):
    return d.textbbox((0,0),text,font=f,direction="rtl",language="ar")
def width(d,text,f):
    a,_,b,_=extent(d,text,f)
    return max(b-a,d.textlength(text,font=f,direction="rtl",language="ar"))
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
def text_plan(root,sc):
    """Plan actual glyph rectangles; no character-count or guessed font metrics."""
    from pathlib import Path
    root=Path(root);d=ImageDraw.Draw(Image.new("L",(1080,1920)))
    fields=("date","title","source")
    for k in fields:
        if not isinstance(sc[k],str) or not sc[k].strip():raise ValueError("Empty EP12 header "+k)
    f={k:font(root,n,s) for k,n,s in (("date","Amiri-Regular.ttf",44),("title","Amiri-Bold.ttf",100),("source","Amiri-Regular.ttf",46))}
    # Baseline premium layout: preserve exact output whenever its glyphs fit.
    titles=wrap(d,sc["title"],f["title"],880)
    if titles:
        baseline=[]
        for k,text,y in [("date",sc["date"],175),*[( "title",t,245+i*100) for i,t in enumerate(titles)],("source",sc["source"],245+100*len(titles)+76)]:
            ff=f[k];x=(1080-d.textlength(text,font=ff,direction="rtl",language="ar"))/2
            a,b,c,e=extent(d,text,ff);baseline.append((k,text,ff,x,y,(x+a,y+b,x+c,y+e)))
        if all(MARGIN<=r[5][0] and r[5][2]<=1080-MARGIN and 0<=r[5][1]<r[5][3]<=620 for r in baseline) and all(a[5][3]+6<=b[5][1] for a,b in zip(baseline,baseline[1:])):
            return {"original":True,"lines":baseline,"divider":245+100*len(titles)+46}
    # Match existing font sizes first; adapt only when the actual glyph boxes need it.
    for title_size in (100,92,84,76,68,60):
        for source_size in (46,44,42,40,38,36):
            for date_size in (44,42,40,38):
                fonts={"date":font(root,"Amiri-Regular.ttf",date_size),"title":font(root,"Amiri-Bold.ttf",title_size),"source":font(root,"Amiri-Regular.ttf",source_size)}
                groups={k:wrap(d,sc[k],fonts[k],880) for k in fields}
                if not all(groups.values()) or len(groups["date"])>2 or len(groups["title"])>2 or len(groups["source"])>3:continue
                y=175;lines=[];divider=None
                for k in fields:
                    ff=fonts[k]
                    if k=="title":y=max(y+20,245)
                    if k=="source":
                        divider=y+23;y=divider+23
                    for t in groups[k]:
                        a,b,c,e=extent(d,t,ff);x=540-(a+c)/2;top=y-b
                        lines.append((k,t,ff,x,top,(x+a,y,x+c,top+e)))
                        y=top+e+9
                if y<=620 and all(MARGIN<=r[5][0]<=r[5][2]<=980 for r in lines):
                    return {"original":False,"lines":lines,"divider":divider}
    raise ValueError("EP12 header cannot fit without reducing below approved font floor")

def render_header(root,sc,original,premium):
    p=text_plan(root,sc)
    if p["original"]:return original(sc)
    base=Image.new("RGBA",(1080,1920),(0,0,0,0));g=ImageDraw.Draw(base)
    for y in range(640):g.line([(0,y),(1080,y)],fill=(0,0,0,int(205*(1-y/640)**1.2)))
    t=Image.new("RGBA",base.size,(0,0,0,0));g=ImageDraw.Draw(t)
    colors={"date":(240,206,130,255),"title":(250,244,232,255),"source":(250,244,232,235)}
    for k,s,f,x,y,_ in p["lines"]:
        g.text((x,y),s,font=f,fill=colors[k],direction="rtl",language="ar")
    cy=p["divider"];g.line([(420,cy),(526,cy)],fill=(236,200,122,200),width=2)
    g.line([(554,cy),(660,cy)],fill=(236,200,122,200),width=2)
    g.polygon([(540,cy-7),(547,cy),(540,cy+7),(533,cy)],fill=(236,200,122,255))
    return Image.alpha_composite(base,premium.shadow(t,7,.95))
