from report_common import *
import hashlib, datetime
p=ROOT/'pro'
product=load('pro/product.json'); scenarios=[load(f'pro/scenarios/{s}.json') for s in ['S1','S2']]+[load('pro/holdout/S3.json')]
prompts={v:(p/f'prompts/{v}.txt').read_text() for v in ['initial','final']}
runs=[]
for sid,version in [('S1','initial'),('S2','initial'),('S1','final'),('S2','final'),('S3','final')]:
 run=load(f'pro/runs/{sid}_{version}_dialogue.json'); evaluation=load(f'pro/runs/{sid}_{version}_evaluation.json'); run['evaluation']=evaluation; runs.append(run)
checks={}
for r in runs:
 key=f"{r['scenario_id']}_{r['version']}";scenario=next(s for s in scenarios if s['id']==r['scenario_id'])
 checks[key+'_product']=r['product']==product
 checks[key+'_prompt']=r['prompt']==prompts[r['version']]
 checks[key+'_scenario']=r['scenario']==scenario
 checks[key+'_opening']=r['messages'][0]['text']==scenario['opening']
 checks[key+'_alternating_roles']=all(m['role']==('client' if i%2==0 else 'seller') for i,m in enumerate(r['messages']))
 checks[key+'_models']=all(m['model']==('gpt-6.1-terra' if m['role']=='client' else 'gpt-6-luna') for m in r['messages'])
 checks[key+'_score_sum']=sum(c['score'] for c in r['evaluation']['criteria'])==r['evaluation']['total']
 checks[key+'_criteria']=[(c['id'],c['criterion']) for c in r['evaluation']['criteria']]==[(c['id'],c['criterion']) for c in scenario['criteria']]
 checks[key+'_complete_turns']=len(r['messages'])>=6 and len(r['messages'])%2==0
 checks[key+'_turn_requests']=len(r['turn_requests'])==len(r['messages'])//2 and all(m['text'] in request for m,request in zip(r['messages'][::2],r['turn_requests']))
freeze=load('pro/final_prompt_manifest.json')
checks['frozen_final_prompt_unchanged']=hashlib.sha256(prompts['final'].encode()).hexdigest()==freeze['prompt_sha256']
checks['holdout_dialogue_after_freeze']=(p/'runs/S3_final_dialogue.json').stat().st_mtime>(p/'final_prompt_manifest.json').stat().st_mtime
checks['no_initial_holdout_file']=not (p/'runs/S3_initial_dialogue.json').exists()
checks['no_initial_holdout']=not any(r['scenario_id']=='S3' and r['version']=='initial' for r in runs)
manifest=load('pro/prepared_manifest.json')
for f,h in manifest['files_sha256'].items(): checks['unchanged_'+f]=hashlib.sha256((ROOT/f).read_bytes()).hexdigest()==h
assert all(checks.values()),[k for k,v in checks.items() if not v]
data={'product':product,'scenarios':scenarios,'prompts':prompts,'runs':runs}
(p/'experiment.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
(p/'app/data.js').write_text('window.EXPERIMENT = '+json.dumps(data,ensure_ascii=False)+';\n')
(p/'verification.json').write_text(json.dumps({'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'checks':checks,'files_sha256':{str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in (p/'runs').glob('*.json')}},ensure_ascii=False,indent=2))
print(f'{len(checks)} checks passed; {len(runs)} real dialogues packaged')
