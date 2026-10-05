# Independent alignment gate

Status: `blocked`

The 24-case calibration candidate is frozen and passed the 9Router review, but
its provenance is still AI-generated and AI-reviewed by the same provider
pipeline. That is useful for shadow testing, not independent adjudication.

The held-out gate therefore remains closed. Running the same Gemini/9Router
pipeline again would create another AI-only label set, not an independent
alignment. No promotion, serving override, or formal accuracy claim is allowed
until an independent reviewer (human legal expert or a separately controlled
review process with documented provenance) labels the calibration/held-out
cases and the alignment manifest records matched, missed, duplicate, invented,
and unknown items.

Current safe decision: `shadow_only`.
