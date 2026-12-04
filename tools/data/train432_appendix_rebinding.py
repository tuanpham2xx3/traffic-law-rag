"""Immutable source-span and exposure overlay for three legacy appendix bindings."""
from __future__ import annotations
import copy
import re
from pathlib import Path
from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.train432_normalize_metadata import SOURCE, digest

BUNDLE = ROOT/'reports/missing12-source-revision-bundle-v2'
BASE = ROOT/'reports/missing12-bounded-train-v1'
LINEAGE = ROOT/'reports/all33-baseline-lineage-v1/audit-v2/baseline-train-chunks.jsonl'
OUT = ROOT/'reports/train432-pretrain-v2/appendix-rebinding/revision2'
SPECS = [
    ('next50-015', 'au::fe089d08298570ae90373a45'),
    ('wave9-036', 'au::74b3d46e99de7b935d0b4d23'),
    ('next50-026', 'au::d6da0b6fece65285ef59ccb9'),
]


def match_span(text, quote):
    """Only whitespace variation is allowed; never erase punctuation or case."""
    pattern = r'\s+'.join(re.escape(s) for s in quote.split())
    hits = list(re.finditer(pattern, text)) if pattern else []
    if len(hits) != 1:
        raise ValueError('source_quote_not_unique')
    return hits[0].span()


