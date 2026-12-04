# Offline unused-citation proposal — no extra inference

After freezing first-pass and two-case bounded JSON recovery, investigate one
uniform label-free policy; no per-question Gold target or expected IDs.
Only consider drafts with actual hard-verifier pass, valid positive source-support
review and valid complete_advisory obligation review. Keep the UNION of every
source ID bound by both reviewers. Unknown IDs or missing proof cause no change.

Preserve every answered/partial legal unit with at least one existing exact
source binding. Revalidate the complete typed units against original K sources,
require answer text byte-identical, and rerun the unchanged hard verifier. If
it rejects, retain the old citation array. Never modify response text, source
body, Gold, model votes or an existing failure result. Technical errors stay zero.

This only investigates citation annotation minimality, not legal accuracy.
Reviewer omissions or shared-model correlation can still miss bridging sources;
keep raw before/after arrays, unchanged guard outcomes and full inspected90 scores.
NOT production, NOT deploy approval, no repeated search if this policy fails.
