# G/H preflight STOP — fixed channel union cannot meet the frozen Recall gate

The candidate G/H protocol is planned, NOT executed. This independent read-only
audit used the previous dense experiment's frozen full lexical50 and dense50
lists. It performed no new retrieval, reranking, encoding, provider call or
serving mutation. Original raw artifacts and candidate protocol are unchanged.

## Upper bound, conditional on the existing pending Gold edition

Every G/H selected pool, and every subsequent Top20 result, must be a subset of
the two fixed channels' union: G only fuses those channels; H protects40 lexical
and selects10 dense-only candidates, with no structural expansion or new lookup.

For each of87 answerable cases, count every required canonical legal unit found
ANYWHERE in the full union as available. This is optimistic: it ignores pool50
selection losses, final20 capacity, reranker mistakes and evidence completeness.
Thus the mean availability is an upper bound on either candidate's canonical
Recall20, not a measured G/H retrieval score or an oracle-selected ranking.

Independent result: `(85 + 0 + 0.5) / 87 = 98.27586206896551%`.
The unchanged frozen gate is99%. Therefore neither G nor H can meet that gate
using these inputs, even with a perfect downstream ranking. Stop before spending
reranker inference or presenting another inevitably failing acceptance run.

All90 queries' full channels were verified: each list has50 unique, corpus-present
exact IDs; questions match the pinned90-case edition. All87 evaluated rows and
their expected units, ordered-list hashes, union counts, missing units and recall
upper bounds are preserved in `verification.json`. The optimistic all-hit bound
is85/87 =97.70114942528736%; this does not rescue the separate Recall gate.

| Case | Required units absent from both channels | Case upper bound |
| --- | --- | ---: |
| `gqv2_mh_online_new_vehicle_registration_conditions` | `LAW-TTATGTDB-2024::dieu_39::khoan_1::diem_a`, `diem_b`, `diem_c` | 0/3 |
| `gqv2_val_047_old_training_transition` | `LAW-TTATGTDB-2024::dieu_88::khoan_1` | 1/2 |

Gold was used ONLY by this post-retrieval evaluation-bound audit. No target ID,
answer, required fact or metric entered a user query, channel, selected pool or
system routing. Canonical normalization is the same pinned evaluation helper;
it is not proof that all text within a legal unit provides the required evidence.
The Gold/corpus edition remains pending; the impossibility statement is conditional
on these labels. Review any questionable label independently with original source
evidence, not as threshold-driven editing to manufacture a pass.

## Next genuine direction: evaluate passage representation, not weights alone

The completed original-format cache reported3,377/5,613 passages exceeding the
encoder's512-token limit. The current formatter prepends metadata and includes
raw text plus a diacritic-folded duplicate. The body is complete in admitted
source records, but the embedded representation can omit its tail. This measured
representation limitation merits a separately frozen body-first experiment:
compact identity metadata, prioritize original legal body, and avoid duplicating
the entire body merely for normalization. Do not change the corpus's authoritative
text or source/page provenance.

Before encoding, freeze a NEW formatter/cache manifest, inspect tokenizer counts
and document exactly which source tokens survive. Compare the representation on
the same questions and independent label audit, then recompute full-channel
availability before any fusion/reranker acceptance benchmark. If long provisions
still require windowing, treat that as an explicit separately designed source-
mapping policy, not silently relabelled old vectors. No formatter or new cache is
implemented by this audit.

Truncation is a plausible general risk, NOT a demonstrated cause of these four
absent target units. Encoder behaviour, query representation, source granularity
and annotation alignment remain competing explanations. Body-first formatting
does not guarantee an improvement; weight tuning alone cannot overcome the
current fixed-union bound.

## Provenance and decision

`verification.json` pins prior result/source/verification/request, both matrices,
preencode/build manifests, current candidate protocol, corpus, both Gold splits
and the metric helper. Ordered channel/union list hashes are replayable against
the pinned prior sources; all87 rows are retained, not only the two misses.

Status: **stopped before execution**. Zero new model/provider/retrieval calls.
No G/H quality or latency measured; no promotion, fresh human approval, live
resource acceptance or legal-validity claim. Prior dense full-source validation
and failed E/F results remain intact.
