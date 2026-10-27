"""Separate bounded source-revision review; never reopens an old campaign."""
import hashlib
import json
import threading
from pathlib import Path
from tools.data import coverage_campaign as common
from tools.data import pilot_synthetic_questions as api


class RevisionClient:
    def __init__(self, root, send=None):
        self.ROOT=Path(root)
        self.raw=self.ROOT/'raw'
        self.raw.mkdir(parents=True,exist_ok=True)
        self.config=json.loads((self.ROOT/'budget.json').read_text(encoding='utf-8'))
        common.lock_json(self.ROOT/'budget-lock.json',self.config)
        billing=self.ROOT/'billing.json'
        self.budget_root=Path(json.loads(billing.read_text(encoding='utf-8'))['root']) if billing.exists() else self.ROOT
        if (not self.ROOT.resolve().is_relative_to(self.budget_root.resolve())
            or json.loads((self.budget_root/'budget-lock.json').read_text(encoding='utf-8'))!=self.config):
            raise ValueError('shared_budget_scope_changed')
        self.lock=threading.Lock()
        self.send=send or self._send
        self.digest=common.digest
        self.write=common.write
        self.lock_json=common.lock_json

    def _send(self,prompt,name):
        api.ROOT=self.raw
        api.MODEL=self.config['model']
        return api.call(prompt,name,timeout_seconds=self.config['timeout_seconds'])

    def usage(self):
        receipts=[p for p in self.budget_root.rglob('*.request.json') if p.parent.name=='raw']
        completed=[]
        for p in self.budget_root.rglob('api-*.json'):
            if p.parent.name!='raw':continue
            if not p.name.endswith('.request.json'):
                try:completed.append((p,json.loads(p.read_text(encoding='utf-8'))))
                except (OSError,json.JSONDecodeError):continue
        totals={}
        for _,row in completed:
            for k,v in row.get('usage',{}).items():
                if isinstance(v,(int,float)) and not isinstance(v,bool):totals[k]=totals.get(k,0)+v
        complete_names={p.resolve() for p,_ in completed}
        inflight=sum(json.loads(p.read_text(encoding='utf-8')).get('token_reservation_proxy',0)
                     for p in receipts if p.with_name(p.name.replace('.request.json','.json')).resolve() not in complete_names)
        failures=0
        for _,row in sorted(completed,key=lambda pair:pair[0].stat().st_mtime_ns,reverse=True):
            if row.get('ok'):break
            failures+=1
        return {'reserved_or_sent_requests':len(receipts),'reported_usage':totals,
                'pending_or_interrupted_requests':max(0,len(receipts)-len(completed)),
                'pending_token_reservation_proxy':inflight,'consecutive_completed_failures':failures,
                'request_limit':self.config['request_limit'],'reported_token_limit':self.config['reported_token_limit']}

    def check_gate(self):
        gate=json.loads((self.ROOT/'admission-gate.json').read_text(encoding='utf-8'))
        if gate.get('gate')!='PASS_CONSERVATIVE_RELATIONS_FOR_REJUDGE':raise RuntimeError('STOP_SOURCE_GATE')
        for name,digest in gate.get('inputs',{}).items():
            if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest:raise ValueError('source_gate_input_changed:'+name)

    def request(self,prompt,stage,attempt=0):
        if type(attempt) is not int or attempt not in (0,1):raise ValueError('attempt_limit')
        digest=hashlib.sha256(prompt.encode()).hexdigest()
        name='api-'+stage+'-'+digest[:20]+f'-a{attempt}'
        raw=self.raw/(name+'.json');receipt=self.raw/(name+'.request.json')
        prov={'raw':'raw/'+raw.name,'prompt_sha256':digest,'model_requested':self.config['model']}
        with self.lock:
            if receipt.exists():
                old=json.loads(receipt.read_text(encoding='utf-8'))
                if old.get('prompt')!=prompt or old.get('model')!=self.config['model']:raise ValueError('receipt_changed')
                if raw.exists():
                    result=json.loads(raw.read_text(encoding='utf-8'))
                    if result.get('model')!=self.config['model']:raise ValueError('cached_model_changed')
                    return result,prov
                return {'ok':False,'error':'interrupted_or_inflight_request','model':self.config['model']},prov
            if raw.exists():raise ValueError('response_without_receipt')
            self.check_gate()
            u=self.usage()
            # Byte-based prompt proxy plus output cap; not a billed-token count.
            reserve=len(prompt.encode('utf-8'))+8024
            if (u['reserved_or_sent_requests']>=self.config['request_limit']
                or u['reported_usage'].get('total_tokens',0)+u['pending_token_reservation_proxy']+reserve>self.config['reported_token_limit']):
                raise RuntimeError('STOP_REJUDGE_BUDGET')
            if u['consecutive_completed_failures']>=3:raise RuntimeError('STOP_PROVIDER_THREE_FAILURES')
            self.write(receipt,{'stage':stage,'attempt':attempt,'model':self.config['model'],'prompt':prompt,
                'prompt_sha256':digest,'state':'reserved_before_send','token_reservation_proxy':reserve})
        result=self.send(prompt,name)
        with self.lock:self.write(self.ROOT/'usage.json',self.usage())
        return result,prov
