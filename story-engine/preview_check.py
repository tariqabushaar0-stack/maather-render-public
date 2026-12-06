#!/usr/bin/env python3
"""Capture actual frames and verify technical/declared layout constraints.
Does not assert aesthetic or semantic approval."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops,ImageStat
import argparse,hashlib,json,subprocess,math
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def jobpath(root,rel):
 p=(root/rel).resolve()
 if not p.is_relative_to(root) or not p.is_file():raise ValueError('invalid input '+str(rel))
 return p
def snapshot(root,plan):
 names=plan['inputs']
 required={'film.html','quality/runtime.js','quality/catalog.json','quality/rigs.json','plan.json'}
 if not required.issubset(names):raise ValueError('missing required inputs')
 # Every file inside declared source directories is bound, not just selected files.
 for d in ('quality','fonts','lib','scripts'):
  if (root/d).exists():
   required.update(str(p.relative_to(root)) for p in (root/d).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
 if not required.issubset(names):raise ValueError('incomplete dependency inventory: '+str(sorted(required-set(names))[:8]))
 return {n:digest(jobpath(root,n)) for n in sorted(set(names))}
def samples_for(plan):
 d=plan['duration']; scenes=plan['scenes']
 if not isinstance(d,(int,float)) or not math.isfinite(d) or d<=0:raise ValueError('invalid duration')
 if not scenes:raise ValueError('no scenes')
 ts={0,round(max(0,d-1/30),5)};last=0;ids=set()
 for s in scenes:
  a,b=s['start'],s['end']
  if s['id'] in ids or abs(a-last)>.001 or b<=a or b>d+.001:raise ValueError('scene sequence')
  if not all(s.get(k) for k in ('id','subject','meaning','camera_move','transition','keyword','sfx')):raise ValueError('incomplete director plan')
  ids.add(s['id']);last=b
  delta=min(.08,(b-a)/8)
  for t in (a+delta,(a+b)/2,b-delta):ts.add(round(t,5))
  for t in range(math.ceil(a*2),math.floor(b*2)+1):
   if a+.08<t/2<b-.08:ts.add(t/2)
  if a>0:ts.add(round(max(0,a-.035),5));ts.add(round(min(d-.001,a+.035),5))
  if plan.get('transition_required') and b<d:
   dur=s.get('transition_duration',0)
   if not .25<=dur<=min(1.5,b-a):raise ValueError('transition duration '+s['id'])
   for u in [.06,.25,.5,.75,.94,.99]:ts.add(round(b-dur+dur*u,5))
 if abs(last-d)>.001:raise ValueError('scene duration mismatch')
 return sorted(ts)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('job',type=Path);a=ap.parse_args();root=a.job.resolve()
 plan=json.loads((root/'plan.json').read_text())
 inputs=snapshot(root,plan)
 # Verify each asset's exact file and attribution.
 cat=json.loads((root/'quality/catalog.json').read_text())
 for name,e in cat.items():
  if not all(e.get(k) for k in ('author','source','license','sha256')):raise ValueError('missing provenance '+name)
  if digest(jobpath(root,'quality/'+e['file']))!=e['sha256']:raise ValueError('asset hash '+name)
 plan['samples']=samples_for(plan);out=root/'review';out.mkdir(exist_ok=True)
 (out/'probe-plan.json').write_text(json.dumps(plan))
 subprocess.run(['node',str(root/'scripts/quality_probe.mjs'),str(root/'film.html'),str(out/'probe-plan.json'),str(out)],check=True,timeout=180)
 cap=json.loads((out/'capture.json').read_text());m=cap['meta'];errors=[]
 if (m['width'],m['height'])!=(1080,1920) or abs(m['duration']-plan['duration'])>.001:errors.append('bad format')
 if len(cap['frames'])!=len(plan['samples']):errors.append('missing frames')
 byscene={s['id']:[] for s in plan['scenes']};frames={};transitions={s['id']:[] for s in plan['scenes'][:-1]};loop_images=[]
 for f in cap['frames']:
  t=f['time'];audit=f['audit'];s=next(s for s in plan['scenes'] if s['start']<=t<s['end'])
  if abs(audit['t']-t)>.001 or audit['scene']!=s['id']:errors.append(f'audit mismatch {t}')
  if not any(n.get('hero') and n.get('critical') for n in audit['nodes']):errors.append(f'no critical hero {t}')
  if audit['errors']:errors.extend(f'{t} {e}' for e in audit['errors'])
  if plan.get('transition_required') and s['id'] in transitions and t>=s['end']-s['transition_duration']-.0001:
   tr=audit.get('transition',{});idx=plan['scenes'].index(s)
   if tr.get('kind')!='destination-world-clip' or tr.get('nextScene')!=plan['scenes'][idx+1]['id'] or not tr.get('name'):errors.append('missing semantic destination '+str(t))
   elif tr.get('destinationErrors') or tr.get('destinationNodes',0)<1 or not 0<=tr.get('p',-1)<=1:errors.append('invalid transition evidence '+str(t))
   else:transitions[s['id']].append(tr['p'])
  p=jobpath(out,f['file']);frames[f['file']]=digest(p)
  with Image.open(p) as im:
   if im.size!=(1080,1920):errors.append('frame size '+f['file'])
   thumb=im.convert('RGB').resize((108,192))
   if t==plan['samples'][0] or t==plan['samples'][-1]:loop_images.append(thumb.crop((0,44,108,192)))
  byscene[s['id']].append((t,audit['camera'],thumb))
 for sid,seq in byscene.items():
  if len(seq)<3:errors.append('missing coverage '+sid);continue
  if max(sum(abs(a-b) for a,b in zip(seq[0][1],x[1])) for x in seq[1:])<.001:errors.append('static camera '+sid)
  for (t1,c1,i1),(t2,c2,i2) in zip(seq,seq[1:]):
   if t2-t1>=.4 and sum(ImageStat.Stat(ImageChops.difference(i1,i2)).mean)/3<.18:errors.append(f'near-static sample {sid} {t1}-{t2}')
 if plan.get('transition_required'):
  for sid,ps in transitions.items():
   if len(ps)<5 or min(ps)>.10 or max(ps)<.90:errors.append('insufficient transition motion evidence '+sid)
 loop_mean=None
 if len(loop_images)==2:loop_mean=round(sum(ImageStat.Stat(ImageChops.difference(*loop_images)).mean)/3,4)
 if plan.get('loop_required') and (loop_mean is None or loop_mean>2.5):errors.append('loop visual difference '+str(loop_mean))
 # Real contact sheet: midpoint plus beginning/end of every scene.
 selected=[]
 for s in plan['scenes']:
  group=[f for f in cap['frames'] if s['start']<=f['time']<s['end']]
  selected.extend([group[0],min(group,key=lambda f:abs(f['time']-(s['start']+s['end'])/2)),group[-1]])
 w,h,gap=216,384,12;cols=3;rows=(len(selected)+cols-1)//cols
 im=Image.new('RGB',(cols*(w+gap)+gap,rows*(h+28+gap)+gap),'#0A1B2E');dr=ImageDraw.Draw(im)
 for j,f in enumerate(selected):
  x=gap+j%cols*(w+gap);y=gap+j//cols*(h+28+gap)
  with Image.open(out/f['file']) as a:im.paste(a.resize((w,h),Image.Resampling.LANCZOS),(x,y))
  dr.text((x,y+h+4),f"{f['audit']['scene']}  {f['time']:.2f}s",fill='white')
 im.save(out/'contact.jpg',quality=94)
 if snapshot(root,plan)!=inputs:errors.append('inputs changed during capture')
 result={'status':'PASS_TECHNICAL_ONLY' if not errors else 'FAIL','errors':errors,'inputs':inputs,'frames':frames,'capture_sha256':digest(out/'capture.json'),'contact_sha256':digest(out/'contact.jpg'),'requires_actual_visual_review':True,'transition_samples':{k:len(v) for k,v in transitions.items()},'loop_mean_rgb_difference':loop_mean}
 (out/'preflight.json').write_text(json.dumps(result,indent=2))
 print(result['status'],len(frames),'frames',len(errors),'errors')
 for e in errors:print(e)
 return bool(errors)
if __name__=='__main__':raise SystemExit(main())
