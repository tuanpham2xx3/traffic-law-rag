# RF15 sealed holdout review template

Status: draft; not runnable; not a legal approval.

## Rules

1. Author and legal reviewer must differ from authors/reviewers of the 300-case
   regression contract.
2. Freeze every query and oracle before first benchmark run. Do not tune RF15
   from this set before that run.
3. Each answer case needs a legal review reference, approved citation IDs,
   applicability and effective-date basis. Terminal cases need approved policy
   reason and required slots/next question.
4. Do not reuse a `template_family` or semantic scenario from the 300-case set.

## Required 100-case allocation

| Coverage | Count |
|---|---:|
| 15 reviewed evidence profiles, 3 independent formulations each | 45 |
| Multi-action: 9 fully applicable, 6 partial clarification | 15 |
| Ambiguous reviewed vehicle branch scenarios | 8 |
| Missing-slot clarification | 10 |
| Validity/historical/transition refusal | 10 |
| Unsupported subtype/role/profile | 8 |
| Reviewed not-applicable | 4 |
| **Total** | **100** |

## Per-row schema

```json
{
  "id": "hld_001",
  "query": "",
  "template_family": "",
  "split_group": "",
  "coverage_bucket": "",
  "expected_outcome": "answer|clarify|refuse|unsupported_scope|partial_clarify",
  "expected_completion": "complete|partial|clarify|refused",
  "expected_route": "",
  "expected_policy_reason": "",
  "expected_terminal_disposition": "",
  "required_action_occurrences": [],
  "expected_profile_ids": [],
  "expected_citation_ids": [],
  "expected_required_slots": [],
  "expected_applicability": "applicable|not_applicable|unsupported_scope",
  "as_of_date": null,
  "validity_basis": [],
  "legal_review_ref": null,
  "legal_reviewer": null,
  "independent_legal_reviewer": null,
  "oracle_visibility": "reviewer_only",
  "negative_retrieval_basis": [],
  "sealed_at": null
}
```

Promotion condition: all 100 rows are sealed, each `answer` has legal review
and validity basis where relevant, and a first-run report is saved without
changing RF15 from its result.
