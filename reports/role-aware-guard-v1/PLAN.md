# Role-aware numeric guard v1 — before/after experiment

Implement a narrow deterministic correction for year tokens in a cited law's
full title. Require law-kind document ID, matching ID year/official symbol year,
and full title (split-document suffix removed). Only mask the exact year span
in the labelled reference, not other equal-valued numbers. Keep all existing
citation, claim coverage, polarity and substantive quantity rejection issues.
Do not whitelist query dates or let a positive model vote bypass the guard.

Existing dirty legacy modules and frozen reports are untouched. New helper is
opt-in for local comparison; serving integration/deploy is not implied. Frozen90
answers/citations remain identical. Record original report parity before scoring.
Test positive reference plus negative mismatched metadata/year/name, missing or
outside citation, year reused as invented fine, dates, polarity, and untouched
claim rejection. No provider calls required; no benchmark fact/citation gain
claimed from a guard-only correction.

Next roles (query dates, honest evidence limitation, incomplete multi-claim
answers) need explicit contracts and controls, not blanket numeric exemptions.
