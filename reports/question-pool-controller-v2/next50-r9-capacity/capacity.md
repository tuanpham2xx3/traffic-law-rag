# Post-r8 next-50 capacity audit

- Decision: `STOP_NOT_MET_FOR_50_NO_ADDITIONAL_CURRENT_SPLIT_SOURCE`.
- Current controller: `current-merged160-r8`; authoritative verifier: **PASS**, 158 TRAIN / 160 lifecycle / 815 pairs.
- R8 added 10 TRAIN questions. The exact current-group review queue had 10 source units; 10 are already used and 0 remain.
- Remaining source-authored draft IDs after accounting for r7 and r8: 34; canonical documents represented: ND-166-2024.
- R8 used the full per-wave cap for ND-166 (5/5). The remaining draft pool is concentrated in that document, so it cannot be used to fill this wave without violating the frozen part cap.
- Relation expansion remains blocked: 0/4769 exact current split witnesses, 11/15 scoped obligations blocked, 0 admissions.
- No questions were authored or admitted in this audit. Provider calls: 0. Gold/test question text remained unopened.

## Gate and next action

Do not promote structural candidates or historical drafts. Resolve the remaining relation/source obligations from pinned sources, rebuild the relation/protected-scope revision, reconcile Gold/validation/test components, issue exact source-level split witnesses, and then author the next balanced wave. Keep the existing 5/8/2 caps.

All input hashes and exact counts are in `capacity.json`.
