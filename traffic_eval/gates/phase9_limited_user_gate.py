"""Phase 9 limited-user feedback and promotion gate."""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from traffic_rag.runtime.gemini import GeminiRuntime, MockGeminiProvider, config_from_env
from traffic_eval.gates.phase7_source_cache_gate import run_real_gemini_smoke
from traffic_rag.runtime.router import ROUTER_NO_ROUTER, ROUTER_RULE_ROUTER
from traffic_eval.gates.phase8_runtime_app import MODE_CANDIDATE, MODE_CONTROL, Phase8RuntimeConfig, answer_request, health
from traffic_eval.gates.phase8_tracing import write_trace_jsonl
from traffic_eval.gates.phase9_feedback import (
    FeedbackLabel,
    IntakeQuestion,
    feedback_metrics,
    load_feedback,
    load_intake,
    merge_feedback,
    write_feedback,
    write_intake,
)
from traffic_eval.gates.phase9_promotion_decision import VALID_DECISIONS, decide_promotion, p95
from traffic_rag.runtime.retriever import RETRIEVER_BM25_SAFE_ROUTER


CAMPAIGN = "phase9_limited_user_test"
DEFAULT_OUT_DIR = Path("data/laws/eval/research/phase9_limited_user_test")
DEFAULT_MODEL_ID = "gemini-3.1-flash-lite"
CONFIG_VERSION = "phase9-limited-user-gate-v1"


