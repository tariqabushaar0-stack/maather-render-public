#!/usr/bin/env python3
"""Evidence and story-structure checks. A structural pass is not a truth/quality judgment."""
from pathlib import Path
import sys,json,hashlib,re
STEPS=('hook','assumption','truth','scale','question','break','escalation','guardians','ending')
def validate(d):
 errors=[];facts={x.get('id'):x for x in d.get('facts',[])}
 if not 6<=len(facts)<=10:errors.append('Require 6–10 distinct evidence-backed facts')
 for k,f in facts.items():
  if not k or f.get('status')!='confirmed' or not f.get('claim') or not f.get('source') or not f.get('support'):errors.append('Incomplete confirmed fact '+str(k))
  if not str(f.get('source','')).startswith('https://'):errors.append('Source URL absent '+str(k))
 beats=d.get('beats',[])
 if not beats:return errors+['Missing story beats']
 if beats[0].get('role')!='hook' or beats[0].get('end',99)>3:errors.append('Hook must fit first three seconds')
 if beats[-1].get('role')!='ending' or not beats[-1].get('callback'):errors.append('Missing loop callback')
 found=set();seen=set();last=0
 for b in beats:
  k=b.get('id');roles=b.get('roles',[b.get('role')])
  if not k or k in seen:errors.append('Duplicate/missing beat '+str(k))
  seen.add(k);found.update(roles)
  if abs(b.get('start',-1)-last)>.02 or b.get('end',0)<=last:errors.append('Non-contiguous beat '+str(k))
  last=b.get('end',0)
  if not b.get('text') or not b.get('meaning') or not b.get('visual') or not b.get('opens_next'):errors.append('Incomplete causal/visual brief '+str(k))
  for f in b.get('facts',[]):
   if f not in facts:errors.append('Unresolved fact '+str(f))
  if b.get('factual') and not b.get('facts'):errors.append('Unlinked factual beat '+str(k))
  for term in b.get('new_terms',[]):
   if not term.get('term') or not term.get('explanation'):errors.append('Undefined technical term '+str(k))
 if not 40<=last<=60:errors.append('Estimated narration outside original 40–60 sec')
 missing=set(STEPS)-found
 if missing:errors.append('Story spine missing '+','.join(sorted(missing)))
 if len(d.get('alternative_hooks',[]))<2:errors.append('Missing alternative hooks')
 if not d.get('metaphor') or not d.get('audience'):errors.append('Missing story focus')
 return errors
if __name__=='__main__':
 p=Path(sys.argv[1]);d=json.loads(p.read_text());e=validate(d)
 print(json.dumps({'status':'FAIL' if e else 'PASS_STRUCTURE_ONLY','errors':e,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'requires_semantic_source_and_script_review':True},ensure_ascii=False,indent=2))
 sys.exit(bool(e))
