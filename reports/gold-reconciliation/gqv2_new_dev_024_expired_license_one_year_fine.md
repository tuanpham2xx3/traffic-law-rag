# Gold reconciliation: `gqv2_new_dev_024_expired_license_one_year_fine`

Status: **MISMATCH CONFIRMED; controlled stop on renaming**

## Evidence

The draft intake record uses the expired-license intent and question:

- `evals/gold/intake/dev-new-drafts.yaml` (`gqv2_new_dev_024...`): `intent_id: car_license_expired_one_year_or_more_fine`; question asks about a driver's licence expired for at least one year; expected chunk `ND-168-2024::dieu_18::khoan_8::diem_a::0406`.
- The same record expects **8,000,000–10,000,000 VND**, which is the clause-8 amount shown by the corpus preview for `ND-168-2024::dieu_18::khoan_8::*`.

The approved/current Gold record has a different question and intent:

- `evals/gold/human-approval-workbook.final.csv:68` asks about a car exceeding the speed limit by 10–20 km/h, with answer **4,000,000–6,000,000 VND** and chunk `ND-168-2024::dieu_6::khoan_5::diem_dd::0095`.
- `evals/gold/reviews/new-dev-validation-corrections.yaml` records the same speed-limit question, intent `car_speeding_10_to_20_kmh_penalty`, answer, and citation.
- `evals/gold/reviews/corrections-rereview-a3.yaml` explicitly records `reason_code: stale_case_id`: the physical ID still says `expired_license_one_year_fine` while the intent/question changed to car speeding.

Therefore the mismatch is in the **case identifier lineage**, not the approved answer/source pair: the current Gold payload is internally consistent for the speeding question, while its ID is stale relative to that payload.

## Safe disposition

Do not rename the ID in this pass. The identifier is referenced by intake, approval workbooks, review logs, historical contamination fixtures, reports, and runtime/evaluation artifacts. A blind rename would create broken joins and alter historical evidence. Preserve the current Gold payload and register an alias migration (`gqv2_new_dev_024_expired_license_one_year_fine` → a new speed-limit case ID) in a dedicated migration change after all consumers are enumerated and regenerated.

## Reproduction commands

```powershell
rg -n "gqv2_new_dev_024_expired_license_one_year_fine" evals/gold reports tmp
Get-Content evals/gold/intake/dev-new-drafts.yaml | Select-Object -Skip 463 -First 18
Get-Content evals/gold/human-approval-workbook.final.csv | Select-Object -Skip 67 -First 1
```
