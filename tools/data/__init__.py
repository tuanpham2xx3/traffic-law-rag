"""Data tooling; archived provider CLIs are retained for read-only imports."""
from ._question_pool_cli_guard import reject_archived_entrypoint

reject_archived_entrypoint()
