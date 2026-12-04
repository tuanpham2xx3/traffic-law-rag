# Current label/token/split preparedness

This is a read-only preparation checkpoint, not TRAIN admission.

## Verified output

- `question-pool-semantic-stage-v1`: controller accepts SOURCE_REBIND and
  SEMANTIC_REVIEW for original revisions; next gate LABEL_TOKEN_SPLIT. All661
  accounted:404 Gold reservations,22 source quarantines,57 semantic scope
  quarantines,178 supported originals pending final label/split disposition.
- The root-reviewed duplicate relation s500_0016/s500_0226 affects two protected
  source rows. Both retain Gold reservation; duplicate relation is kept separately.
- `question-pool-label-gate-v1`:22 supported new originals have two distinct
  independently reviewed negatives. One actual partial was excluded from negatives
  only and replaced; no historical raw verdict was silently changed.
- Historical309 negative reviews remain valid provenance, not automatic new
  protocol certification.115 unchanged supported existing TRAIN questions have266
  historical pairs needing current fact-revision rejudge.17 existing TRAIN
  questions require new approved positive revisions and use the repair workqueue.
- `question-pool-repair-negative-jobs-v1`:57 root-approved repairs ×2 unlabeled
  contrasts =114 current fact-bound jobs. No past negative verdict transfers across
  changed question/facts or source assembly. New census revision is still required.
- `question-pool-historical-negative-jobs-v1`:266 existing exact payloads only,
  no new mining. They carry current facts, runtime384, canonical source/group,
  historical proof and positive packet hash. All266 query captures complete and
  pair lengths<=384; candidate sources explicitly TRAIN/nonprotected.

Total remaining compact Gemini negative workqueue:380 pairs, not423. The43 old
pairs attached to17 changed positives are excluded from the unchanged queue; the
44 already independently reviewed pairs for22 new originals are not repeated.

## Verification

`py -m pytest --confcutdir=tests tests/test_question_pool_semantic_stage.py
tests/test_question_pool_label_gate.py tests/test_question_pool_campaign.py
tests/test_question_pool_source_stage.py -q` →38 PASS.

Read-only manifest verification of all four output folders has no issues.
Controller re-evaluation matches the stored semantic-stage status exactly.

## Next gate

Gemini reviews380 pairs against exact current fact strings with zero-support,
partial/full/uncertain kept distinct. Failed or partial candidates need replacement
or explicit label quarantine. Then freeze a new fact/source/census edition, apply
the authoritative split adapter and independently verify all gates before any
TRAIN admission. Gold/heldout protection stays unchanged. Coverage and independent
validation/test/baseline remain separate requirements, not inferred from these
prepared job counts.
