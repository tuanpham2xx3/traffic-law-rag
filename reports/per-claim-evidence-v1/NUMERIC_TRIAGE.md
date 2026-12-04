# Numeric guard triage — observations, not guard exemptions

Nine unchanged90 cases have legal_candidate_number_unsupported. Replaying raw
numeric-set differences identifies the following candidates for role-aware audit.
This raw difference is before the current labelled symbol/article stripping, so
it is NOT an exact replacement for the serving verifier's internal number set.

| Case | Raw difference | Role needing inspection |
|---|---|---|
| gqv2_rag_law_duongbo_road_components |2024|Year embedded in law name|
| gqv2_rag_unanswerable_toll_fee_2026 |2026|User-requested year restated in an evidence limitation|
| gqv2_val_tt79_old_registration_forms_until_2025 |2024|Year embedded in law name|
| gqv2_val_driver_license_expired_not_effective |2024|Year embedded in law name|
| gqv2_new_dev_003_old_license_continues |2024|Year embedded in law name|
| gqv2_val_034_old_b1_transition_exchange |2024|Year embedded in law name|
| gqv2_val_039_effective_dates_law_exception |2024,88|Law-name year and article locator|
| gqv2_val_044_tt47_replacement_date |20,47|User reference date and abbreviated official symbol|
| gqv2_val_046_delayed_traffic_rule |2024,6|Law-name year and user reference month|

These are not invented fine amounts in the visible drafts, but this does not
prove all corresponding answers correct. Temporal inference can still be wrong,
source scope can be missing and other guard issues can overlap. Query values
must not become evidence of legal applicability. A declaration of insufficient
evidence must not be treated as a substantive numerical assertion automatically.

Any future mechanical fix should classify exact spans against pinned document
title/symbol/location metadata, while preserving unrelated equal-valued fines,
thresholds and dates elsewhere in the SAME answer. Never whitelist a numeric
value globally or strip every year. Add controls where the document year is
also reused as an invented fine, and where an echoed reference date becomes an
unsupported effective-date claim. Keep the original verifier and90 scores.

No serving guard changes were made by this audit.
