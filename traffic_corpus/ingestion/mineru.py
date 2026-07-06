"""Optional MinerU subprocess adapter."""

from __future__ import annotations

import hashlib
import json
import shlex
import subprocess
import time
from pathlib import Path

from traffic_corpus.ingestion.quality import evaluate_text_layer_quality
from traffic_corpus.ingestion.schema import ExtractBlock, ExtractedDocument


class MinerUBackendError(RuntimeError):
    pass


class MinerUBackendUnavailable(MinerUBackendError):
    pass


def extract_with_mineru_subprocess(
    pdf_path: str | Path,
    *,
    command: str | None,
    work_dir: str | Path | None,
    timeout_seconds: int,
) -> ExtractedDocument:
    """Run a configured MinerU command and normalize its Markdown output.

    ``command`` may contain ``{pdf}`` and ``{out_dir}`` placeholders. If no
    placeholders are present, the adapter appends ``<pdf> <out_dir>`` to the
    command argv. The command is executed without a shell.
    """
    if not command or not command.strip():
        raise MinerUBackendUnavailable("MinerU command is not configured")
    pdf = Path(pdf_path)
    if not pdf.is_file():
        raise MinerUBackendError(f"PDF not found: {pdf}")
    root = Path(work_dir or "data/laws/preprocessed/_runs/mineru_raw")
    out_dir = root / _safe_run_name(pdf)
    out_dir.mkdir(parents=True, exist_ok=True)

    argv = _build_command(command, pdf.resolve(), out_dir.resolve())
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            argv,
            cwd=str(Path.cwd()),
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        raise MinerUBackendError(f"MinerU timeout after {timeout_seconds}s") from exc
    except OSError as exc:
        raise MinerUBackendUnavailable(f"MinerU command failed to start: {type(exc).__name__}") from exc
    duration_ms = int((time.perf_counter() - started) * 1000)

    _write_run_artifacts(
        out_dir=out_dir,
        argv=argv,
        timeout_seconds=timeout_seconds,
        returncode=completed.returncode,
        duration_ms=duration_ms,
        stdout=completed.stdout or "",
        stderr=completed.stderr or "",
    )

    if completed.returncode != 0:
        stderr = (completed.stderr or "").strip().splitlines()
        suffix = f": {stderr[-1][:200]}" if stderr else ""
        raise MinerUBackendError(f"MinerU exited with code {completed.returncode}{suffix}")

    markdown_path = _find_markdown_output(out_dir)
    raw_path: str | None = None
    warnings: list[str] = []
    if markdown_path is not None:
        markdown = markdown_path.read_text(encoding="utf-8", errors="replace").strip()
        raw_path = str(markdown_path)
    else:
        markdown = (completed.stdout or "").strip()
        if markdown:
            warnings.append("mineru_output_from_stdout")
        else:
            raise MinerUBackendError("MinerU produced no Markdown output")

    blocks = [
        ExtractBlock(
            text=markdown,
            page=1,
            method="mineru",
            block_type="markdown",
            raw={"output_dir": str(out_dir)},
        )
    ]
    doc = ExtractedDocument(
        source_file=str(pdf),
        method="mineru",
        blocks=blocks,
        markdown=markdown,
        raw_path=str(out_dir),
        warnings=warnings,
    )
    doc.quality = evaluate_text_layer_quality(doc)
    return doc


def _write_run_artifacts(
    *,
    out_dir: Path,
    argv: list[str],
    timeout_seconds: int,
    returncode: int,
    duration_ms: int,
    stdout: str,
    stderr: str,
) -> None:
    (out_dir / "stdout.log").write_text(stdout, encoding="utf-8", errors="replace")
    (out_dir / "stderr.log").write_text(stderr, encoding="utf-8", errors="replace")
    (out_dir / "command.json").write_text(
        json.dumps(
            {
                "argv": argv,
                "timeout_seconds": timeout_seconds,
                "returncode": returncode,
                "duration_ms": duration_ms,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _build_command(command: str, pdf: Path, out_dir: Path) -> list[str]:
    rendered = command.format(pdf=str(pdf), out_dir=str(out_dir))
    argv = shlex.split(rendered, posix=False)
    if "{pdf}" not in command and "{out_dir}" not in command:
        argv.extend([str(pdf), str(out_dir)])
    if not argv:
        raise MinerUBackendUnavailable("MinerU command is empty")
    return argv


def _find_markdown_output(out_dir: Path) -> Path | None:
    candidates = [
        path
        for pattern in ("*.md", "*.markdown")
        for path in out_dir.rglob(pattern)
        if path.is_file()
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda path: (path.stat().st_size, str(path)), reverse=True)
    return candidates[0]


def _safe_run_name(pdf: Path) -> str:
    digest = hashlib.sha256(str(pdf.resolve()).encode("utf-8")).hexdigest()[:12]
    stem = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in pdf.stem).strip("_")
    return f"{stem or 'pdf'}-{digest}"
