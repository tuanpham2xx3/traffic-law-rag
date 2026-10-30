"""Read-only historical coverage reconciliation; never promotes heuristic units."""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]


def family(value):
    match = re.match(r'(.+?::dieu_\d+)', value or '')
    return match.group(1) if match else None


def reconcile(units, questions):
    merged = {}
    for unit in units:
        key = (unit.get('family') or ('unresolved', unit['origin'], unit['unit_id']), unit['text'])
        if key not in merged:
            merged[key] = dict(unit, origins=[], aliases=[], tentative_question_ids=[], semantic_covered=False)
        merged[key]['origins'] = sorted(set(merged[key]['origins'] + [unit['origin']]))
        merged[key]['aliases'].append(unit['unit_id'])
    by_family = {}
    for unit in merged.values():
        by_family.setdefault(unit.get('family'), []).append(unit)
    question_ledger = []
    for question in questions:
        fam = family(question.get('source_chunk_id'))
        quotes = [f.get('quote') for f in question.get('required_facts', []) if isinstance(f, dict) and f.get('quote')]
        hits = []
        for unit in by_family.get(fam, []) if fam else []:
            if quotes and all(quote in unit['text'] for quote in quotes):
                hits.append(unit['unit_id'])
                unit['tentative_question_ids'].append(question['id'])
        missing = ['verified_semantic_unit_mapping']
        if not fam:
            missing.append('source_family')
        if not quotes:
            missing.append('required_fact_quotes')
        if quotes and not hits:
            missing.append('same_family_exact_quote_unit')
        question_ledger.append(dict(id=question['id'], family_claim=fam, tentative_unit_ids=hits,
                                    mapping_status='tentative_only' if hits else 'unmapped', missing_context=missing))
    for unit in merged.values():
        unit['status'] = 'uncertain_tentative_hit' if unit['tentative_question_ids'] else 'uncertain_no_tentative_hit'
        unit['denominator_verified'] = False
    return dict(gate='STOP_DENOMINATOR_NOT_VERIFIED', units=list(merged.values()), questions=question_ledger)


def source_units(chunks, decisions, protected):
    from tools.data.question_pool_source_rebind import canonical_family, PROTECTED
    result = {}
    for chunk in chunks:
        fam = canonical_family(chunk)
        bodyhash = hashlib.sha256(chunk['text'].encode()).hexdigest()
        key = (fam or chunk['chunk_id'], bodyhash)
        decision = decisions.get(chunk['chunk_id'], {})
        group = decision.get('component_id') or decision.get('frozen_group_id')
        split = decision.get('split') or decision.get('proposed_prior_split')
        eligibility = ('protected' if fam in protected or split in PROTECTED else
                       'non_article_context' if not fam else
                       'source_group_pending' if not group else
                       'train_source_review_candidate' if split == 'train' else 'split_pending')
        if key not in result:
            result[key] = dict(unit_id='sourcebody:'+hashlib.sha256(repr(key).encode()).hexdigest()[:24],
                               canonical_family=fam, body_sha256=bodyhash, text=chunk['text'],
                               chunk_ids=[], source_groups=[], splits=[], eligibility=eligibility,
                               semantic_propositions=None, source_records=[])
        item = result[key]
        if eligibility == 'protected':
            item['eligibility'] = eligibility
        item['chunk_ids'].append(chunk['chunk_id'])
        if group and group not in item['source_groups']:
            item['source_groups'].append(group)
        if split and split not in item['splits']:
            item['splits'].append(split)
        item['source_records'].append(dict(chunk_id=chunk['chunk_id'], source_md=chunk.get('source_md'),
                                           content_hash=chunk.get('content_hash'), heading_chain=chunk.get('heading_chain')))
    return list(result.values())


