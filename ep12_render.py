"""Trusted EP12 runner. Exact source hashes, data-only scene module, complete frame verification."""
import argparse,ast,hashlib,json,math,os,pathlib,shutil,subprocess,sys,wave,tempfile
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,features
from ep12_header import text_plan
FPS=30;RATE=44100
LOCK=json.loads((pathlib.Path(__file__).resolve().parent/"ep12-source-lock.json").read_text())
def need(ok,message):
    if not ok:raise ValueError(message)
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def safe(root,name):
    p=pathlib.PurePosixPath(name)
    need(not p.is_absolute() and ".." not in p.parts and "\\" not in name,"Unsafe project path")
    q=root/name
    need(q.is_file() and not q.is_symlink() and q.resolve().is_relative_to(root.resolve()),"Missing/unsafe file: "+name)
    return q
def layout(n):
    return [3]+[2]*((n-3)//2)
def validate(root,reference=False):
    root=pathlib.Path(root)
    need(features.check("raqm"),"Pillow RAQM Arabic shaping unavailable")
    for rel,h in LOCK["files"].items():need(sha(safe(root,rel))==h,"Untrusted original renderer or font: "+rel)
    p=safe(root,"EP12-PACKAGE.json");r=json.loads(p.read_text())
    need(r["schema"]==1 and r["source_commit"]==LOCK["commit"],"Wrong EP12 package version")
    need(r["mode"]==("reference-lab" if reference else "episode"),"Wrong reference/episode scope")
    n=r["scene_count"];need(type(n)==int and n==(15 if reference else 17),"Wrong image beat count")
    groups=layout(n);ns=len(groups);need(r["sections"]==ns,"Wrong EP12 section count")
    # scenes.py must consist of one literal assignment only. No additional executable code.
    p=safe(root,"scenes.py");need(p.stat().st_size<=100000,"Oversized scenes data")
    a=ast.parse(p.read_text());need(len(a.body)==1 and isinstance(a.body[0],ast.Assign),"Scene data is not a literal assignment")
    node=a.body[0];need(len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id=="SCENES","Wrong scene variable")
    rows=ast.literal_eval(node.value)
    need(isinstance(rows,list) and len(rows)==ns,"Wrong narration section count")
    for x in rows:
        need(type(x) is dict and set(x)=={"title","date","source","narr","gold"} and x["gold"]==[],"Invalid scene metadata")
        need(all(type(x[k]) is str and 0<len(x[k])<=8000 for k in ("title","date","source","narr")),"Invalid section text")
        text_plan(root,x)
    tl=json.loads(safe(root,"timeline.json").read_text());need(tl["gap"]==.3 and tl["tail"]==1.,"Original gap/tail changed")
    need(len(tl["beats"])==n and len(tl["scenes"])==ns,"Timeline count mismatch")
    expected=set(LOCK["files"])|{"scenes.py","timeline.json","cover.png"}
    off=0.;i=0;frame=0;image_ids=set();word_count=0
    for s,c in enumerate(groups,1):
        ap=f"audio/a{s:02}.wav";expected.add(ap)
        with wave.open(str(safe(root,ap)),"rb") as w:
            need((w.getnchannels(),w.getsampwidth(),w.getframerate())==(2,2,RATE),"Invalid segmented audio")
            d=w.getnframes()/RATE
        rec=tl["scenes"][str(s)]
        need(abs(rec["off"]-off)<.0001 and abs(rec["dur"]-d)<.0001,"Timeline/audio duration mismatch")
        ws=[w for w in tl["words"] if w["scene"]==s]
        need([w["w"] for w in ws]==rows[s-1]["narr"].split(),"Timed words differ from original narration")
        need(all(math.isfinite(w["a"]) and math.isfinite(w["b"]) and off-.001<=w["a"]<w["b"]<=off+d+.001 for w in ws),"Word timing out of section")
        need(all(a["a"]<=b["a"] for a,b in zip(ws,ws[1:])),"Nonmonotone word timing")
        word_count+=len(ws)
        for j in range(c):
            b=tl["beats"][i];im=str(s)+(("h","a","b") if s==1 else ("a","b"))[j];sid=f"scene-{i+1:03}"
            rel="images2/b"+im+".png";expected.add(rel)
            need(b["scene"]==s and b["img"]==im and b["scene_id"]==sid and b["i"]==i+1 and b["first"]==(j==(1 if s==1 else 0)),"Wrong visual beat identity")
            need(type(b["f0"]) is int and type(b["f1"]) is int and b["f0"]==frame and b["f1"]-frame>=66,"Frame gap or beat too short")
            need(round(b["t0"]*FPS)==b["f0"] and round(b["t1"]*FPS)==b["f1"],"Timeline frame mismatch")
            frame=b["f1"]
            with Image.open(safe(root,rel)) as img:
                need(img.format=="PNG" and img.width>=540 and img.height>=960 and img.width*img.height<=20_000_000 and abs((img.width/img.height)/(9/16)-1)<=.01,"Invalid native portrait");img.verify()
            image=r["images"][i]
            need(image["scene_id"]==sid and image["file"]==rel and sha(safe(root,rel))==image["sha256"],"Image binding mismatch")
            if not reference:
                iid=image["image_id"];need(isinstance(iid,str) and __import__("re").fullmatch("IMG-[a-f0-9]{32}",iid) and iid not in image_ids,"Invalid/duplicate image identity");image_ids.add(iid)
            i+=1
        off+=d+(.3 if s<ns else 1.)
        need(abs(tl["beats"][i-1]["t1"]-off)<.0001,"Section boundary differs from audio")
    need(word_count==len(tl["words"]) and abs(tl["total"]-off)<.0001 and abs(frame/FPS-off)<=.5/FPS,"Incomplete timeline")
    need(abs(r["duration_seconds"]-(frame+6)/FPS)<.0001 and (0<r["duration_seconds"]<=180),"Wrong video duration")
    with Image.open(safe(root,"cover.png")) as img:
        need(img.format=="PNG" and img.width*img.height<=20_000_000 and abs((img.width/img.height)/(9/16)-1)<=.01,"Invalid cover");img.verify()
    need(sha(safe(root,"cover.png"))==r["cover_sha256"],"Cover digest differs")
    need(set(r["files"])==expected,"Unexpected project file list")
    for rel,h in r["files"].items():need(sha(safe(root,rel))==h,"Project file digest differs: "+rel)
    actual={str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() or p.is_symlink()}
    need(actual==expected|{"EP12-PACKAGE.json"},"Unexpected files in render input")
    return tl,r
def probe(p,fp):
    return json.loads(subprocess.check_output([fp,"-v","error","-show_streams","-show_format","-of","json",str(p)],timeout=30))
def verify_segment(p,frames,fp):
    r=probe(p,fp);s=r["streams"]
    need(len(s)==1 and s[0]["codec_type"]=="video" and s[0]["codec_name"]=="h264" and (s[0]["width"],s[0]["height"])==(1080,1920) and s[0]["r_frame_rate"]=="30/1" and int(s[0]["nb_frames"])==frames,"Segment contract differs")
def verify_film(root,tl,fp,filename="film.mp4"):
    root=pathlib.Path(root)
    verify_segment(root/"seg/b00.mp4",6,fp)
    for b in tl["beats"]:verify_segment(root/"seg"/f"b{b['i']:02}.mp4",b["f1"]-b["f0"],fp)
    p=root/"out"/filename;d=probe(p,fp);v=[x for x in d["streams"] if x["codec_type"]=="video"];a=[x for x in d["streams"] if x["codec_type"]=="audio"]
    target=(tl["beats"][-1]["f1"]+6)/FPS
    need(len(v)==len(a)==1 and len(d["streams"])==2,"Missing/extra video/audio streams")
    need((v[0]["width"],v[0]["height"])==(1080,1920) and v[0]["r_frame_rate"]=="30/1","Final video settings differ")
    need(abs(float(d["format"]["duration"])-target)<=.08 and abs(float(v[0]["duration"])-float(a[0]["duration"]))<=.08,"Final audio/video length differs")
    need(int(v[0]["nb_frames"])==tl["beats"][-1]["f1"]+6,"Final video frame count differs")
    return {"duration_seconds":float(d["format"]["duration"]),"video_frames":int(v[0]["nb_frames"]),"sha256":sha(p)}
def worker_count():
    # Bound each worker by both CPU and available memory. The original 4x
    # scale/zoom filter is memory intensive. Never oversubscribe small runners.
    cpus=len(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else (os.cpu_count() or 1)
    try:
        mem=int(next(x.split()[1] for x in pathlib.Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))*1024
    except (OSError,ValueError,StopIteration):
        mem=0
    return max(1,min(2,cpus//2,mem//(4*1024**3)))

def render_beats(root,tl,r,ff,fp,env,workers):
    # Every lane receives only validated package inputs and its own ov/seg/out.
    # In particular build3.py overwrites ov/bottom.png on each invocation.
    beats=tl["beats"];workers=min(workers,len(beats))
    lanes=[[] for _ in range(workers)];loads=[0]*workers
    for b in sorted(beats,key=lambda b: (-(b["f1"]-b["f0"]),b["i"])):
        i=min(range(workers),key=lambda i:loads[i])
        lanes[i].append(b);loads[i]+=b["f1"]-b["f0"]
    cpus=sorted(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else []
    taskset=shutil.which("taskset")
    with tempfile.TemporaryDirectory(prefix="ep12-beat-lanes-",dir=root.parent) as td:
        workspace=pathlib.Path(td)
        def lane(i):
            dest=workspace/str(i);dest.mkdir()
            for name in sorted(set(r["files"])|{"EP12-PACKAGE.json"}):
                target=dest/name;target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(safe(root,name),target)
            worker_env={**env,"HOME":str(dest)}
            cmd=[sys.executable,str(pathlib.Path(__file__).resolve().parent/"ep12_build_entry.py")]
            if taskset and cpus and workers>1:
                assigned=cpus[i::workers]
                cmd=[taskset,"-c",",".join(map(str,assigned)),*cmd]
            completed=[]
            for b in lanes[i]:
                subprocess.run([*cmd,"--beat",str(b["i"])],cwd=dest,env=worker_env,check=True,timeout=1800)
                segment=dest/"seg"/f"b{b['i']:02}.mp4"
                verify_segment(segment,b["f1"]-b["f0"],fp)
                completed.append((b,segment))
            return completed
        print(f"EP12 render lanes: {workers}",flush=True)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results=list(pool.map(lane,range(workers)))
        # Workers cannot publish partial or unverified results to the parent.
        for completed in results:
            for b,segment in completed:
                target=root/"seg"/segment.name
                need(not target.exists(),"Duplicate beat output")
                shutil.copyfile(segment,target)
                need(sha(segment)==sha(target),"Segment copy changed")
                verify_segment(target,b["f1"]-b["f0"],fp)

def render(root,out,ff,fp,reference=False,verify_only=False):
    root=pathlib.Path(root).resolve();out=pathlib.Path(out).resolve()
    tl,r=validate(root,reference)
    if verify_only:return {"verified":True,"beats":len(tl["beats"]),"mode":r["mode"]}
    need(not out.exists() and not out.is_relative_to(root),"Output exists or lies inside input project")
    env={"PATH":str(pathlib.Path(ff).parent)+":/usr/bin:/bin","HOME":str(root),"FF":str(ff),"FP":str(fp),"PYTHONDONTWRITEBYTECODE":"1","LANG":"C.UTF-8"}
    def call(*args):
        subprocess.run([sys.executable,str(pathlib.Path(__file__).resolve().parent/"ep12_build_entry.py"),*map(str,args)],cwd=root,env=env,check=True,timeout=1800)
    call("--cover");verify_segment(root/"seg/b00.mp4",6,fp)
    call("--audio")
    render_beats(root,tl,r,ff,fp,env,worker_count())
    # EP12's original -shortest mux dropped two real video frames in the
    # full reference test. Keep every verified frame, original AAC settings
    # and original audio; change only the final mux termination condition.
    listing=root/"seg/list.txt"
    listing.write_text("".join(f"file 'b{i:02}.mp4'\n" for i in range(len(tl["beats"])+1)))
    subprocess.run([str(ff),"-nostdin","-v","error","-f","concat","-safe","0","-i",str(listing),"-i",str(root/"out/master.wav"),"-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-b:a","192k",str(root/"out/film.mp4")],cwd=root,env=env,check=True,timeout=1800)
    result=verify_film(root,tl,fp);shutil.copyfile(root/"out/film.mp4",out);need(sha(out)==result["sha256"],"Final copy changed")
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("project",type=pathlib.Path);p.add_argument("output",type=pathlib.Path)
    p.add_argument("--ffmpeg",default="/usr/bin/ffmpeg");p.add_argument("--ffprobe",default="/usr/bin/ffprobe")
    p.add_argument("--reference-lab",action="store_true");p.add_argument("--verify-only",action="store_true")
    a=p.parse_args();print(json.dumps(render(a.project,a.output,a.ffmpeg,a.ffprobe,a.reference_lab,a.verify_only)))
