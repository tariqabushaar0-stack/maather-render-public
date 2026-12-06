"""Trusted Canvas renderer. Run only reviewed packages; never execute package-supplied Python or Node tools."""
import argparse,hashlib,json,math,os,pathlib,subprocess,sys
ENGINE=pathlib.Path(__file__).resolve().parent/"story-engine"
sys.path.insert(0,str(ENGINE))
from gated_render import verify

def checked_plan(root,require_owner=True):
    if not require_owner and (root/'review/approval.json').exists():raise ValueError('Owner approval must come from the central ledger, not the editor')
    plan=verify(root,require_owner=require_owner)
    if plan.get("quality_version")!="final-candidate":raise ValueError("Final-candidate gate required")
    if not 40<=plan["duration"]<=60:raise ValueError("Story duration outside current skill contract")
    if not plan.get("transition_required") or not plan.get("loop_required"):raise ValueError("Required story motion gates missing")
    if not isinstance(plan.get("inputs"),list):raise ValueError("Missing reviewed input inventory")
    # All renderable inputs must be covered; review evidence itself is separately hash-bound.
    declared=set(plan["inputs"])
    for p in root.rglob("*"):
        if p.is_symlink():raise ValueError("Symlink prohibited")
        if p.is_file():
            rel=p.relative_to(root).as_posix()
            if not rel.startswith("review/") and rel not in declared:raise ValueError("Unreviewed project file: "+rel)
    return plan

def main():
    p=argparse.ArgumentParser()
    p.add_argument("project",type=pathlib.Path);p.add_argument("output",type=pathlib.Path)
    p.add_argument("--fps",type=int,default=30);p.add_argument("--verify-only",action="store_true");p.add_argument("--preapproval",action="store_true")
    a=p.parse_args();root=a.project.resolve()
    if a.fps!=30:raise ValueError("Canvas-v1 supports pinned 30 FPS only")
    if a.preapproval and not a.verify_only:raise ValueError("Preapproval cannot render")
    plan=checked_plan(root,require_owner=not a.preapproval)
    if a.verify_only:return
    out=a.output.resolve()
    if out.exists() or out.is_relative_to(root):raise ValueError("Output must be new and outside reviewed project")
    # The subprocess sees no GitHub access token or render encryption key.
    env={k:v for k,v in os.environ.items() if k in ("PATH","HOME","LANG","LC_ALL","TMPDIR","CHROME")}
    subprocess.run(["node",str(ENGINE/"canvas-render.mjs"),"video",str(root/"film.html"),str(out),"--root",str(root),"--fps","30","--scale","1","--audio",str(root/plan["audio"])],cwd=ENGINE,env=env,check=True,timeout=14400)
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(out),"-f","null","-"],env=env,check=True,timeout=600)
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out)],env=env))
    v=next(s for s in probe["streams"] if s["codec_type"]=="video")
    if (v["width"],v["height"])!=(1080,1920) or v.get("codec_name")!="h264" or v.get("r_frame_rate")!="30/1":raise ValueError("Wrong Canvas video profile")
    if not any(s["codec_type"]=="audio" and s.get("codec_name")=="aac" for s in probe["streams"]):raise ValueError("Missing AAC narration")
    if abs(float(probe["format"]["duration"])-plan["duration"])>.08:raise ValueError("Canvas duration mismatch")
if __name__=="__main__":main()