def build():
    questions = load_jsonl(SOURCE/'train.jsonl')
    qmap = {q['id']: q for q in questions}
    units = load_jsonl(BUNDLE/'answer-units.jsonl')
    umap = {u['unit_id']: u for u in units}
    registry = {r['source_id']: r for r in load_jsonl(BUNDLE/'source-files.jsonl')}
    components = load_jsonl(BASE/'03-components/components.jsonl')
    owner = {f: c for c in components for f in c['families']}
    splits = {r['component_id']: r for r in load_jsonl(BASE/'04-split/component-split.jsonl')}
    baseline = load_jsonl(LINEAGE)
    rows = []; pins = []; witnesses = {}
    for qid, uid in SPECS:
        q = qmap[qid]; c = q['candidates'][0]; u = umap[uid]
        source = registry[u['source_id']]
        path = Path(source['markdown_path'])
        if not path.is_absolute(): path = ROOT/'data/laws/unified37/v1'/path
        raw = path.read_bytes(); text = raw.decode('utf-8-sig'); pins.append(path)
        if sha_bytes(raw) != source['markdown_sha256'] or text[u['char_start']:u['char_end']] != u['raw_quote']:
            raise ValueError('pinned_source_mismatch:'+uid)
        visible = c.get('candidate_passage_visible') or c['passage']
        start, end = match_span(text, visible)
        overlapping = [v for v in units if v['source_id'] == u['source_id'] and v['char_start'] < end and v['char_end'] > start]
        if uid not in {v['unit_id'] for v in overlapping}: raise ValueError('target_not_consumed')
        family = u['family']; comp = owner[family]
        heading = u['heading_context']
        # Locate the actual appendix heading before this passage, allowing repeated references elsewhere.
        heading_hits = list(re.finditer(re.escape(heading), text[:start]))
        if not heading_hits: raise ValueError('appendix_heading_absent')
        h = heading_hits[-1]
        prior = c['canonical_family']
        occurrences = [{'query_id': x['id'], 'candidate_index': i, 'candidate_sha256': digest(y),
                        'label': y['label'], 'chunk_id': y.get('chunk_id')}
                       for x in questions for i, y in enumerate(x['candidates']) if y.get('canonical_family') == prior]
        chunkids = {c.get('chunk_id'), c.get('prior_mislabelled_chunk_id')}
        lineage = [r for r in baseline if r.get('chunk_id') in chunkids]
        witness = dict(path=str(path), source_sha256=sha_bytes(raw), char_start=start, char_end=end,
                       quote=text[start:end], quote_sha256=sha_bytes(text[start:end].encode()),
                       heading_quote=text[h.start():h.end()], heading_char_start=h.start(), heading_char_end=h.end(),
                       unit_ids=[v['unit_id'] for v in overlapping], pdf_bindings=source['pdf_bindings'])
        witnesses[qid] = witness
        rows.append(dict(query_id=qid, legacy_family=prior, resolved_family=family,
            target_unit_id=uid, source_witness=witness, consumed_occurrences=occurrences,
            baseline_matching_consumed_chunks=lineage,
            baseline_interpretation='matched exact runtime chunk IDs only; other lineage exposure is retained globally',
            exposed_families_retained=sorted({prior, family}), component_id=comp['component_id'],
            component_instruments=comp['instruments'], prior_component_split=splits[comp['component_id']],
            evaluation_disposition='EXCLUDED_TRAIN_EXPOSURE',
            protected_instruments=sorted(set(comp['instruments']) & {'TT-11-2024-BGTVT','TT-73-2024-BCA'}),
            split_changed=False, train_admitted=False))
    q = copy.deepcopy(qmap['next50-026']); u = umap[SPECS[2][1]]
    q['query'] = 'Theo khoản 1 Phụ lục số 06 của Thông tư 19/2026/TT-BXD, một trường hợp xe hoặc tổ hợp xe phải khảo sát đường bộ trước khi lưu hành trên tuyến đã vào cấp được công bố là gì?'
    q['required_facts'] = [{'fact': 'Xe hoặc tổ hợp xe (bao gồm hàng hóa nếu có) có tải trọng trục xe vượt quy định tại Điều 14, trong điều kiện khoản 1 Phụ lục số 06, thuộc trường hợp phải khảo sát đường bộ.', 'quote': qmap['next50-026']['candidates'][0]['passage']}]
    q['expected_answer'] = q['required_facts'][0]['fact']
    w = witnesses['next50-026']; text = Path(w['path']).read_bytes().decode('utf-8-sig')
    title = 'CÁC TRƯỜNG HỢP PHẢI KHẢO SÁT ĐƯỜNG BỘ'
    a, b = match_span(text, title)
    q['source_context_witnesses'] = [w, dict(path=w['path'], source_sha256=w['source_sha256'], char_start=a, char_end=b, quote=text[a:b], quote_sha256=sha_bytes(text[a:b].encode()))]
    q['positive_passage'] = title+'\n'+(q['candidates'][0].get('candidate_passage_visible') or q['candidates'][0]['passage'])
    q['canonical_family'] = u['family']; q['source_locator'] = dict(appendix='06', clause='1', point='a', article=None)
    q['prior_record_sha256'] = digest(qmap['next50-026'])
    q['train_admitted'] = False; q['semantic_repair_pending_independent_review'] = True
    for i, c in enumerate(q['candidates']):
        c['query'] = q['query']; c['train_admitted'] = False
        for key in ('pair_tokens', 'fact_revision_sha256', 'facts_supported', 'fact_strings',
                    'supported_fact_indexes', 'per_fact_reasons', 'reason', 'review_provenance',
                    'verified', 'verified_negative', 'passage_sha256'):
            c.pop(key, None)
        c['review_status'] = 'PENDING_INDEPENDENT_REVIEW_FOR_CORRECTED_QUESTION'
        if i == 0:
            c.update(canonical_family=u['family'], passage=q['positive_passage'], candidate_passage_visible=q['positive_passage'], article_path=q['source_locator'])
            c['chunk_id'] = 'source-bound::'+u['unit_id']
    for key in ('positive_pair_tokens','fact_revision_sha256','fact_id','positive','source_locator_kind'):
        q.pop(key, None)
    q['source_md'] = w['path']; q['source_sha256'] = w['source_sha256']
    q['source_char_start'] = w['char_start']; q['source_char_end'] = w['char_end']
    q['runtime_family'] = u['family']; q['unit_id'] = u['unit_id']
    q['split'] = 'quarantine'; q['admission_revision'] = 'unadmitted-source-bound-appendix-repair'
    summary = dict(gate='SOURCE_BOUND_REBINDING_PENDING_INDEPENDENT_REVIEW', resolved_legacy_appendix_families=2,
        corrected_survey_question=1, new_admissions=0, split_changed=False, model_training_authorized=False,
        provider_calls=0, original_training_preserved=True)
    return {'family-rebindings.jsonl':rows, 'corrected-question.jsonl':[q], 'summary.json':summary}


def main():
    result = build()
    pins = [Path(r['source_witness']['path']) for r in result['family-rebindings.jsonl']]
    write_stage(OUT, result, schema='train432-appendix-rebinding-v1', inputs=[Path(__file__),
        SOURCE/'train.jsonl', BUNDLE/'source-files.jsonl', BUNDLE/'answer-units.jsonl', LINEAGE,
        BASE/'03-components/components.jsonl', BASE/'04-split/component-split.jsonl', *pins], passed=False)


if __name__ == '__main__': main()
