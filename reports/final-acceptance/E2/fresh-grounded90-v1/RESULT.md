# Fresh90 raw-retrieval grounded component experiment

Decision: **NOT ELIGIBLE for release acceptance**. This is not a live full-flow
benchmark or a matched causal comparison against v83/v89. Live intake, planner,
context, cache and reviewed deterministic routes are not exercised here.

All90 original development questions generated valid drafts using actual live
retriever Top20 sources. No Gold facts/targets were supplied to generation.
One independent whole-draft support review per case, no retries or repairs.

| Measure | Result |
| --- | ---: |
| Planned cases / valid drafts |90/90|
| Strict support reviews valid |84/90|
| Model-supported advisory |83/90|
| Offline original hard verifier pass |39/90|
| Required-fact recall, original Gold heuristic,87 answerable |81.51%|
| Stable legal-unit citation recall / precision |88.89% /75.30%|
| Exact chunk-ID citation recall / precision |22.22% /18.84%|
| Model disposition answer / partial / unsupported source |82 /4 /4|
| Answerable cases with refusal disposition |4|
| Expected refusal disposition matches |0/3|
| Independent full90 completeness measured |NO|

Fact/citation thresholds are not met. The generic source-conditioned generator
also failed the three expected refusal labels: domain interpretation must remain
separate from legal evidence generation. Model support83/90 is not legal accuracy
and does not authorize overriding the39/90 hard-verifier outcome. A partial draft
is not automatically a complete answer. Six invalid support contracts remain
failures, not successes or removed denominator rows.

Transport wrapper timed out/failed after the worker had completed all90 reviews.
Read-only download recovered the existing output, preserving prompt identities;
no provider job was rerun. See transport-recovery-v1.json. All original raw calls,
drafts, sources, ranks, failed contracts and hashes are retained.

The complete iteration consumed495 provider attempts out of500, including15 E1,
300 prior E2 controls/regression,90 generation and90 source review. Five slots
remain deliberately unused. Usage accounting: ../usage-checkpoint-v2.json. No
money/quota% or end-to-end latency inference from single-call usage/timing.

Next work must diagnose source-pool misses/identity alignment, semantic support
contract errors and hard-verifier disagreements, then integrate bounded intent,
support and independent completeness in a separately frozen experiment. Do not
change Gold targets, lower thresholds, replace live with this raw generator or
claim the original production flow has been causally shown worse.
