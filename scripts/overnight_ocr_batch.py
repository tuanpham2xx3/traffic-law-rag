"""Run the remaining corpus OCR/review jobs sequentially.

The process is deliberately conservative: six concurrent 9Router requests,
one document at a time, and a durable log so a detached overnight process can
be audited in the morning. Existing TT-79 raw OCR is reused and never
re-rendered.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path


DOCS = (
    {
        "doc_id": "TT-79-2024-BCA",
        "pdf": "data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-79-2024-BCA.pdf",
        "title": "Thông tư 79/2024/TT-BCA",
        "pages": 73,
        "mode": "raw_review",
    },
    {
        "doc_id": "ND-165-2024",
        "pdf": "data/laws/raw/ND-165-2024/ND-165-2024.pdf",
        "title": "Nghị định 165/2024/NĐ-CP",
        "pages": 76,
        "mode": "ocr",
    },
    {
        "doc_id": "ND-168-2024",
        "pdf": "data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-168-2024.pdf",
        "title": "Nghị định 168/2024/NĐ-CP",
        "pages": 111,
        "mode": "ocr",
    },
    {
        "doc_id": "ND-241-2026",
        "pdf": "data/laws/raw/amendments/ND-241-2026.pdf",
        "title": "Nghị định 241/2026/NĐ-CP",
        "pages": 77,
        "mode": "ocr",
    },
)


def log(message: str, path: Path) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    print(line, flush=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def run(command: list[str], *, cwd: Path, log_path: Path, allow_failure: bool = False) -> None:
    log("RUN " + " ".join(command), log_path)
    with log_path.open("a", encoding="utf-8") as handle:
        result = subprocess.run(
            command,
            cwd=cwd,
            env=os.environ.copy(),
            stdout=handle,
            stderr=subprocess.STDOUT,
            check=False,
        )
    if result.returncode and not allow_failure:
        raise RuntimeError(f"command failed ({result.returncode}): {' '.join(command)}")


def run_ocr_document(doc: dict[str, object], *, repo: Path, run_root: Path, log_path: Path) -> Path:
    """Run OCR+review, then retry from raw pages if Gemini has a bad page."""
    doc_id = str(doc["doc_id"])
    pdf = str(doc["pdf"])
    title = str(doc["title"])
    base_id = f"{doc_id.lower().replace('-', '')}-ocr-gemini-20260907"
    try:
        run(
            [sys.executable, "-m", "traffic_corpus.ingestion.ocr_v2", "--pdf", pdf, "--doc-id", doc_id,
             "--title", title, "--run-id", base_id, "--runs-root", str(run_root), "--dpi", "250",
             "--paddle-duel-pages", "2", "--gemini-review", "--review-workers", "6"], cwd=repo, log_path=log_path,
        )
        return run_root / base_id
    except RuntimeError as first_error:
        raw_dir = run_root / base_id / "raw_candidates" / doc_id
        expected = int(doc["pages"])
        complete = raw_dir.is_dir() and len(list(raw_dir.glob("*.json"))) == expected
        if not complete:
            raise first_error
        retry_id = base_id + "-retry1"
        log(f"{doc_id}: first review failed; reusing {expected} raw pages", log_path)
        retry_dir = run_root / retry_id
        try:
            run(
                [sys.executable, "-m", "traffic_corpus.ingestion.ocr_v2", "--pdf", pdf, "--doc-id", doc_id,
                 "--title", title, "--run-id", retry_id, "--runs-root", str(run_root), "--reuse-raw-dir",
                 str(run_root / base_id), "--gemini-review", "--review-workers", "6"], cwd=repo, log_path=log_path,
            )
            return retry_dir
        except RuntimeError:
            raw_pages = retry_dir / "raw_candidates" / doc_id
            if not raw_pages.is_dir() or len(list(raw_pages.glob("*.json"))) != expected:
                raise
            # Last-resort path: the raw OCR is valid, so review pages with the
            # tolerant retry worker and finalize whatever is fully covered.
            raw_candidate = retry_dir / "raw_candidate.md"
            run(
                [sys.executable, "scripts/review_raw_ocr_run.py", "--run-dir", str(retry_dir), "--doc-id", doc_id,
                 "--pdf", pdf, "--out", str(raw_candidate), "--workers", "6"], cwd=repo, log_path=log_path,
                allow_failure=True,
            )
            reviews_path = retry_dir / "gemini_reviews.jsonl"
            if reviews_path.is_file() and sum(1 for line in reviews_path.read_text(encoding="utf-8").splitlines() if line.strip()) == expected:
                out = retry_dir / "candidate_gemini_cleanup_v2" / doc_id / (Path(pdf).stem + ".md")
                run(
                    [sys.executable, "scripts/finalize_raw_review.py", "--candidate", str(raw_candidate), "--reviews", str(reviews_path),
                     "--out", str(out), "--ledger", str(retry_dir / "candidate_gemini_cleanup_v2" / "cleanup_ledger.jsonl"),
                     "--doc-id", doc_id, "--title", title, "--source-pdf", pdf, "--pages", str(expected)], cwd=repo, log_path=log_path,
                )
                return retry_dir
            raise


def wait_for_custom_tt79(repo: Path, log_path: Path) -> None:
    reviews = repo / "data/laws/preprocessed/_runs/ocr_v2/scan-tt79-20260907/gemini_reviews.jsonl"
    rejected = repo / "data/laws/preprocessed/_runs/ocr_v2/scan-tt79-20260907/rejected_responses.jsonl"
    # The detached raw-review process is owned by a Python command line. Do
    # not require a PID from the launching terminal; polling is restart-safe.
    while True:
        try:
            raw = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process | "
                 "Where-Object {$_.Name -eq 'python.exe' -and $_.CommandLine -match 'scripts/review_raw_ocr_run.py'} | "
                 "Measure-Object | Select-Object -ExpandProperty Count"],
                cwd=repo,
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            alive = int(raw or "0") > 0
        except Exception:
            alive = False
        if not alive:
            if reviews.is_file():
                log("TT-79 raw review process complete", log_path)
                return
            if rejected.is_file():
                log("TT-79 raw review stopped without review artifact; retrying via OCR-v2 reuse", log_path)
                return
        log("waiting for TT-79 raw review...", log_path)
        time.sleep(60)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--log", type=Path, default=Path("data/laws/preprocessed/_runs/overnight_ocr_20260907.log"))
    args = parser.parse_args()
    repo = args.repo.resolve()
    log_path = (repo / args.log).resolve() if not args.log.is_absolute() else args.log
    log_path.parent.mkdir(parents=True, exist_ok=True)
    run_root = repo / "data/laws/preprocessed/_runs/ocr_v2"

    wait_for_custom_tt79(repo, log_path)
    tt79 = DOCS[0]
    tt79_run = run_root / "scan-tt79-20260907"
    reviews = tt79_run / "gemini_reviews.jsonl"
    if reviews.is_file() and sum(1 for line in reviews.read_text(encoding="utf-8").splitlines() if line.strip()) == tt79["pages"]:
        out = tt79_run / "candidate_gemini_cleanup_v3" / tt79["doc_id"] / "TT-79-2024-BCA.md"
        run(
            [sys.executable, "scripts/finalize_raw_review.py", "--candidate", str(tt79_run / "raw_candidate.md"),
             "--reviews", str(reviews), "--out", str(out), "--ledger", str(tt79_run / "candidate_gemini_cleanup_v3" / "cleanup_ledger.jsonl"),
             "--doc-id", tt79["doc_id"], "--title", tt79["title"], "--source-pdf", "LAW-TTATGTDB-2024_bundle/TT-79-2024-BCA.pdf",
             "--pages", str(tt79["pages"])], cwd=repo, log_path=log_path,
        )
    else:
        command = [
            sys.executable, "-m", "traffic_corpus.ingestion.ocr_v2", "--pdf", tt79["pdf"], "--doc-id", tt79["doc_id"],
            "--title", tt79["title"], "--run-id", "tt79-gemini-resume-20260907", "--runs-root", str(run_root),
            "--reuse-raw-dir", str(tt79_run), "--gemini-review", "--review-workers", "6",
        ]
        try:
            run(command, cwd=repo, log_path=log_path)
        except RuntimeError:
            retry = command.copy()
            retry[retry.index("tt79-gemini-resume-20260907")] = "tt79-gemini-resume-20260907-retry1"
            retry[retry.index("--reuse-raw-dir") + 1] = str(tt79_run)
            log("TT-79 retrying Gemini review from the same raw OCR", log_path)
            run(retry, cwd=repo, log_path=log_path)

    for index, doc in enumerate(DOCS[1:], start=1):
        run_dir = run_ocr_document(doc, repo=repo, run_root=run_root, log_path=log_path)
        candidate = run_dir / "candidate" / doc["doc_id"] / (Path(doc["pdf"]).stem + ".md")
        reviews_path = run_dir / f"gemini_reviews.{doc['doc_id']}.jsonl"
        if reviews_path.is_file() and candidate.is_file():
            out = run_dir / "candidate_gemini_cleanup_v2" / doc["doc_id"] / candidate.name
            run(
                [sys.executable, "scripts/ocr_apply_gemini_cleanup.py", "--candidate", str(candidate), "--reviews", str(reviews_path),
                 "--out", str(out), "--ledger", str(run_dir / "candidate_gemini_cleanup_v2" / "cleanup_ledger.jsonl")], cwd=repo, log_path=log_path,
            )
        log(f"completed {index}/{len(DOCS)-1}: {doc['doc_id']}", log_path)

    log("OVERNIGHT OCR BATCH COMPLETE", log_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
