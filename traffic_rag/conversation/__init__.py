"""RF12 conversation-context safety helpers."""

from .context_fingerprint import build_context_fingerprint, build_context_fingerprint_from_messages
from .context_guard import ContextGuardResult, guard_context_answer, guard_direct_intake_placement
from .context_resolver import resolve_followup
from .existing_history_adapter import build_conversation_state
from .schema import ConversationState, ConversationTurn, FollowupResolution, LegalContextSeed

__all__ = [
    "ContextGuardResult",
    "ConversationState",
    "ConversationTurn",
    "FollowupResolution",
    "LegalContextSeed",
    "build_context_fingerprint",
    "build_context_fingerprint_from_messages",
    "build_conversation_state",
    "guard_context_answer",
    "guard_direct_intake_placement",
    "resolve_followup",
]
