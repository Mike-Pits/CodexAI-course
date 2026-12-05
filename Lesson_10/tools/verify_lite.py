from report_common import *
import hashlib
m=load('lite/materials.json'); a=load('lite/runs/02_luna_before.json'); b=load('lite/runs/05_luna_after.json'); o=load('lite/runs/04_sol_optimize.json'); e=load('lite/runs/03_sol_evaluate_before.json'); f=load('lite/runs/06_sol_evaluate_after.json')
checks={'same_vacancy':a['inputs']['vacancy']==b['inputs']['vacancy']==m['vacancy'],'same_resume':a['inputs']['resume']==b['inputs']['resume']==m['resume'],'initial_prompt_matches':a['prompt']==m['initial_prompt'],'updated_prompt_matches':b['prompt']==o['updated_prompt'],'same_criteria':[(x['id'],x['criterion']) for x in e['criteria']]==[(x['id'],x['criterion']) for x in f['criteria']],'before_score_sum':sum(x['score'] for x in e['criteria'])==e['total'],'after_score_sum':sum(x['score'] for x in f['criteria'])==f['total'],'six_runs':len(list((ROOT/'lite/runs').glob('*.json')))==6}
assert all(checks.values()),checks
result={'checks':checks,'scores':{'before':e['total'],'after':f['total'],'maximum':6},'files_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'lite/runs').glob('*.json')}}
(ROOT/'lite/verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result['checks'],ensure_ascii=False))
