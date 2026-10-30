"""Block standard archive launches without rewriting hash-pinned source files.

This is an accidental-execution guard, not a Python sandbox. Imports remain
available for offline verifiers and current route transport helpers.
"""
from pathlib import Path
import sys


ARCHIVED_PROVIDER_MODULES = frozenset(
    "tools.data.question_pool_" + suffix for suffix in (
        "coverage_controls", "coverage_controls_sonnet", "coverage_execution",
        "coverage_execution_v2", "coverage_execution_v3", "coverage_execution_v3_1",
        "coverage_execution_v3_2", "coverage_execution_v3_3", "coverage_execution_v3_4",
        "exact_quote_recovery", "historical_negative_deficit_v2", "historical_resume",
        "gemini_repair_worker", "pilot_corrections", "proposition_pilot",
        "proposition_pilot_v2", "negative_review", "repair_negative_review",
        "semantic_review", "semantic_recover",
    )
)


def reject_archived_entrypoint():
    """Reject -m and file launches before their project imports execute."""
    target = None
    # During Python's initial package discovery for -m, argv[0] is still '-m'.
    # Requiring that value avoids treating a script's ordinary '-m' argument
    # as a Python interpreter option. orig_argv retains -X/-W options as well.
    original = getattr(sys, "orig_argv", ())
    if sys.argv and sys.argv[0] == "-m" and "-m" in original:
        position = original.index("-m")
        if position + 1 < len(original):
            target = original[position + 1]
    if target not in ARCHIVED_PROVIDER_MODULES:
        data_dir = Path(__file__).resolve().parent
        main = sys.modules.get("__main__")
        candidates = [getattr(main, "__file__", None)]
        if sys.argv:
            candidates.append(sys.argv[0])
        for candidate in candidates:
            if not candidate or candidate.startswith("-"):
                continue
            path = Path(candidate).resolve()
            module = "tools.data." + path.stem
            if path.parent == data_dir and path.suffix == ".py" and module in ARCHIVED_PROVIDER_MODULES:
                target = module
                break
    if target in ARCHIVED_PROVIDER_MODULES:
        raise SystemExit(
            "archived_question_pool_cli_disabled: " + target
            + "; use python -m tools.data.question_pool_worker_route; "
            "archived sources remain importable for read-only verification"
        )
