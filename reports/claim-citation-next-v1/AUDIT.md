# Remaining failures — source-grounded audit

2026-10-05. Independent read-only agent audit plus deterministic recomputation.
21 missing-claim issue occurrences occur in 18 cases. There are 21 total rejected
answers after the previous numeric patch; these are different denominators.

## Findings

| Case / group | Mechanism observed | Next correction, not an automatic approval |
|---|---|---|
| registration_recall_procedure | TT79 d26 k2 a has .9167 overlap and all phrases; fails only required polarity | Query “phải làm gì” is a request, not proof that the source must contain “phải” |
| car_restore_points | TT65 d6 k5 b has .9167 overlap and all phrases; fails only required polarity | Recognize conditional eligibility, while preserving actual class/threshold/exception checks |
| motorbike_restore_points | Threshold leaf lacks “phục hồi điểm”; restoration leaf lacks the query score | Linked evidence with class-specific scope; never concatenate the whole article blindly |
| unanswerable_toll_fee_2026 | No cited source; limitation is evaluated as a full legal factual answer | Evidence-gap policy; no assertion that the law or fee does not exist |
| unanswerable_foreign_license_conversion | Source supports eligibility but not complete procedure | Partial answer plus explicit evidence gap, not invented procedural steps |
| tt79_effective_from_2025 | Effective-date leaf lacks query topic phrase “đăng ký” | Document identity/topic role, not force irrelevant citation into the answer |
| mh_license_points_restore_motorbike (2 claims) | Topic phrase distributed; child question lacks inherited context | Typed linked evidence and contextual comparison scope |
| mh_license_points_restore_car | Topic phrase absent from threshold leaves | Joint support preserving C1/C, score and fatal-question conditions |
| tt79_repeals_tt28_article2 | Body explicitly references target Điều2 TT28; source itself is Điều38 | Exact body-bound target/document role resolver |
| old_a1_exchange | Child “bị giới hạn ra sao” has weak terms without parent context | Inherit stated class/transition context, not arbitrary unrelated limits |
| old_road_law_expiry | “có ngoại lệ không” has zero overlap with “trừ trường hợp” | Exception facet + parent context, not lower overlap globally |
| first_inspection_exemption | Elliptical exclusion child lacks parent context | Bind exclusion to vehicle/first-inspection context |
| existing_expressway_transition (2 claims) | Body references target d45k1/d47k2; source is d86k2 | Exact referred-target resolution; separately verify transition conclusion |
| roads_repeal_exception | TT47 d35 explicitly references external TT42 Điều2 | Exact external symbol + locator scope |
| alcohol_car_penalty_levels | Prohibited scope is in pinned article heading; leaf describes the act | Heading scope is context, never counterfeit body quote; verify prohibition separately |
| effective_dates_law_exception | Source d88k2 references target d10k3 | Exact target role; keep date and exception verification |
| delayed_traffic_rule | Target d10k3 vs source d88; query date also triggers numeric issue | Reference role plus separate temporal reasoning, not treating user date as evidence |
| old_training_transition (2 claims) | Query “phải học lại ... hay ...” sets required polarity; short transition child loses context | Open question modality + shared context, without converting a condition into an obligation |

## Why admission overlap is not evidence quality

Deterministic diagnostic buckets: 12 occurrences have a lexically covering
admitted-but-not-cited chunk; 1 is covered only by an unscoped cited-source union;
8 still fail with that union. Some admitted “covering” chunks are unrelated. This
does NOT justify adding them as citations or calling them missing correct sources.

The unscoped union experiment is rejected as a serving fix. It would merge
actors/classes/exceptions and cannot establish legal entailment.

## Current implementation boundary

- `referred_location_probe.py`: 6 existing failed claims have exact target matches
  and hypothetical coverage if the target role is recognized. This probe never
  overrides the guard, including when a target appears in a negative statement.
- `bounded_response_policy.py`: candidate policy accepts legal units only with a
  caller-provided HARD-verifier decision bound to query and unit/source hashes.
  Model-advisory decisions cannot authorize output. Hashes establish identity,
  not truth. This policy itself does not perform semantic/legal verification.
- Missing-source and conversational messages are server-owned templates; arbitrary
  model prose labelled “limitation” or “conversational” is not rendered.
- `end_session=False` is an integration instruction, not a test of actual memory.
- No serving integration, rollout or increase of the 69/90 guard baseline yet.

## Required before promotion

Build the source-bound semantic/numeric/condition checks needed for these roles,
then test genuinely new locked natural-language and multi-turn questions. The
60 locator controls are correlated development variants, NOT a 60-question Gold
benchmark. Live release version must be rechecked before patching it; never
deploy the older local runtime tree over the actual current release.
