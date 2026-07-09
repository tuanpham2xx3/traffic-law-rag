# RF12.0 Conversation Context Gate

Decision: `rf12_0_context_ready_limited`

Checks:
- same_conversation_followup_resolves: True
- smalltalk_skips_resolver: True
- cross_conversation_needs_clarification: True
- legal_followup_not_required_blocked: True
- context_guard_passes_verified_chunk_answer: True
- cache_fingerprint_changes_by_context: True
- cache_hook_detected: True
- artifacts_are_plaintext_safe: True

Limited reasons:
- production_like_persistent_history_not_exercised
