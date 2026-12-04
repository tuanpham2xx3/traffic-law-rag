"""Prospective fixed Top10 protection + ranked union + typed provenance slots.

No query rewrite, labels, source text changes or assertion of applicability.
Date slots are included IN the total20 budget, never hidden extra retrieval hits.
"""
from traffic_rag.runtime.validity_provenance_links_v2 import resolve_date_provenance_v2
from traffic_rag.runtime.full_channel_union import _reject_labels


def _ids(rows, corpus, cap):
    if not isinstance(rows, list) or len(rows) > cap:
        raise ValueError('rank_inventory_budget')
    ids = []
    for row in rows:
        _reject_labels(row)
        cid = row.get('chunk_id') if isinstance(row, dict) else None
        if not isinstance(cid, str) or cid not in corpus or cid in ids:
            raise ValueError('rank_unknown_or_duplicate_source')
        ids.append(cid)
    return ids


def select_packet(baseline_ranked, union_ranked, corpus, *, include_date_provenance):
    if type(include_date_provenance) is not bool:
        raise ValueError('explicit_provenance_policy_required')
    baseline = _ids(baseline_ranked, corpus, 20)
    union = _ids(union_ranked, corpus, 100)
    if not set(baseline).issubset(union):
        raise ValueError('baseline_source_lost_from_full_union')
    protected = baseline[:10]
    auxiliary, links, blocked = [], [], []
    if include_date_provenance:
        for seed_id in protected:
            try:
                candidates = resolve_date_provenance_v2(corpus[seed_id], corpus)
            except ValueError as exc:
                blocked.append({'seed_id': seed_id, 'reason': str(exc)})
                continue
            for link in candidates:
                cid = link['source_id']
                if cid not in protected and cid not in auxiliary and len(auxiliary) < 2:
                    auxiliary.append(cid)
                    links.append(link)
    selected = list(protected)
    for cid in union:
        if len(selected) >= 20 - len(auxiliary):
            break
        if cid not in selected and cid not in auxiliary:
            selected.append(cid)
    selected.extend(auxiliary)
    roles = {cid: ('general_date_provenance_only' if cid in auxiliary else 'ranked_substantive_candidate') for cid in selected}
    return {'final_ids': selected, 'protected_prefix': protected, 'auxiliary_ids': auxiliary,
            'source_roles': roles, 'date_provenance_links': links, 'blocked_date_edges': blocked,
            'policy': 'protected10_union_rank_then_date2' if include_date_provenance else 'protected10_union_rank',
            'total_final_cap': 20, 'date_sources_included_in_cap': True,
            'auxiliary_sources_are_scored_semantic_hits': False,
            'semantic_necessity_verified': False, 'applicability_verified': False,
            'source_text_mutated': False}
