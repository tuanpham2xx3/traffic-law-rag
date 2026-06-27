# R2 runtime integration smoke decision

Decision: `runtime_contract_pass`

- Default/rollback: `bm25_safe_router`
- Candidate flag: `routed_intent_rerank`
- Runtime default is not changed by this smoke artifact; deployer must set `RETRIEVER_VARIANT` explicitly.

## Checks

- `rollback_variant_available`: `True`
- `candidate_variant_available`: `True`
- `candidate_returns_chunks`: `True`
- `rollback_returns_chunks`: `True`
- `observability_has_request_id`: `True`
- `observability_has_latency`: `True`
- `observability_has_config_version`: `True`
- `observability_has_retrieved_ids`: `True`
- `raw_query_not_logged_in_run_payload`: `True`
- `no_runtime_error`: `True`

## Smoke retrieved chunks

- `bm25_safe_router`: `LAW-TTATGTDB-2024::dieu_21::khoan_2::0214, LAW-TTATGTDB-2024::dieu_14::khoan_5::0155, ND-168-2024::dieu_6::khoan_1::diem_dd::0065, ND-168-2024::dieu_7::khoan_3::diem_h::0134, LAW-TTATGTDB-2024::dieu_20::khoan_1::0205`
- `routed_intent_rerank`: `LAW-TTATGTDB-2024::dieu_21::khoan_2::0214, LAW-TTATGTDB-2024::dieu_14::khoan_5::0155, ND-168-2024::dieu_6::khoan_1::diem_dd::0065, ND-168-2024::dieu_7::khoan_3::diem_h::0134, LAW-TTATGTDB-2024::dieu_20::khoan_1::0205`
