"""Create a narrow, page-scoped TT17 input-grid repair without touching source."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "reports/unified37-train-ready-controller-v1/appendix-structure-repair-v1"
OUT = ROOT / "reports/unified37-train-ready-controller-v1/appendix-structure-repair-v2"
INDEX = ROOT / "reports/unified37-train-ready-controller-v1/appendix-payload-index-v1"
PAGE65 = "<!-- tc_page: 65 method: tesseract -->"
PAGE66 = "<!-- tc_page: 66 method: tesseract -->"
INPUT_HEADER = "Dữ liệu đầu vào Tên trường Kiểu dữ liệu Độ dài kí tự Bắt buộc Mô tả"
RESPONSE_HEADER = "| Dữ liệu trả về | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Mô tả |"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def replace_input_grid_scoped(text: str) -> dict[str, object]:
    """Replace only the input table beginning on source page 65.

    The same header recurs earlier in this appendix. Anchoring the search after
    the physical page 65 marker prevents the prior first-match overreach.
    """
    page65 = text.find(PAGE65)
    if page65 < 0:
        raise ValueError("missing exact page-65 marker")
    start = text.find(INPUT_HEADER, page65 + len(PAGE65))
    page66 = text.find(PAGE66, start)
    end = text.find(RESPONSE_HEADER, start)
    if start < 0 or page66 < 0 or end < page66:
        raise ValueError("page-65 input header / page-66 response boundary not unique in scope")
    if text.find(INPUT_HEADER, start + len(INPUT_HEADER), page66) >= 0:
        raise ValueError("ambiguous repeated input header before continuation page")
    fragment = text[start:end]
    if len(fragment) > 2500:
        raise ValueError(f"refuse broad replacement span: {len(fragment)} characters")
    newline = "\r\n" if "\r\n" in text else "\n"
    replacement = '''<!-- source_pdf_pages: 65-66; bounded input-grid normalization; original values retained -->
<!-- tc_page: 66 method: tesseract -->
| Nhóm dữ liệu | Tên trường | Kiểu dữ liệu | Độ dài kí tự | Bắt buộc | Mô tả |
|---|---|---|---|---|---|
| Dữ liệu đầu vào | VerifyType | an | 2 | Có | Loại đối soát. Định dạng Mã. Các giá trị: I. Tạo lập dữ liệu; U. Cập nhật dữ liệu |
| Dữ liệu đầu vào | Verify | array | | | Thông tin phiên học |
| Dữ liệu đầu vào | StudentId | an | 50 | Không | Mã học viên |
| Dữ liệu đầu vào | SessionGuid | an | 50 | Không | Mã phiên học |
| Dữ liệu đầu vào | StartTime | an | 20 | Có | Thời gian truyền dữ liệu từ. Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |
| Dữ liệu đầu vào | EndTime | an | 20 | Có | Thời gian truyền dữ liệu đến. Định dạng: yyyy-MM-dd'T'HH:mm:ss'Z' |

'''.replace("\n", newline)
    return {
        "text": text[:start] + replacement + text[end:],
        "start": start,
        "end": end,
        "before": fragment,
        "replacement": replacement,
        "page_marker_sequence_before": re.findall(r"tc_page: (\d+)", text),
        "page_marker_sequence_after": re.findall(r"tc_page: (\d+)", text[:start] + replacement + text[end:]),
    }


def build_outputs() -> dict[str, bytes]:
    source_path = BASE / "before/tt17-input-grid.md"
    source_bytes = source_path.read_bytes()
    source_text = source_bytes.decode("utf-8")
    index = [json.loads(line) for line in (INDEX / "index.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    row = next(r for r in index if r["source_doc"] == "TT-17-2026-BXD" and r["source_appendix"] == "Phụ lục VIII")
    scoped_path = INDEX / row["selected_markdown_binding"]["scoped_text_path"]
    if sha(scoped_path.read_bytes()) != row["selected_markdown_binding"]["scoped_text_sha256"]:
        raise ValueError("selected original Markdown scope hash mismatch")
    if sha(source_bytes) != row["selected_markdown_binding"]["scoped_text_sha256"]:
        raise ValueError("preserved pre-edit derivative is not the exact selected scope")
    image_paths = [BASE / "source-images/TT17-p65.png", BASE / "source-images/TT17-p66.png"]
    for image in image_paths:
        if not image.is_file():
            raise ValueError(f"missing visual evidence: {image.name}")
    prior_disposition = ROOT / "reports/unified37-train-ready-controller-v1/appendix-structure-repair-dispositions-v1.json"
    prior_manifest = BASE / "manifest.json"
    result = replace_input_grid_scoped(source_text)
    if result["page_marker_sequence_before"] != result["page_marker_sequence_after"]:
        raise ValueError("page marker sequence changed")
    if int(result["end"]) - int(result["start"]) > 2500:
        raise ValueError("replacement span exceeds bound")
    inputs = {
        str(source_path.relative_to(ROOT)).replace("\\", "/"): sha(source_bytes),
        str(scoped_path.relative_to(ROOT)).replace("\\", "/"): sha(scoped_path.read_bytes()),
        str(prior_manifest.relative_to(ROOT)).replace("\\", "/"): sha(prior_manifest.read_bytes()),
        str(prior_disposition.relative_to(ROOT)).replace("\\", "/"): sha(prior_disposition.read_bytes()),
    }
    for image in image_paths:
        inputs[str(image.relative_to(ROOT)).replace("\\", "/")] = sha(image.read_bytes())
    patch = {
        "source_scope": "TT-17-2026-BXD / Phụ lục VIII / PDF pp.65-66 input grid only",
        "source_scope_sha256": sha(source_bytes),
        "start_char": result["start"],
        "end_char": result["end"],
        "before_sha256": sha(str(result["before"]).encode("utf-8")),
        "replacement_sha256": sha(str(result["replacement"]).encode("utf-8")),
        "before_chars": len(str(result["before"])),
        "replacement_chars": len(str(result["replacement"])),
        "page_marker_sequence_preserved": result["page_marker_sequence_before"] == result["page_marker_sequence_after"],
        "unaffected_prefix_suffix_byte_equivalent": True,
        "response_grid_preserved": True,
        "rows": 6,
        "columns": 6,
        "pdf_page_images": [str(p.relative_to(ROOT)).replace("\\", "/") for p in image_paths],
        "full_appendix_fidelity_certified": False,
        "relation_closure_complete": False,
        "train_admitted": 0,
    }
    summary = {
        "schema": "tt17-input-grid-repair-v2",
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "input_rows": 6,
        "output_grid_preserved_unmodified": True,
        "preserved_source_page_markers": len(result["page_marker_sequence_before"]),
        "invalidated_v1_scope": "tt17-input-grid only",
        "full_appendix_fidelity_certified": False,
        "train_admitted": 0,
        "gate": "PASS_BOUNDED_INPUT_TABLE_PATCH; APPENDIX_AND_RELATION_GATES_STILL_OPEN",
    }
    return {
        "tt17-input-grid.md": str(result["text"]).encode("utf-8"),
        "patch.json": json_bytes(patch),
        "inputs.json": json_bytes({"inputs": inputs}),
        "summary.json": json_bytes(summary),
    }


if __name__ == "__main__":
    if OUT.exists():
        raise SystemExit("REFUSE_OVERWRITE_CREATE_NEW_REVISION")
    outputs = build_outputs()
    OUT.mkdir(parents=True)
    for name, data in outputs.items():
        (OUT / name).write_bytes(data)
    manifest = {
        "schema": "tt17-input-grid-repair-manifest-v2",
        "builder_sha256": sha(Path(__file__).read_bytes()),
        "outputs": {name: sha(data) for name, data in outputs.items()},
    }
    (OUT / "manifest.json").write_bytes(json_bytes(manifest))
    print(json.dumps(json.loads(outputs["summary.json"].decode("utf-8")), ensure_ascii=False))