def source_groundwork(output):
    from tools.data.question_pool_campaign import H
    from tools.data.question_pool_source_rebind import CORE, PROTECTED
    source = Path('reports/question-pool-source-rebind-v4')
    manifest = json.loads((source/'manifest.json').read_text(encoding='utf-8'))
    for name, expected in manifest['inputs'].items():
        if digest(Path(name)) != expected:
            raise ValueError('source_rebind_input_drift:'+name)
    for name, expected in manifest['outputs'].items():
        if digest(source/name) != expected:
            raise ValueError('source_rebind_output_drift:'+name)
    core = Path(CORE)/'source-corpus.candidate.jsonl'
    expansion = Path(H)/'train-chunk-revision-v2/chunks.jsonl'
    rebind = json.loads((Path(CORE)/'conservative-split-rebind.json').read_text(encoding='utf-8'))
    decisions = {r['chunk_id']:r for r in rebind['rows']}
    splitpaths = [Path('reports/reranker-balanced-v1/P1-split-v3/split-decisions.json'), Path(H)/'train-split-v2/split-decisions.json']
    protected = set()
    for p in splitpaths:
        for r in json.loads(p.read_text(encoding='utf-8')):
            if p == splitpaths[1]:
                decisions[r['chunk_id']] = r
            if r.get('split') in PROTECTED and r.get('canonical_family'):
                protected.add(r['canonical_family'])
    for entry in rebind['gold_inputs']:
        path = Path(entry['path'])
        if digest(path) != entry['sha256']:
            raise ValueError('gold_drift:'+str(path))
        for match in re.finditer(r'[A-Z0-9-]+::dieu_\d+', path.read_text(encoding='utf-8-sig')):
            protected.add(re.sub(r'-(?:P[12]|PART[12])(?=::)', '', match.group()))
    chunks = load(core)+load(expansion)
    units = source_units(chunks, decisions, protected)
    bychunk = {cid:u for u in units for cid in u['chunk_ids']}
    propspath = Path('reports/reranker-balanced-v1/P2-propositions-v6/propositions.jsonl')
    proprefs = []
    for prop in load(propspath):
        supports = prop.get('supports') or []
        bound = bool(supports) and all(s.get('chunk_id') in bychunk and s.get('quote') and s['quote'] in bychunk[s['chunk_id']]['text'] for s in supports)
        proprefs.append(dict(id=prop['id'], source_quote_bound=bound, review_reused=False,
                             reason='exact_current_support_pending_packet_fact_scope_proof' if bound else 'current_support_not_exact',
                             source_unit_ids=sorted({bychunk[s['chunk_id']]['unit_id'] for s in supports if s.get('chunk_id') in bychunk})))
    packets = []
    families = sorted({u['canonical_family'] for u in units if u['canonical_family'] and u['eligibility'] != 'protected'})
    for fam in families:
        members = [u for u in units if u['canonical_family']==fam]
        packets.append(dict(packet_id='scope:'+fam, canonical_family=fam, source_units=members,
                            review_required=['road_traffic_domain_per_proposition','atomic_answer_units_with_exact_quotes','subject_vehicle_action_condition_threshold_exception','taxonomy_crosswalk','enumeration_and_heading_scope'],
                            output_contract='zero_or_more_atomic_units_or_excluded_or_uncertain; never one_chunk_equals_one_proposition',
                            train_eligible=False))
    summary = dict(gate='CONTINUE_DENOMINATOR_SEMANTIC_REVIEW', source_records=len(chunks), distinct_source_bodies=len(units),
                   structural_eligibility=dict(Counter(u['eligibility'] for u in units)), verified_source_input_manifest=True,
                   protected_families=len(protected), minimal_family_scope_packets=len(packets),
                   source_bound_proposition_references=sum(r['source_quote_bound'] for r in proprefs), proposition_reference_rows=len(proprefs),
                   reused_semantic_reviews=0, verified_semantic_denominator=None, coverage_percent=None)
    output.mkdir(parents=True, exist_ok=False)
    for name, records in [('source-body-inventory.jsonl',units),('semantic-review-jobs.jsonl',packets),('proposition-rebinding.jsonl',proprefs)]:
        (output/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf-8')
    (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    pins = dict(manifest['inputs'])
    pins[str(source/'manifest.json')] = digest(source/'manifest.json')
    pins[str(propspath)] = digest(propspath)
    (output/'manifest.json').write_text(json.dumps(dict(inputs=pins,outputs={p.name:digest(p) for p in output.iterdir()}),indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-groundwork', action='store_true')
    args = parser.parse_args()
    if args.source_groundwork:
        source_groundwork(args.output)
        return
    root = Path('.')
    base = root / 'reports/reranker-balanced-v1'
    expansion = base / 'source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
    paths = dict(core=base/'P0-inventory-v4/legal-unit-candidates.jsonl',
                 expansion=expansion/'coverage-inventory-v2/answer-units.jsonl',
                 excluded=expansion/'coverage-inventory-v2/excluded-units.jsonl',
                 propositions=base/'P2-propositions-v6/propositions.jsonl',
                 core_taxonomy=base/'P2-propositions-v6/taxonomy-v1.json',
                 expansion_taxonomy=expansion/'coverage-inventory-v2/taxonomy.json',
                 source_revision=expansion/'train-source-edition-v3/source-revision.jsonl',
                 pool=root/'reports/question-pool-reconciliation-v2/registry.jsonl')
    units = []
    for row in load(paths['core']):
        units.append(dict(unit_id=row['legal_unit_id'], family=row.get('canonical_family'), text=row['text'],
                          origin='core', source_hash_claim=row.get('source_content_hash'),
                          source_locator=row.get('source_locator'), topic_claim=row.get('topic'),
                          historical_disposition=row.get('disposition'),
                          missing_verification=['atomic_proposition', 'semantic_taxonomy', 'road_domain_scope', 'current_source_binding', 'Gold_registry']))
    for row in load(paths['expansion']):
        units.append(dict(unit_id=row['unit_id'], family=family(row.get('article_family')), text=row['text'],
                          origin='expansion', source_hash_claim=None, topic_claim=row.get('topic'),
                          historical_disposition=row.get('disposition'),
                          missing_verification=['atomic_proposition', 'semantic_taxonomy', 'road_domain_scope', 'current_source_binding', 'Gold_registry']))
    result = reconcile(units, load(paths['pool']))
    # Existing proposition reviews are useful references, not proof of corpus exhaustiveness.
    props = load(paths['propositions'])
    result['summary'] = dict(gate=result['gate'], input_units=len(units), deduplicated_structural_units=len(result['units']),
                             verified_denominator_units=0, verified_covered_units=0, coverage_percent=None,
                             questions=len(result['questions']), query_variants_with_tentative_hits=sum(bool(q['tentative_unit_ids']) for q in result['questions']),
                             statuses=dict(Counter(u['status'] for u in result['units'])),
                             reviewed_proposition_reference_rows=len(props), protected_unit_count=None,
                             uncovered_verified_units=None,
                             reason='Core inventory is structural; core taxonomy provisional; expansion taxonomy heuristic. No unified per-unit scope/source/Gold verification.',
                             next_locked_action='No quota/gap generation or COVERAGE receipt until unified denominator and semantic question mappings are verified.')
    args.output.mkdir(parents=True, exist_ok=False)
    def write_jsonl(name, rows):
        (args.output/name).write_text(''.join(json.dumps(row, ensure_ascii=False, sort_keys=True)+'\n' for row in rows), encoding='utf-8')
    write_jsonl('coverage-by-unit.jsonl', result['units'])
    write_jsonl('question-unit-mapping.jsonl', result['questions'])
    write_jsonl('historical-excluded-units.jsonl', load(paths['excluded']))
    write_jsonl('proposition-review-references.jsonl', props)
    (args.output/'summary.json').write_text(json.dumps(result['summary'], ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    manifest = dict(inputs={str(p):digest(p) for p in paths.values()}, outputs={p.name:digest(p) for p in args.output.iterdir()}, train_admitted=False)
    (args.output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result['summary'], ensure_ascii=False))


if __name__ == '__main__':
    main()
