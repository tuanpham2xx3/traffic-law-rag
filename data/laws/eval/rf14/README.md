# RF14 Evidence Directory

This directory contains only sanitised scanner summaries and red-team results.
Never store raw prompts, answers, decrypted chat messages, provider payloads,
cookies, authorization headers, secrets, or full tool reports here.

Required evidence is defined by `traffic_eval.gates.rf14_preproduction_security_gate`:

- `rf14.1/supply_chain_summary.json`
- `rf14.2/api_security_summary.json`
- `rf14.3/llm_rag_red_team_summary.json`
- `rf14.4/load_abuse_summary.json`
- `rf14.5/rollback_kill_switch_summary.json`

Each summary must have `decision` (`pass`, `passed`, or `clean`) and a
`hard_failures` array using RF14 identifiers. The decision gate writes results
to `rf14.6/` and blocks CI until all five summaries are present and clean.
