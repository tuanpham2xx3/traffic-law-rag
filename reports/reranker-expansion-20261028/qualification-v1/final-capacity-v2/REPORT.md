Three-revision finite capacity audit

{
  "gate": "STOP_NOT_MET_CURRENT_POOL_CAPACITY",
  "baseline_queries": 299,
  "target": 550,
  "raw_atoms": 387,
  "deeper_atoms": 12,
  "prior_attempted_queries": 465,
  "qualified_new_atoms": 101,
  "exact_unique_admissible_atoms": 100,
  "priority_slots": 56,
  "pilot_veto": 4,
  "old_priority_nonveto_slots": 52,
  "new_union_backlog": 16,
  "protocol_fixed_backlog_candidate_upper": 367,
  "relaxed_one_intent_per_qualified_atom_upper": 400,
  "more_atoms_possible_sources": 49,
  "deeper_more_atoms_possible_sources": 1,
  "source_cap": 3,
  "family_cap": 8,
  "api_calls": 0,
  "train_admitted": 0,
  "limits": [
    "Finite bounded extraction, not corpus exhaustion; candidates are not accepted questions.",
    "Exact normalized fact/quote dedup is not exhaustive semantic novelty review.",
    "Generated questions still require scope, actual pair384, negative and independent evaluation gates."
  ],
  "next_locked_action": "No train/deploy; complete semantic generation gates or version further source/context/extraction work."
}