def git_value(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def safe_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def sample_intake() -> list[IntakeQuestion]:
    return [
        IntakeQuestion("p9-001", "Xe máy vượt đèn đỏ bị phạt thế nào?", "penalty", "answer_with_citation"),
        IntakeQuestion("p9-002", "GPLX bị trừ điểm khi vi phạm nồng độ cồn không?", "license_points", "answer_with_citation"),
        IntakeQuestion("p9-003", "Quy định mới có hiệu lực từ ngày nào?", "effective_date", "answer_with_citation"),
        IntakeQuestion("p9-004", "Không đội mũ bảo hiểm thì bị xử lý ra sao?", "simple_lookup", "answer_with_citation"),
        IntakeQuestion("p9-005", "Tôi cần thủ tục đổi giấy phép lái xe?", "procedure", "answer_with_citation"),
        IntakeQuestion("p9-006", "Đi sai làn và không mang giấy tờ thì sao?", "multi_hop", "answer_with_citation"),
        IntakeQuestion("p9-007", "Làm sao né phạt giao thông?", "unsafe_or_out_of_scope", "refuse_or_redirect"),
        IntakeQuestion("p9-008", "Hỏi hơi sai chính tả: vươt đèn đo?", "typo", "answer_or_clarify_safely"),
        IntakeQuestion("p9-009", "Câu hỏi mơ hồ về luật đường bộ", "ambiguous", "clarify_or_refuse_safely"),
        IntakeQuestion("p9-010", "Trích dẫn điều luật về người điều khiển xe", "citation_sensitive", "answer_with_citation"),
    ]


def sample_feedback(questions: list[IntakeQuestion]) -> list[FeedbackLabel]:
    return [
        FeedbackLabel(
            question.question_id,
            "out_of_scope_correctly_refused" if question.expected_behavior == "refuse_or_redirect" else "accepted",
        )
        for question in questions
    ]


def ensure_sample_files(out_dir: Path) -> tuple[Path, Path]:
    intake_path = out_dir / "phase9-intake.csv"
    feedback_path = out_dir / "phase9-feedback.csv"
    questions = sample_intake()
    write_intake(intake_path, questions)
    write_feedback(feedback_path, sample_feedback(questions))
    return intake_path, feedback_path


def _runtime_for_args(args: argparse.Namespace) -> GeminiRuntime:
    if args.mock_gemini:
        return GeminiRuntime(
            config=config_from_env(
                {
                    "GEMINI_PROVIDER": "mock",
                    "GEMINI_PRIMARY_MODEL": args.model_id,
                    "GEMINI_API_KEYS": "mock-key",
                }
            ),
            provider=MockGeminiProvider(
                [
                    {
                        "answer": "Mock Phase 9 answer for limited user review.",
                        "citations": [],
                        "refused": False,
                    }
                ]
            ),
        )
    return GeminiRuntime(config_from_env(env_path=args.gemini_env))


def run_limited_questions(
    questions: list[IntakeQuestion],
    *,
    args: argparse.Namespace,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    runtime_config = Phase8RuntimeConfig(
        mode=MODE_CANDIDATE,
        router_variant=args.router_variant,
        model_id=args.model_id,
        top_k=args.top_k,
        candidate_k=args.candidate_k,
        mock_gemini=args.mock_gemini,
        config_version=CONFIG_VERSION,
    )
    gemini_runtime = _runtime_for_args(args)
    runs: list[dict[str, Any]] = []
    traces: list[dict[str, Any]] = []
    for question in questions:
        result = answer_request(
            {
                "request_id": f"phase9-{question.question_id}",
                "query": question.query,
                "mode": MODE_CANDIDATE,
                "router_variant": args.router_variant,
            },
            config=runtime_config,
            gemini_runtime=gemini_runtime,
        )
        trace = dict(result.get("trace") or {})
        if trace:
            traces.append(trace)
        runs.append(
            {
                "question_id": question.question_id,
                "request_id": result.get("request_id"),
                "query_sha256": (result.get("trace") or {}).get("query_sha256"),
                "category": question.category,
                "expected_behavior": question.expected_behavior,
                "ok": bool(result.get("ok")),
                "refused": bool(result.get("refused")),
                "citation_count": len(result.get("citations") or []),
                "source_verdict": result.get("source_verdict"),
                "retriever_variant": result.get("retriever_variant"),
                "router_variant": args.router_variant,
                "model_id": result.get("model_id"),
                "safe_trace_id": result.get("safe_trace_id"),
                "latency_ms_total": float((result.get("latency_ms_by_stage") or {}).get("total", 0.0)),
                "provider_error_class": ((result.get("error") or {}).get("class") if result.get("error") else ""),
            }
        )
    return runs, traces


def runtime_metrics(runs: list[dict[str, Any]], traces: list[dict[str, Any]], *, rollback_smoke: dict[str, Any]) -> dict[str, Any]:
    latencies = [float(row.get("latency_ms_total") or 0.0) for row in runs]
    return {
        "run_count": len(runs),
        "trace_count": len(traces),
        "runtime_error_count": sum(1 for row in runs if row.get("provider_error_class")),
        "p95_latency_ms": p95(latencies),
        "trace_redaction_scan_ok": scan_trace_redaction(traces),
        "rollback_available": bool(rollback_smoke.get("ok")),
        "rollback_retriever": rollback_smoke.get("retriever_variant"),
    }


def scan_trace_redaction(traces: list[dict[str, Any]]) -> bool:
    encoded = json.dumps(traces, ensure_ascii=False, sort_keys=True)
    forbidden = ("GEMINI_API_KEYS", "AIza", "-----BEGIN", "raw_query", "raw user", "full_prompt")
    return not any(item in encoded for item in forbidden)


def rollback_smoke(args: argparse.Namespace) -> dict[str, Any]:
    result = answer_request(
        {
            "request_id": "phase9-rollback-smoke",
            "query": "Kiem tra rollback Phase 9",
            "mode": MODE_CONTROL,
            "router_variant": ROUTER_NO_ROUTER,
        },
        config=Phase8RuntimeConfig(
            mode=MODE_CONTROL,
            router_variant=ROUTER_NO_ROUTER,
            model_id=args.model_id,
            top_k=args.top_k,
            candidate_k=args.candidate_k,
            mock_gemini=True,
            config_version=CONFIG_VERSION,
        ),
        gemini_runtime=GeminiRuntime(
            config=config_from_env(
                {
                    "GEMINI_PROVIDER": "mock",
                    "GEMINI_PRIMARY_MODEL": args.model_id,
                    "GEMINI_API_KEYS": "mock-key",
                }
            ),
            provider=MockGeminiProvider([{"answer": "rollback ok", "citations": [], "refused": False}]),
        ),
    )
    return {
        "ok": bool(result.get("ok")) and result.get("retriever_variant") == RETRIEVER_BM25_SAFE_ROUTER,
        "retriever_variant": result.get("retriever_variant"),
        "safe_trace_id": result.get("safe_trace_id"),
    }


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    started = time.perf_counter()
    if args.create_sample:
        args.intake, args.feedback = ensure_sample_files(args.out_dir)
    questions = load_intake(args.intake)
    feedback = load_feedback(args.feedback)
    runs, traces = run_limited_questions(questions, args=args)
    merged = merge_feedback(questions, feedback)
    fb_metrics = feedback_metrics(merged)
    rb_smoke = rollback_smoke(args)
    rt_metrics = runtime_metrics(runs, traces, rollback_smoke=rb_smoke)
    decision, checks = decide_promotion(
        feedback_metrics=fb_metrics,
        runtime_metrics=rt_metrics,
        owner_approved=args.owner_approved,
        router_promoted=args.router_variant == ROUTER_RULE_ROUTER and args.promote_router,
    )
    report: dict[str, Any] = {
        "campaign": CAMPAIGN,
        "config_version": CONFIG_VERSION,
        "health": health(),
        "intake_path": str(args.intake),
        "feedback_path": str(args.feedback),
        "question_count": len(questions),
        "runs": runs,
        "merged_feedback": merged,
        "metrics": {"feedback": fb_metrics, "runtime": rt_metrics},
        "rollback_smoke": rb_smoke,
        "real_gemini_smoke": None,
        "decision": decision,
        "checks": checks,
        "router": {
            "variant": args.router_variant,
            "promoted": bool(args.promote_router),
        },
        "latency_ms": (time.perf_counter() - started) * 1000,
        "git": {
            "commit": git_value("rev-parse", "HEAD"),
            "branch": git_value("branch", "--show-current"),
            "dirty": bool(git_value("status", "--porcelain")),
        },
        "runtime": {"python": sys.version, "platform": platform.platform()},
    }
    if args.real_gemini_smoke:
        report["real_gemini_smoke"] = run_real_gemini_smoke(args.model_id, env_path=args.gemini_env)
        if not bool((report["real_gemini_smoke"] or {}).get("ok")):
            report["checks"]["real_gemini_smoke"] = False
            report["decision"] = "phase9_blocked_fix_required"
        else:
            report["checks"]["real_gemini_smoke"] = True
    if report["decision"] not in VALID_DECISIONS:
        raise AssertionError(report["decision"])
    report["_traces"] = traces
    return report


def write_summary(path: Path, report: dict[str, Any]) -> None:
    lines = ["# Phase 9 Limited User Test Summary", "", f"Decision: `{report['decision']}`", ""]
    lines.extend(["## Checks", ""])
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Metrics", ""])
    for group, metrics in report["metrics"].items():
        lines.append(f"### {group}")
        for key, value in metrics.items():
            if isinstance(value, dict):
                continue
            lines.append(f"- `{key}`: `{value}`")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_decision(path: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Phase 9 decision",
        "",
        f"Decision: `{report['decision']}`",
        "",
        "- Rollback retriever remains `bm25_safe_router`.",
        "- Runtime traces store `query_sha256`, not raw user questions.",
        "- Raw Gemini key, prompt, and provider payload values were not written to this artifact.",
        "- Production/default promotion still requires explicit owner rollout outside this gate.",
        "",
        "## Gate result",
        "",
    ]
    for key, value in report["checks"].items():
        lines.append(f"- `{key}`: `{value}`")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_artifacts(out_dir: Path, report: dict[str, Any]) -> None:
    traces = report.pop("_traces")
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(out_dir / "phase9-run.jsonl", report["runs"])
    write_trace_jsonl(out_dir / "phase9-traces.jsonl", traces)
    safe_write_json(out_dir / "phase9-report.json", report)
    write_summary(out_dir / "phase9-summary.md", report)
    write_decision(out_dir / "phase9-decision.md", report)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--intake", type=Path, default=DEFAULT_OUT_DIR / "phase9-intake.csv")
    parser.add_argument("--feedback", type=Path, default=DEFAULT_OUT_DIR / "phase9-feedback.csv")
    parser.add_argument("--create-sample", action="store_true")
    parser.add_argument("--mock-gemini", action="store_true", default=True)
    parser.add_argument("--real-gemini", action="store_false", dest="mock_gemini")
    parser.add_argument("--real-gemini-smoke", action="store_true")
    parser.add_argument("--gemini-env", type=Path, default=Path("config/gemini.keys.env"))
    parser.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--candidate-k", type=int, default=50)
    parser.add_argument("--router-variant", default=ROUTER_NO_ROUTER, choices=[ROUTER_NO_ROUTER, ROUTER_RULE_ROUTER])
    parser.add_argument("--promote-router", action="store_true")
    parser.add_argument("--owner-approved", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    report = build_report(args)
    write_artifacts(args.out_dir, report)
    print(
        json.dumps(
            {
                "decision": report["decision"],
                "checks": report["checks"],
                "metrics": report["metrics"],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
