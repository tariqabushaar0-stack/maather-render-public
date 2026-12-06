#!/usr/bin/env python3
"""Owner-approved final render only. Verify exact reviewed artifacts; a machine
cannot authenticate the owner's words, so agent must check real conversation."""
from pathlib import Path
import argparse,json,os,subprocess
from preview_check import digest,snapshot,jobpath
CHECKS=['script_clarity','source_accuracy','silhouettes','composition','captions','motion','transitions','loop','audio_listened']
def verify(root, require_owner=True):
 plan=json.loads((root/'plan.json').read_text());p=root/'review'
 for n in ('preflight.json','creative-review.json')+(('approval.json',) if require_owner else ()):
  if not (p/n).is_file():raise ValueError('missing review evidence: '+n)
 pre=json.loads((p/'preflight.json').read_text());approval=json.loads((p/'approval.json').read_text()) if require_owner else {};review=json.loads((p/'creative-review.json').read_text())
 if pre.get('status')!='PASS_TECHNICAL_ONLY':raise ValueError('technical preflight failed')
 if snapshot(root,plan)!=pre['inputs']:raise ValueError('inputs changed')
 if digest(p/'contact.jpg')!=pre['contact_sha256'] or digest(p/'capture.json')!=pre['capture_sha256']:raise ValueError('preview changed')
 for name,h in pre['frames'].items():
  if digest(jobpath(p,name))!=h:raise ValueError('frame changed '+name)
 if plan.get('quality_version')=='final-candidate':
  from story_lint import validate
  if 'story.json' not in pre['inputs']:raise ValueError('story evidence ledger missing')
  story=json.loads((root/'story.json').read_text());problems=validate(story)
  if problems:raise ValueError('story structure '+str(problems))
  if not plan.get('transition_required'):raise ValueError('semantic transition validation required')
  if review.get('vision_review') is not True:raise ValueError('actual visual review required')
  art=review.get('scene_art_review',{})
  for s in plan['scenes']:
   for k in ('recognizability','hierarchy','composition','mute_clarity','consistency','motion'):
    a=art.get(s['id'],{}).get(k,{})
    if not isinstance(a.get('score'),(int,float)) or not 4<=a['score']<=5 or not a.get('evidence'):raise ValueError('art review incomplete '+s['id']+' '+k)
 if plan.get('timing_status')!='voice_aligned':raise ValueError('voice timing not final')
 if not plan.get('audio') or plan['audio'] not in pre['inputs']:raise ValueError('reviewed audio missing')
 if review.get('preflight_sha256')!=digest(p/'preflight.json'):raise ValueError('review not bound to preview')
 for k in CHECKS:
  v=review.get('checks',{}).get(k,{})
  if v.get('status')!='pass' or not str(v.get('observation','')).strip():raise ValueError('creative review missing '+k)
 if set(review.get('reviewed_scenes',[]))!={s['id'] for s in plan['scenes']}:raise ValueError('incomplete visual review')
 if require_owner and (approval.get('preflight_sha256')!=digest(p/'preflight.json') or approval.get('creative_review_sha256')!=digest(p/'creative-review.json')):raise ValueError('approval stale')
 if require_owner and (approval.get('authorize_full_render') is not True or not approval.get('owner_message_ref') or not approval.get('owner_words')):raise ValueError('explicit owner render approval required')
 return plan
def main():
 p=argparse.ArgumentParser();p.add_argument('job',type=Path);p.add_argument('--verify-only',action='store_true');a=p.parse_args();root=a.job.resolve()
 plan=verify(root);print('APPROVAL_AND_INPUT_GATE_PASS')
 if a.verify_only:return
 ff=Path.home()/'.local/bin/ffmpeg'
 if not ff.is_file():raise ValueError('approved ffmpeg missing')
 env=dict(os.environ);env['PATH']=str(ff.parent)+os.pathsep+env.get('PATH','')
 out=root/'out';out.mkdir(exist_ok=True)
 if (out/'final.mp4').exists():raise ValueError('refusing overwrite of final.mp4; create a revision')
 subprocess.run(['node',str(root/'scripts/render.mjs'),'video',str(root/'film.html'),str(out/'picture.mp4'),'--fps','30','--scale','1'],check=True,env=env,cwd=root)
 subprocess.run([str(ff),'-v','error','-n','-i',str(out/'picture.mp4'),'-i',str(root/plan['audio']),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart','-t',str(plan['duration']),str(out/'final.mp4')],check=True)
 subprocess.run([str(ff),'-v','error','-xerror','-i',str(out/'final.mp4'),'-f','null','-'],check=True)
 print('DECODE_OK; final watch/listen and original delivery checks still required')
if __name__=='__main__':main()
