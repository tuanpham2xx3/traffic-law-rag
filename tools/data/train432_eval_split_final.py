"""Finite reviewed-scope exposure closure and whole-group allocation primitives."""
from collections import defaultdict


class Groups:
    def __init__(self):self.parent={}
    def find(self,x):
        self.parent.setdefault(x,x)
        if self.parent[x]!=x:self.parent[x]=self.find(self.parent[x])
        return self.parent[x]
    def union(self,a,b):self.parent[self.find(b)]=self.find(a)


def close_train_exposure(scopes,reviews,additional_family_groups):
    groups=Groups();families=defaultdict(list)
    for s in scopes:
        groups.union('family:'+s['family'],'component:'+s['component_id']);families[s['family']].append(s)
    for linked in additional_family_groups:
        for f in linked[1:]:groups.union('family:'+linked[0],'family:'+f)
    byid={s['scope_id']:s for s in scopes};review={r['scope_id']:r for r in reviews}
    blocked={groups.find('family:'+byid[r['scope_id']]['family']) for r in reviews if r['decision']=='HOLD_TRAIN_OVERLAP'}
    allowed=[];held={}
    for s in scopes:
        if groups.find('family:'+s['family']) in blocked:held[s['scope_id']]='CONNECTED_TRAIN_FACT_EXPOSURE'
        elif review.get(s['scope_id'],{}).get('decision')!='CLEAR_FINITE_REVIEW':held[s['scope_id']]='SOURCE_OR_REVIEW_HOLD'
        else:allowed.append(s)
    return allowed,held


def pack_groups(groups,validation_count=70,test_count=100):
    """Choose a validation subset; leave whole remaining groups for test/reserve."""
    total=sum(len(rows) for rows in groups.values())
    if total<validation_count+test_count:return None
    paths={0:()}
    for key in sorted(groups):
        n=len(groups[key]);new={}
        for count,path in list(paths.items()):
            if count+n<=total-test_count and count+n not in paths:
                new.setdefault(count+n,path+(key,))
        paths.update(new)
    feasible=[n for n in paths if n>=validation_count]
    if not feasible:return None
    chosen=set(paths[min(feasible)])
    return {g:'validation' if g in chosen else 'test' for g in groups}
