"""Explicit two-call6144 schema recovery; preserve all original attempts."""
from pathlib import Path
from tools.eval import unit_verification_trial as trial
from tools.eval.proposition_shadow import read, write, sha, records, valid_result

ROOT = trial.ROOT/'question-recovery-v1'


def prepare():
    if ROOT.exists(): raise ValueError('immutable_run_exists')
    jobs={j['id']:j for j in read(trial.NL/'question-jobs.json')}
    results=records(trial.NL,'question-results.json',{k:j['prompt'] for k,j in jobs.items()})
    failed=[]
    for cid,j in jobs.items():
        r=results.get(cid,{})
        payload=r.get('response',{})
        if not r.get('ok') or set(payload)!={'cases'} or len(payload['cases'])!=20:
            failed.append(j)
    if len(failed)!=2: raise ValueError('explicit_two_recovery_scope')
    ROOT.mkdir(parents=True)
    write(ROOT,'jobs.json',failed)
    write(ROOT,'manifest.json',{'additional_attempt_budget':2,'automatic_retries':0,
                               'max_output_tokens':6144,'original_failed_calls_retained':True,
                               'pins':{str(p):sha(p) for p in [trial.NL/'question-jobs.json',trial.NL/'question-results.json',ROOT/'jobs.json',Path(__file__)]}})
    print({'original_attempts':3,'explicit_recovery_jobs':2})


def freeze():
    for p,h in read(ROOT/'manifest.json')['pins'].items():
        if sha(Path(p))!=h: raise ValueError('recovery_input_drift')
    jobs={j['id']:j['prompt'] for j in read(ROOT/'jobs.json')}
    results=records(ROOT,'results.json',jobs)
    for cid,prompt in jobs.items():
        payload=valid_result(results.get(cid,{}),prompt)
        if set(payload)!={'cases'} or len(payload['cases'])!=20: raise ValueError('recovery_unknown_not_passed')
    destination=trial.ROOT/'language60-recovered-v1'
    if destination.exists(): raise ValueError('immutable_run_exists')
    destination.mkdir(parents=True)
    for n in ('packs.json','question-jobs.json','question-manifest.json'):
        write(destination,n,read(trial.NL/n))
    original=read(trial.NL/'question-results.json')
    merged={**original,'results':[results.get(r['id'],r) for r in original['results']]}
    write(destination,'question-results.json',merged)
    write(destination,'recovery-provenance.json',{'attempts':5,'original_attempts_path':str(trial.NL/'question-results.json'),
                                                'recovery_attempts_path':str(ROOT/'results.json'),
                                                'pins':{str(p):sha(p) for p in [trial.NL/'question-results.json',ROOT/'results.json',Path(__file__)]}})
    trial.NL=destination
    trial.freeze_questions()


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('stage',choices=('prepare','freeze'))
    {'prepare':prepare,'freeze':freeze}[p.parse_args().stage]()
