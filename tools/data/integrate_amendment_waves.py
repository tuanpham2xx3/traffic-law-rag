"""Integrate immutable amendment reviews and compute conservative split impact."""
from __future__ import annotations

import argparse
import copy
import hashlib
import html
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from bs4 import BeautifulSoup

from tools.data.amendment_relation_harness import BASE, ROOT, adapt_current_artifacts, audit_registry, digest, input_binding, write_report


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def article_family(doc, provision):
    match = re.search(r'Điều\s*(\d+)', provision, re.I)
    return doc + '::dieu_' + match[1] if match else None


def split_impact(edges, output):
    old_path = ROOT/'reports/reranker-balanced-v1/P1-assigned-v4/component-registry.json'
    decisions_path = old_path.with_name('split-decisions.json')
    gold_path = ROOT/'evals/gold/h1/contamination-registry.json'
    gold_pin = gold_path.with_suffix('.sha256')
    expected = gold_pin.read_text(encoding='utf-8').split()[0]
    if digest(gold_path) != expected:
        raise ValueError('gold_registry_hash_drift')
    old = load(old_path)
    parent = {}
    def find(node):
        parent.setdefault(node, node)
        if parent[node] != node:
            parent[node] = find(parent[node])
        return parent[node]
    def union(a,b):
        a,b=find(a),find(b)
        if a != b: parent[max(a,b)] = min(a,b)
    prior_split = {}; gold = set()
    by_doc = defaultdict(set)
    for component in old:
        families = component['families']
        for family in families:
            find(family); by_doc[family.split('::')[0]].add(family)
            prior_split[family] = component['split']
            if component['split'] == 'gold_blocked': gold.add(family)
        for family in families[1:]: union(families[0],family)
    gold.update(re.findall(r'[A-Z0-9-]+::dieu_\d+',gold_path.read_text(encoding='utf-8')))
    witnesses=[]
    for edge in edges:
        # This graph deliberately over-connects unknown/table/whole-document
        # scopes for leakage prevention. It is not a legal-truth graph.
        source = article_family(edge['source_doc'],edge['source_provision'])
        if not source: source = edge['source_doc']+'::document_scope'
        targets=[]
        for provision in edge['target_provisions']:
            family=article_family(edge['target_doc'],provision)
            if family: targets.append(family)
        if not targets:
            targets=sorted(by_doc[edge['target_doc']]) or [edge['target_doc']+'::document_scope']
        for target in targets:
            union(source,target)
            witnesses.append({'edge_id':edge['edge_id'],'source_family':source,'target_family':target,
                'interpretation':'conservative_leakage_guard_not_legal_semantic_verdict'})
    groups=defaultdict(set)
    for node in list(parent): groups[find(node)].add(node)
    components=[]; assignment={}
    for nodes in groups.values():
        splits={prior_split[n] for n in nodes if n in prior_split}
        blocked=bool(nodes & gold)
        split='gold_blocked' if blocked else (next(iter(splits)) if len(splits)==1 else 'quarantine')
        cid=min(nodes)
        record={'component_id':cid,'families':sorted(nodes),'split':split,
            'gold_members':sorted(nodes & gold),'prior_splits':sorted(splits),'train_admitted':False}
        components.append(record)
        for node in nodes: assignment[node]=record
    removals=[]
    for row in load(decisions_path):
        family=row.get('canonical_family') or row.get('source_node_id')
        component=assignment.get(family)
        if component and row.get('split')=='train' and component['split']!='train':
            removals.append({'chunk_id':row['chunk_id'],'family':family,'prior_split':'train',
                'new_split':component['split'],'reason':'new_relation_component_reaches_gold_or_conflicting_split'})
    for edge in edges:
        source=article_family(edge['source_doc'],edge['source_provision']) or edge['source_doc']+'::document_scope'
        component=assignment[source]
        edge['source_group']=component['component_id'];edge['split']=component['split']
    impact={'schema':'amendment-split-impact-v1','checked':True,'components':len(components),
        'gold_blocked_components':sum(c['split']=='gold_blocked' for c in components),
        'train_rows_to_remove':len(removals),'removals':removals,'witnesses':witnesses,
        'inputs':[input_binding(p) for p in (old_path,decisions_path,gold_path,gold_pin)],
        'actual_dataset_modified':False,'model_training_contamination_assessed':False}
    (output/'components.json').write_text(json.dumps(components,ensure_ascii=False,indent=2),encoding='utf-8')
    path=output/'gold-split-impact.json'
    path.write_text(json.dumps(impact,ensure_ascii=False,indent=2),encoding='utf-8')
    return path,impact


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    output=args.output.resolve();output.mkdir(parents=True,exist_ok=False)
    registry=adapt_current_artifacts();registry['edges']=[];registry['queue']=[]
    source_manifest=ROOT/'reports/reranker-balanced-v1/full-source-review-input-v2/full-source-review-manifest.json'
    source_rows=load(source_manifest)['sources']
    source_checks=[]
    for source in source_rows:
        valid=digest(Path(source['draft_path']))==source['draft_sha256'] and digest(Path(source['source_pdf']))==source['source_sha256']
        if not valid: raise ValueError('pinned_original_source_drift:'+source['doc_id'])
        source_checks.append({'doc_id':source['doc_id'],'draft_sha256':source['draft_sha256'],
            'source_sha256':source['source_sha256'],'unchanged':True})
    registry['inputs'].append(input_binding(source_manifest))
    reviewed=load(BASE/'bca/relation-review-v1.json')['relations']
    wave_files=[BASE/'amendment-harness-v1/bca-wave-v3/edges.json',
        BASE/'amendment-harness-v1/bxd-wave-v1/relations.json',BASE/'amendment-harness-v1/nd-wave-v3/edges.json',
        BASE/'amendment-harness-v1/gap-operative-wave-v1/edges.json',
        BASE/'amendment-harness-v1/nd184-article21-wave-v1/edges.json']
    for path in wave_files:
        payload=load(path);edges=payload['edges'] if isinstance(payload,dict) else payload
        registry['inputs'].append(input_binding(path))
        for original in edges:
            edge=copy.deepcopy(original)
            edge['effective_quote']=edge.get('effective_quote') or edge.get('temporal',{}).get('effective_quote')
            evidence=edge['evidence']
            if evidence.get('mode')=='source_image' and not evidence.get('reviewed_images'):
                images=[]
                for prior in reviewed:
                    if prior['from_doc']==edge['source_doc'] and edge['source_provision'].startswith(prior['from_provision']+'/'):
                        images.extend(prior.get('reviewed_images',[]))
                if images:
                    evidence['reviewed_images']=images
                elif evidence.get('page_text_path'):
                    evidence['mode']='pdf_text'
                    edge['review_provenance']='official_pdf_text_review'
            edge['integration_parent']=input_binding(path)
            edge['closure_complete']=False
            registry['edges'].append(edge)
        tasks=payload.get('remaining_queue',[]) if isinstance(payload,dict) else (load(path.with_name('queue.json')) if path.with_name('queue.json').exists() else [])
        registry['queue'].extend({'source':str(path.relative_to(ROOT)), 'item':task} for task in tasks)
    impact_path,impact=split_impact(registry['edges'],output)
    binding_path=BASE/'amendment-harness-v1/bca-source-binding-v1.json'
    binding=load(binding_path)
    if digest(Path(binding['parent_path']))!=binding['parent_sha256']:
        raise ValueError('source_binding_parent_drift')
    registry['inputs'].append(input_binding(binding_path))
    bindings={row['edge_id']:row for row in binding['rows']}
    for edge in registry['edges']:
        row=bindings.get(edge['edge_id'])
        if not row:continue
        if edge['operative_quote_sha256']!=row['operative_quote_sha256']:
            raise ValueError('binding_quote_revision_mismatch')
        edge['evidence']=row['evidence'];edge['physical_pages']=row['physical_pages']
        edge['source_binding_status']=row['source_binding_status']
        edge['temporal_binding_status']=row['temporal_binding_status']
        edge['binding_notes']=row.get('notes',[])
        edge['review_provenance']=row['review_provenance']
    registry['source_internal_reference_conflicts']=binding['source_internal_reference_conflicts']
    target_path=BASE/'amendment-harness-v1/target-diff-triage-v1/targets.json'
    appendix_path=BASE/'amendment-harness-v1/appendix-audit-v1/report.json'
    for audit_path in (target_path,appendix_path):registry['inputs'].append(input_binding(audit_path))
    targets={row['edge_id']:row for row in load(target_path)}
    appendices={row['edge_id']:row for row in load(appendix_path)['rows']}
    for edge in registry['edges']:
        target=targets.get(edge['edge_id'])
        if target:
            edge['target_canonical_verified']=target['target_canonical_verified']
            edge['target_verification']=target
        appendix=appendices.get(edge['edge_id'])
        if appendix:
            edge['appendix_review']=appendix
            edge['relation_scope_verified']=True
            if appendix['payload_status']=='plain_text_replacement_quote_verified_not_admitted':
                edge['payload_shape']='plain_text'
                edge['payload_verified']=True
    temporal_root=BASE/'amendment-harness-v1/temporal-overlap-v3'
    composition_root=BASE/'amendment-harness-v1/appendix-composition-v1'
    composition=load(composition_root/'groups.json')
    packets={p['packet_id']:p for p in load(composition_root/'payload-packets.json')}
    reviewed_groups=load(temporal_root/'overlap-groups.json')
    for group in reviewed_groups:
        matches=[g for g in composition if set(g['edge_ids'])==set(group['edge_ids'])]
        if not matches:continue
        if len(matches)!=1:raise ValueError('ambiguous_composition_review')
        review=matches[0];packet=packets[review['payload_packet_id']]
        text_path=Path(packet['text_path'])
        text=text_path.read_text(encoding='utf-8')
        if hashlib.sha256(text.encode('utf-8')).hexdigest()!=packet['text_utf8_sha256']:
            raise ValueError('composition_source_drift')
        if digest(Path(packet['snapshot_path']))!=packet['snapshot_sha256']:
            raise ValueError('composition_snapshot_drift')
        if text[packet['start']:packet['end']]!=packet['quote']:raise ValueError('composition_quote_drift')
        if review['replacement_term_from'] in packet['quote']:raise ValueError('old_term_survives')
        group['clear_coarse_overlap_flag']=True
        group['disposition']=review['disposition']
        group['payload_review']=review
    combined_path=output/'combined-overlap-review.json'
    combined_path.write_text(json.dumps(reviewed_groups,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    registry['overlap_review']={'path':str(combined_path),'sha256':digest(combined_path)}
    for name in ('groups.json','payload-packets.json'):
        registry['inputs'].append(input_binding(composition_root/name))
    for name in ('overlap-groups.json','decisions.json','nd236-schedules.json','nd218-schedules.json'):
        registry['inputs'].append(input_binding(temporal_root/name))
    schedules=load(temporal_root/'nd236-schedules.json')+load(temporal_root/'nd218-schedules.json')
    schedule_map=defaultdict(list)
    for schedule in schedules:schedule_map[schedule['edge_id']].append(schedule)
    for edge in registry['edges']:
        if edge['edge_id'] in schedule_map:edge['subprovision_schedules']=schedule_map[edge['edge_id']]
    registry['gold_split_impact']={'checked':True,'registry_path':str(impact_path),'registry_sha256':digest(impact_path)}
    marker_counts=Counter()
    gap_path=BASE/'amendment-harness-v1/marker-gap-audit-v1.json'
    gap=load(gap_path)
    registry['inputs'].append(input_binding(gap_path))
    special_links={row['marker_id']:row['edge_ids'] for row in gap['candidate_links']}
    marker_articles={}
    for body_path in (BASE/'vietnamese-bodies-v3').glob('*/body.html'):
        current=None
        for anchor in BeautifulSoup(body_path.read_text(encoding='utf-8'),'html.parser').select('a[name]'):
            name=anchor.get('name','')
            match=re.fullmatch(r'dieu_(\d+)',name)
            if match: current=match[1]
            if anchor.get('data-type')=='amend-guidance':marker_articles[(body_path.parent.name,name)]=current
    for marker in registry['markers']:
        number=marker_articles.get((marker['doc_id'],marker.get('anchor')))
        links=[]
        for edge in registry['edges']:
            if edge['target_doc'] != marker['doc_id']: continue
            for provision in edge['target_provisions']:
                target=re.search(r'Điều\s*(\d+)',provision,re.I)
                if number and target and target[1]==number: links.append(edge['edge_id']);break
        marker['relation_edge_ids']=sorted(set(links))
        marker['relation_edge_ids']=sorted(set(marker['relation_edge_ids']+special_links.get(marker['marker_id'],[])))
        links=marker['relation_edge_ids']
        marker['disposition']='blocked'
        marker['reason']='Known operative relation linked; incoming/outgoing search closure incomplete.' if links else 'No verified operative relation linked; combined amendment/guidance marker requires source discovery.'
        marker_counts['linked' if links else 'unlinked']+=1
    registry['instrument_scans']=[{'doc_id':doc,'incoming_complete':False,'outgoing_complete':False,
        'temporal_complete':False,'edition_verified':True,'evidence_paths':[]} for doc in sorted({e['source_doc'] for e in registry['edges']})]
    report=audit_registry(registry)
    blockers=[]
    for edge,result in zip(registry['edges'],report['edge_results']):
        blockers.append({'edge_id':edge['edge_id'],'source_doc':edge['source_doc'],'source_provision':edge['source_provision'],
            'target_doc':edge['target_doc'],'targets':edge['target_provisions'],'source_scope_status':edge['verdict'],
            'block_reason':edge.get('block_reason'),'issues':result['issues'],
            'remaining_obligations':['exact_target_edition_review','incoming_outgoing_closure']})
    for filename,payload in [('source-integrity.json',source_checks),('blocked-review.json',blockers),
        ('timeline.json',[{k:e.get(k) for k in ('edge_id','source_doc','source_provision','effective_from','effective_quote','temporal','transition')} for e in registry['edges']])]:
        (output/filename).write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
    write_report(registry,report,output/'audit')
    cards=[]
    for edge in registry['edges']:
        evidence=edge['evidence'];links=[]
        for image in evidence.get('reviewed_images',[]):
            image_path=Path(image['path']).resolve()
            href='/'+image_path.relative_to(ROOT).as_posix()
            links.append('<a target="_blank" rel="noopener" href="'+html.escape(href,quote=True)+'">Ảnh nguồn '+str(image.get('physical_page',''))+'</a>')
        if Path(evidence.get('snapshot_path','')).suffix.lower()=='.pdf':
            href='/'+Path(evidence['snapshot_path']).resolve().relative_to(ROOT).as_posix()+'#page='+str((edge.get('physical_pages') or [1])[0])
            links.append('<a target="_blank" rel="noopener" href="'+html.escape(href,quote=True)+'">PDF nguồn</a>')
        target=edge.get('target_verification') or {}
        proof=html.escape(target.get('target_quote') or target.get('reason') or 'Chưa đối chiếu được đoạn đích.')
        schedule=html.escape(json.dumps(edge.get('subprovision_schedules') or edge.get('temporal') or edge.get('transition') or {},ensure_ascii=False,indent=2))
        title=html.escape(edge['source_doc']+' '+edge['source_provision']+' → '+edge['target_doc']+' '+', '.join(edge['target_provisions']))
        quote=html.escape(edge['operative_quote']).replace('\r','&#13;').replace('\n','&#10;')
        cards.append('<details><summary>'+title+'</summary><p>'+html.escape(edge['operation']+'; '+str(edge.get('effective_from'))+'; '+edge['verdict'])+'</p><p>'+' · '.join(links)+'</p><div class="pair"><section><h3>Điều khoản sửa đổi</h3><pre>'+quote+'</pre></section><section><h3>Đoạn đích và phạm vi đối chiếu</h3><pre>'+proof+'</pre></section></div><details><summary>Hiệu lực / chuyển tiếp</summary><pre>'+schedule+'</pre></details><p>'+html.escape(str(edge.get('block_reason') or 'Chuỗi quan hệ hai chiều còn cần rà.'))+'</p></details>')
    (output/'review.html').write_text('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Quan hệ sửa đổi</title><style>*{box-sizing:border-box;overflow-wrap:anywhere}body{font:16px system-ui;max-width:1400px;margin:24px auto;padding:16px}details{padding:12px;border:1px solid #ccd;margin:8px}summary{cursor:pointer}pre{white-space:pre-wrap;line-height:1.5}input{padding:12px;width:90%}.pair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px}.pair>section{min-width:0}@media(max-width:800px){.pair{grid-template-columns:minmax(0,1fr)}}</style><h1>Quan hệ sửa đổi — kiểm chứng theo nguồn</h1><p>'+html.escape(report['gate'])+'</p><input id="q" placeholder="Tìm mã văn bản, Điều, nội dung">'+''.join(cards)+'<script>q.oninput=()=>document.querySelectorAll("body > details").forEach(d=>d.hidden=!d.textContent.toLowerCase().includes(q.value.toLowerCase()))</script>',encoding='utf-8')
    summary={k:v for k,v in report.items() if k not in {'edge_results','marker_results'}}
    summary.update(marker_links=dict(marker_counts),train_rows_to_remove=impact['train_rows_to_remove'],wave_inputs=[input_binding(p) for p in wave_files])
    summary['original_pdf_draft_pairs_verified_unchanged']=len(source_checks)
    summary['source_binding_edges_reviewed']=len(bindings)
    summary['source_internal_reference_conflicts']=len(binding['source_internal_reference_conflicts'])
    summary['exact_target_verified']=sum(e.get('target_canonical_verified') is True for e in registry['edges'])
    summary['appendix_scope_verified']=len(appendices)
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':main()
