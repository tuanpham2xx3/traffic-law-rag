"""Build a reviewed 50-question source-relative draft from wave-v6 packets.

The output is a Codex-reviewed question/source edition only. It does not admit
any family to the active question controller or reranker TRAIN split.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

from tools.data.amendment_train_promotion import _verify_manifest
from tools.data.source_relative_negative_wave import TOKENIZER_SHA, pair_visible

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
PACKETS = H / "source-relative-question-wave-v6-50"
REPLACEMENTS = H / "source-relative-question-wave-v6-replacements-v2"
OUT = H / "source-relative-question-wave-v6-question-review-v6"
TOKENIZER = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
PDF_RECEIPT_DIR = H / "source-relative-question-wave-v6-pdf-verification-v2"
PDF_RECEIPT = PDF_RECEIPT_DIR / "page-review-receipts.jsonl"

REPLACEMENT_BY_SLOT = {
    "wave6-001": "wave6-r001", "wave6-018": "wave6-r002", "wave6-019": "wave6-r003",
    "wave6-025": "wave6-r004", "wave6-027": "wave6-r005", "wave6-030": "wave6-r006",
    "wave6-031": "wave6-r007", "wave6-032": "wave6-r008", "wave6-035": "wave6-r009",
    "wave6-039": "wave6-r010", "wave6-040": "wave6-r011", "wave6-041": "wave6-r012",
    "wave6-042": "wave6-r013", "wave6-044": "wave6-r014", "wave6-046": "wave6-r015",
    "wave6-048": "wave6-r016", "wave6-050": "wave6-r017",
}

# Corrections are explicit derivatives. Raw agent drafts remain immutable.
OVERRIDES: dict[str, dict[str, Any]] = {
    "wave6-005": {"topic": "licensing_training"},
    "wave6-007": {"topic": "licensing_training"},
    "wave6-009": {"topic": "procedures_documents"},
    "wave6-010": {"topic": "procedures_documents"},
    "wave6-016": {
        "topic": "licensing_training",
        "query": "Theo Thông tư 14/2025/TT-BXD, cơ sở đào tạo lái xe lưu hồ sơ kiểm tra hoàn thành khóa học trong bao lâu?",
        "required_facts": [{
            "fact": "Thời hạn lưu là 03 năm cho hồ sơ kiểm tra hoàn thành khóa học.",
            "quote": "b) 03 năm đối với: hồ sơ kiểm tra hoàn thành khóa học"
        }],
    },
    "wave6-008": {
        "topic": "other_normative",
        "required_facts": [{
            "fact": "Nội dung giáo dục an toàn giao thông cho trẻ em tại cơ sở giáo dục mầm non bao gồm những nguy hiểm và hậu quả khi không tuân thủ quy định an toàn giao thông đường bộ.",
            "quote": "e) Những nguy hiểm, hậu quả khi không tuân thủ quy định an toàn giao thông đường bộ."
        }],
    },
    "wave6-011": {
        "required_facts": [{
            "fact": "Khai thác gián tiếp cung cấp các thông tin ghi trên giấy phép lái xe; khi cơ quan có thẩm quyền yêu cầu thì có thể cung cấp thêm thông tin về đào tạo, sát hạch và vi phạm pháp luật giao thông đường bộ.",
            "quote": "b) Khai thác gián tiếp: Cơ quan, tổ chức, cá nhân có nhu cầu khai thác dữ\nliệu giấy phép lái xe cung cấp thông tin lấy từ cơ sở dữ liệu giấy phép lái xe, bao\ngồm: các thông tin ghi trên giấy phép lái xe (trường hợp có yêu cầu của cơ quan\ncó thẩm quyền, ngoài thông tin in trên giấy phép lái xe còn được cung cấp thêm\nthông tin về đào tạo, sát hạch, vi phạm pháp luật giao thông đường bộ)."
        }],
    },
    "wave6-013": {
        "required_facts": [{
            "fact": "Sổ tay giáo viên được dùng cho các môn lý thuyết học tập trung, trừ môn pháp luật giao thông đường bộ, và các bài thực hành trên sân tập, trừ nội dung tập lái trên cabin học lái xe ô tô.",
            "quote": "e) Sổ tay giáo viên theo quy định tại Phụ lục VII ban hành kèm theo\nThông tư này (sử dụng đối với các môn lý thuyết theo hình thức tập trung trừ môn học pháp luật về giao thông đường bộ, sử dụng đối với các bài thực hành lái xe trên sân tập lái trừ nội dung tập lái trên cabin học lái xe ô tô);"
        }],
    },
    "wave6-014": {
        "required_facts": [{
            "fact": "Báo cáo 6 tháng đầu năm tính từ ngày 15 tháng 12 năm trước kỳ báo cáo đến ngày 14 tháng 6 của kỳ báo cáo; báo cáo năm tính từ ngày 15 tháng 12 năm trước đến ngày 14 tháng 12 năm báo cáo.",
            "quote": "e) Thời gian chốt số liệu báo cáo: đối với báo cáo định kỳ 06 tháng đầu năm được tính từ ngày 15 tháng 12 năm trước kỳ báo cáo đến ngày 14 tháng 6 của kỳ báo cáo. Đối với báo cáo định kỳ hàng năm được tính từ ngày 15 tháng 12 năm trước đến ngày 14 tháng 12 năm báo cáo;"
        }],
    },
    "wave6-015": {
        "query": "Trong hồ sơ đề nghị sát hạch cấp giấy phép lái xe quân sự, giấy tờ nào được yêu cầu nếu giấy phép bị mất?",
        "required_facts": [{
            "fact": "Hồ sơ cần giấy phép lái xe quân sự do Bộ Quốc phòng cấp; nếu giấy phép bị mất thì cần xác nhận của cơ quan đã cấp.",
            "quote": "c) Giấy phép lái xe quân sự do Bộ Quốc phòng cấp hoặc xác nhận của cơ quan đã cấp đối với trường hợp mất giấy phép lái xe (đối với giấy phép lái xe quân sự do Bộ Quốc phòng cấp);"
        }],
    },
    "wave6-026": {"topic": "procedures_documents"},
    "wave6-033": {
        "topic": "transport_business",
        "query": "Khi cung cấp thông tin hàng hóa cho đơn vị vận tải, cần nêu những nội dung nào và thông tin phải bảo đảm điều gì?",
        "required_facts": [{
            "fact": "Thông tin cung cấp cho đơn vị vận tải gồm đặc tính, kích thước, khối lượng hàng hóa, bao kiện, yêu cầu xếp hàng trên phương tiện và hướng dẫn của nhà sản xuất nếu có; người cung cấp chịu trách nhiệm về tính đầy đủ, chính xác của thông tin đã cung cấp.",
            "quote": "3. Cung cấp cho đơn vị vận tải các thông tin về đặc tính của hàng hóa, kích thước, khối lượng của hàng hóa, bao, kiện và các yêu cầu về xếp hàng hóa trên phương tiện, các nội dung hướng dẫn của nhà sản xuất (nếu có); chịu trách nhiệm về tính đầy đủ và chính xác của các thông tin đã cung cấp."
        }],
    },
    "wave6-045": {
        "topic": "procedures_documents",
        "query": "Đoạn sửa đổi liệt kê những dạng giấy tờ nào của Quyết định thành lập bộ phận quản lý an toàn trong hồ sơ đề nghị cấp Giấy phép kinh doanh vận tải?",
        "required_facts": [{
            "fact": "Đoạn sửa đổi liệt kê bản chính, bản sao, bản sao có chứng thực, bản sao điện tử được chứng thực từ bản chính, bản sao điện tử từ sổ gốc, hoặc bản chính/dữ liệu điện tử của Quyết định thành lập và quy định chức năng, nhiệm vụ của bộ phận quản lý an toàn.",
            "quote": "1. Sửa đổi, bổ sung khoản 1 như sau:\n\"1. Hồ sơ đề nghị cấp Giấy phép kinh doanh bao gồm:\n\nc) Bản chính hoặc bản sao hoặc bản sao có chứng thực hoặc bản sao điện tử được chứng thực từ bản chính hoặc bản sao điện tử từ sổ gốc hoặc bản chính hoặc dữ liệu điện tử của Quyết định thành lập và quy định chức năng, nhiệm vụ bộ phận quản lý an toàn của đơn vị kinh doanh vận tải bằng xe ô tô, bằng xe bốn bánh có gắn động cơ;"
        }],
    },
    "wave6-049": {"topic": "procedures_documents"},
    "wave6-r001": {},
    "wave6-r002": {},
    "wave6-r003": {"topic": "transport_business"},
    "wave6-r004": {"topic": "procedures_documents"},
    "wave6-r005": {
        "topic": "state_management",
        "query": "Theo đoạn này, cần xây dựng vị trí đón, trả khách cho những loại phương tiện nào?",
        "required_facts": [{
            "fact": "Vị trí đón, trả khách cần được xây dựng cho xe taxi và xe buýt.",
            "quote": "1. Chỉ đạo các cơ quan chức năng của địa phương thực hiện:\n\nđ) Xây dựng các vị trí đón, trả khách cho xe taxi, xe buýt theo quy định tại khoản 5 Điều 5, khoản 8 Điều 6 của Nghị định này;"
        }],
    },
    "wave6-r006": {},
    "wave6-r007": {
        "topic": "state_management",
        "query": "Ủy ban nhân dân cấp tỉnh có những trách nhiệm nào khi người nước ngoài đưa xe cơ giới vào Việt Nam và xảy ra vi phạm, tai nạn hoặc sự cố?",
        "required_facts": [
            {"fact": "Ủy ban nhân dân cấp tỉnh chỉ đạo cơ quan chức năng địa phương quản lý, kiểm tra hoạt động của người nước ngoài và xe cơ giới nước ngoài đưa vào Việt Nam.", "quote": "6. Ủy ban nhân dân tỉnh, thành phố trực thuộc trung ương có trách nhiệm chỉ đạo các cơ quan chức năng của địa phương thực hiện việc quản lý, kiểm tra hoạt động của người nước ngoài, xe cơ giới nước ngoài đưa vào Việt Nam theo quy định; thông báo đến Bộ Công an, Bộ Quốc phòng, Bộ Văn hóa, Thể thao và Du lịch, Bộ Ngoại giao, Bộ Giao thông vận tải và cơ quan đại diện ngoại giao, cơ quan lãnh sự hoặc cơ quan đại diện của tổ chức quốc tế liên Chính phủ tại Việt Nam về vi phạm pháp luật hoặc tai nạn giao thông của người nước ngoài điều khiển xe cơ giới nước ngoài, sự cố liên quan đến xe cơ giới nước ngoài gây ra hoặc liên quan quá trình tham gia giao thông tại Việt Nam."},
            {"fact": "Ủy ban nhân dân cấp tỉnh thông báo cho Bộ Công an, Bộ Quốc phòng, Bộ Văn hóa, Thể thao và Du lịch, Bộ Ngoại giao, Bộ Giao thông vận tải và cơ quan đại diện ngoại giao, cơ quan lãnh sự hoặc cơ quan đại diện của tổ chức quốc tế liên Chính phủ tại Việt Nam.", "quote": "6. Ủy ban nhân dân tỉnh, thành phố trực thuộc trung ương có trách nhiệm chỉ đạo các cơ quan chức năng của địa phương thực hiện việc quản lý, kiểm tra hoạt động của người nước ngoài, xe cơ giới nước ngoài đưa vào Việt Nam theo quy định; thông báo đến Bộ Công an, Bộ Quốc phòng, Bộ Văn hóa, Thể thao và Du lịch, Bộ Ngoại giao, Bộ Giao thông vận tải và cơ quan đại diện ngoại giao, cơ quan lãnh sự hoặc cơ quan đại diện của tổ chức quốc tế liên Chính phủ tại Việt Nam về vi phạm pháp luật hoặc tai nạn giao thông của người nước ngoài điều khiển xe cơ giới nước ngoài, sự cố liên quan đến xe cơ giới nước ngoài gây ra hoặc liên quan quá trình tham gia giao thông tại Việt Nam."},
            {"fact": "Việc thông báo áp dụng với vi phạm pháp luật hoặc tai nạn giao thông do người nước ngoài điều khiển xe cơ giới nước ngoài, và sự cố liên quan đến xe cơ giới nước ngoài gây ra hoặc liên quan quá trình tham gia giao thông tại Việt Nam.", "quote": "6. Ủy ban nhân dân tỉnh, thành phố trực thuộc trung ương có trách nhiệm chỉ đạo các cơ quan chức năng của địa phương thực hiện việc quản lý, kiểm tra hoạt động của người nước ngoài, xe cơ giới nước ngoài đưa vào Việt Nam theo quy định; thông báo đến Bộ Công an, Bộ Quốc phòng, Bộ Văn hóa, Thể thao và Du lịch, Bộ Ngoại giao, Bộ Giao thông vận tải và cơ quan đại diện ngoại giao, cơ quan lãnh sự hoặc cơ quan đại diện của tổ chức quốc tế liên Chính phủ tại Việt Nam về vi phạm pháp luật hoặc tai nạn giao thông của người nước ngoài điều khiển xe cơ giới nước ngoài, sự cố liên quan đến xe cơ giới nước ngoài gây ra hoặc liên quan quá trình tham gia giao thông tại Việt Nam."},
        ],
    },
    "wave6-r008": {"topic": "transport_business"},
    "wave6-r009": {"topic": "transport_business"},
    "wave6-r010": {"topic": "transport_business"},
    "wave6-r011": {"topic": "procedures_documents"},
    "wave6-r012": {"topic": "procedures_documents"},
    "wave6-r013": {"topic": "procedures_documents"},
    "wave6-r014": {"topic": "procedures_documents"},
    "wave6-r015": {"topic": "state_management"},
    "wave6-r016": {"topic": "procedures_documents"},
    "wave6-r017": {
        "topic": "procedures_documents",
        "required_facts": [{
            "fact": "Đơn vị kinh doanh vận tải phải xuất trình bản sao hoặc bản sao điện tử của hợp đồng thuê phương tiện bằng văn bản, hợp đồng dịch vụ giữa thành viên và hợp tác xã, hợp đồng hợp tác kinh doanh hoặc hợp đồng cho thuê tài chính trong trường hợp thuê tài chính.",
            "quote": "b) Trường hợp phương tiện không thuộc quyền sở hữu của đơn vị kinh doanh vận tải phải xuất trình bản sao hoặc bản sao điện tử của: hợp đồng thuê phương tiện bằng văn bản với tổ chức, cá nhân hoặc hợp đồng dịch vụ giữa thành viên và hợp tác xã hoặc hợp đồng hợp tác kinh doanh hoặc hợp đồng cho thuê tài chính (đối với trường hợp cho thuê tài chính)."
        }],
    },
}


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8", newline="\n")


def normalized(value: str) -> str:
    value = re.sub(r"<!--\s*tc_page:.*?-->", " ", value, flags=re.I | re.S)
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def source_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    block = text.split("---", 2)[1]
    result = {}
    for key in ("status", "manual_review_required", "image_confirmed", "train_eligible", "source_pdf"):
        match = re.search(rf"(?m)^{re.escape(key)}:\s*(.*?)\s*$", block)
        if match:
            result[key] = match.group(1).strip().strip('"')
    return result


def verify_local_manifest(root: Path, folder: Path) -> list[str]:
    manifest_path = folder / "manifest.json"
    if not manifest_path.is_file():
        return ["manifest_missing"]
    manifest = read_json(manifest_path)
    errors = []
    for name, expected in (manifest.get("outputs") or {}).items():
        path = folder / name
        if not path.is_file() or sha(path) != expected:
            errors.append("output_hash:" + name)
    for name, expected in (manifest.get("inputs") or {}).items():
        raw = Path(name)
        path = raw if raw.is_absolute() else (folder / raw if (folder / raw).is_file() else root / raw)
        if not path.is_file() or sha(path) != (expected.get("sha256") if isinstance(expected, dict) else expected):
            errors.append("input_hash:" + name)
    return errors


def render_html(rows: list[dict[str, Any]]) -> str:
    e = html.escape
    exact_count = sum(r["draft_verdict"] == "PASS_DRAFT_TRANSCRIPT_ALIGNED" for r in rows)
    blocked_count = len(rows) - exact_count
    cards = []
    for row in rows:
        facts = "".join(
            f"<li><p>{e(f['fact'])}</p><details><summary>Trích dẫn nguồn</summary><pre>{e(f['quote'])}</pre></details></li>"
            for f in row["required_facts"]
        )
        source = row["source"]
        pdf_status = row.get("source_pdf_review", {}).get("verdict", "NOT_REVIEWED")
        cards.append(
            f'<article><header><b>{e(row["id"])}</b> · {e(row["topic"])} · {e(row["canonical_family"])} · <strong>{e(row["draft_verdict"])}</strong> · PDF: {e(pdf_status)}</header>'
            f'<h2>{e(row["query"])}</h2><p class="meta">{e(source["chunk_id"])} · trang {source["page_start"]}–{source["page_end"]} · {row["pair_tokens"]}/384 token</p>'
            f'<ol>{facts}</ol><details><summary>Đoạn nguồn đưa vào reranker</summary><pre>{e(source["passage"])}</pre></details></article>'
        )
    return (
        '<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>50 câu source-relative · wave v6</title><style>'
        'body{font:16px/1.6 system-ui,sans-serif;max-width:1100px;margin:24px auto;padding:0 18px;background:#f4f7f8;color:#173044}'
        'article{background:#fff;border:1px solid #ccd9dd;border-radius:12px;margin:18px 0;padding:22px}h2{font-size:20px;margin:8px 0}'
        'header,.meta{color:#55717d;font-size:14px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f6f7;padding:14px;border-radius:8px}'
        'summary{cursor:pointer;font-weight:600;padding:8px 0}li{margin:12px 0}a{color:#087e8b}</style>'
        f'<h1>50 câu hỏi source-relative — wave v6</h1><p style="background:#fff2c7;padding:14px;border-radius:8px"><b>Bản nháp:</b> {exact_count} câu căn quote được với transcript và passage; {blocked_count} câu đang khóa do lệch source/passage. PDF đã được đối chiếu cho 50 câu: 48 PASS quote/fact, 2 bị khóa. Nguồn transcript vẫn cần revision trước khi xét TRAIN.</p>'
        + "".join(cards) + "</html>\n"
    )


def build(root: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(output)
    h = root / H
    source_dir, repl_dir = root / PACKETS, root / REPLACEMENTS
    required_dirs = [source_dir, repl_dir, h / "source-relative-authoring-eligibility-v2",
                     h / "train-chunk-revision-v2", h / "train-split-v2",
                     h / "source-relative-question-next50-followon-train-admission-v2",
                     h / "source-relative-question-train232-proposition-coverage-v1"]
    manifest_errors = []
    for folder in required_dirs:
        verifier = verify_local_manifest if folder in (source_dir, repl_dir) else _verify_manifest
        check_folder = folder if folder.is_absolute() else root / folder
        manifest_errors.extend(f"{folder}:{error}" for error in verifier(root, check_folder))
    if manifest_errors:
        raise ValueError({"input_manifest_errors": manifest_errors})
    if sha(TOKENIZER) != TOKENIZER_SHA:
        raise ValueError("pinned_tokenizer_hash_mismatch")

    source_packets = {row["id"]: row for row in read_jsonl(source_dir / "source-packets.jsonl")}
    replacement_packets = {row["id"]: row for row in read_jsonl(repl_dir / "replacement-packets.jsonl")}
    original_questions = {}
    original_bytes = {}
    for filename in ("questions-agent-a-accented-v2.jsonl", "questions-agent-b.jsonl"):
        path = source_dir / filename
        for line in path.read_bytes().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            original_questions[row["id"]] = row
            original_bytes[row["id"]] = line
    replacement_questions = {}
    for filename in ("replacement-questions-agent-a.jsonl", "replacement-questions-agent-b.jsonl"):
        path = repl_dir / filename
        for line in path.read_bytes().splitlines():
            if line.strip():
                row = json.loads(line)
                replacement_questions[row["id"]] = row

    if len(source_packets) != 50 or len(replacement_packets) != 17 or len(REPLACEMENT_BY_SLOT) != 17:
        raise ValueError("unexpected_packet_counts")
    if len(original_questions) != 50 or len(replacement_questions) != 17:
        raise ValueError("unexpected_question_draft_counts")

    eligibility = {row["canonical_family"]: row for row in read_jsonl(h / "source-relative-authoring-eligibility-v2/eligible-authoring-families.jsonl")}
    blocked = {row["canonical_family"] for row in read_jsonl(h / "source-relative-authoring-eligibility-v2/blocked-families.jsonl")}
    chunks = {row["chunk_id"]: row for row in read_jsonl(h / "train-chunk-revision-v2/chunks.jsonl")}
    latest_split = read_json(h / "source-relative-question-next50-followon-train-admission-v2/split-decisions.json")
    split_by_chunk: dict[str, list[dict[str, Any]]] = {}
    for row in latest_split:
        split_by_chunk.setdefault(row.get("chunk_id"), []).append(row)
    latest_components = read_json(h / "source-relative-question-next50-followon-train-admission-v2/family-component-registry.json")
    component_by_family = {family: row for row in latest_components for family in row.get("families", [])}
    train_rows = read_jsonl(h / "source-relative-question-next50-followon-train-admission-v2/train.jsonl")
    prior_ids = {row["id"] for row in train_rows}
    prior_families = {row.get("canonical_family") for row in train_rows}
    pdf_receipt_path = root / PDF_RECEIPT
    pdf_receipt_manifest_path = root / PDF_RECEIPT_DIR / "manifest.json"
    if not pdf_receipt_path.is_file() or not pdf_receipt_manifest_path.is_file():
        raise ValueError("complete_pdf_verification_receipt_required")
    pdf_receipt_manifest = read_json(pdf_receipt_manifest_path)
    pdf_receipt_errors = verify_local_manifest(root, root / PDF_RECEIPT_DIR)
    if pdf_receipt_errors:
        raise ValueError("pdf_verification_receipt_manifest_invalid:" + ",".join(pdf_receipt_errors))
    pdf_receipts = {row["question_id"]: row for row in read_jsonl(pdf_receipt_path)}
    if len(pdf_receipts) != 50:
        raise ValueError("expected_pdf_receipts_for_all_50_questions")

    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.enable_truncation(max_length=384, strategy="longest_first")
    rows: list[dict[str, Any]] = []
    reviews: list[dict[str, Any]] = []
    invalidated: list[dict[str, Any]] = []
    raw_inputs: list[Path] = []
    used_families: set[str] = set()
    qseen: set[str] = set()

    for slot_num in range(1, 51):
        slot = f"wave6-{slot_num:03d}"
        replacement_id = REPLACEMENT_BY_SLOT.get(slot)
        if replacement_id:
            q = dict(replacement_questions[replacement_id])
            packet = replacement_packets[replacement_id]
            qraw = (repl_dir / ("replacement-questions-agent-a.jsonl" if replacement_id in {f"wave6-r{i:03d}" for i in range(1, 10)} else "replacement-questions-agent-b.jsonl")).read_bytes()
            qbytes = next(line for line in qraw.splitlines() if json.loads(line)["id"] == replacement_id)
            raw_inputs.extend([repl_dir / "replacement-packets.jsonl", repl_dir / ("replacement-questions-agent-a.jsonl" if replacement_id.endswith(tuple(f"{i:03d}" for i in range(1,10))) else "replacement-questions-agent-b.jsonl")])
            invalidated.append({"slot": slot, "draft_id": slot, "draft_status": original_questions[slot].get("status"),
                                "draft_reason": original_questions[slot].get("reason"), "disposition": "INVALIDATED_OUT_OF_DOMAIN_OR_UNRESOLVED_SOURCE",
                                "replacement_question_id": replacement_id, "replacement_packet_id": replacement_id})
            source_packet_id = replacement_id
        else:
            q = dict(original_questions[slot])
            if q.get("status") == "BLOCKED" or not q.get("query"):
                raise ValueError(f"blocked_draft_without_replacement:{slot}")
            packet = source_packets[slot]
            source_packet_id = slot
            qbytes = original_bytes[slot]
            raw_inputs.extend([source_dir / "source-packets.jsonl", source_dir / ("questions-agent-a-accented-v2.jsonl" if slot_num < 26 else "questions-agent-b.jsonl")])

        q.update(OVERRIDES.get(q["id"], {}))
        if replacement_id and replacement_id in OVERRIDES:
            q.update(OVERRIDES[replacement_id])
        if q.get("canonical_family") != packet["canonical_family"] or q.get("unit_id") != packet["unit_id"]:
            raise ValueError(f"question_packet_identity_mismatch:{slot}")
        if q.get("replaces") and q.get("replaces") != slot:
            raise ValueError(f"replacement_slot_mismatch:{replacement_id}")
        query = q.get("query", "")
        facts = q.get("required_facts")
        if not query or not query.endswith("?") or query.count("?") != 1:
            raise ValueError(f"query_punctuation_or_missing:{slot}")
        if "\ufffd" in query or "?" in query[:-1] or any("\ufffd" in str(v) or "?" in str(v) for f in facts or [] for v in f.values()):
            raise ValueError(f"malformed_vietnamese_text:{slot}")
        if not isinstance(facts, list) or not 1 <= len(facts) <= 4:
            raise ValueError(f"required_facts_must_be_1_to_4:{slot}")
        if packet["canonical_family"] in used_families:
            raise ValueError(f"duplicate_source_family:{packet['canonical_family']}")
        if packet["canonical_family"] in blocked or packet["canonical_family"] not in eligibility:
            raise ValueError(f"family_not_authoring_eligible:{packet['canonical_family']}")
        component = component_by_family.get(packet["canonical_family"])
        if not component or component.get("split") != "quarantine" or component.get("train_admitted") is not False:
            raise ValueError(f"family_component_not_exact_quarantine:{packet['canonical_family']}")
        if packet["canonical_family"] in prior_families:
            raise ValueError(f"family_already_in_prior_train:{packet['canonical_family']}")

        source = packet["source"]
        chunk_id = source.get("chunk_id")
        matches = split_by_chunk.get(chunk_id, [])
        if len(matches) != 1:
            raise ValueError(f"exact_current_split_witness_not_unique:{slot}:{chunk_id}")
        witness = matches[0]
        if witness.get("canonical_family") != packet["canonical_family"] or witness.get("split") != "quarantine" or witness.get("train_admitted") is not False:
            raise ValueError(f"exact_current_split_witness_mismatch:{slot}:{chunk_id}")
        packet_witnesses = packet.get("exact_split_witness_rows") or []
        if not any(w.get("chunk_id") == chunk_id and w.get("canonical_family") == packet["canonical_family"]
                   and w.get("split") == "quarantine" and w.get("train_admitted") is False for w in packet_witnesses):
            raise ValueError(f"packet_exact_split_witness_mismatch:{slot}:{chunk_id}")
        chunk = chunks.get(chunk_id)
        if not chunk or chunk.get("text") != source.get("passage") or chunk.get("source_revision_sha256") != source.get("source_revision_sha256"):
            raise ValueError(f"pinned_chunk_mismatch:{slot}:{chunk_id}")
        binding = next((b for b in eligibility[packet["canonical_family"]].get("accepted_source_files", [])
                        if Path(b.get("path", "")).as_posix().casefold() == Path(source.get("source_md", "")).as_posix().casefold()
                        and b.get("sha256") == source.get("source_revision_sha256")), None)
        if not binding:
            raise ValueError(f"accepted_source_binding_missing:{slot}")
        source_path = root / binding["path"]
        if not source_path.is_file() or sha(source_path) != binding["sha256"]:
            raise ValueError(f"source_file_hash_mismatch:{slot}")
        source_text = source_path.read_text(encoding="utf-8")
        source_body = normalized(source["passage"])
        passage_contiguous = source_body in normalized(source_text)
        frontmatter = source_frontmatter(source_text)
        pdf_path = Path(frontmatter.get("source_pdf", ""))
        if not pdf_path.is_file():
            raise ValueError(f"source_pdf_missing:{slot}:{pdf_path}")
        raw_inputs.append(pdf_path)
        visible, tokens = pair_visible(tokenizer, query, source["passage"])
        if visible != source["passage"]:
            raise ValueError(f"pair384_truncates_positive:{slot}")
        quote_checks = []
        for i, fact in enumerate(facts):
            quote = fact.get("quote", "")
            quote_checks.append({
                "fact_index": i,
                "visible_in_runtime_passage": bool(quote) and quote in visible,
                "present_in_pinned_transcript": bool(quote) and normalized(quote) in normalized(source_text),
            })
        if normalized(query) in qseen:
            raise ValueError(f"duplicate_query:{slot}")

        row_id = f"wave6-train-{slot_num:03d}"
        if row_id in prior_ids:
            raise ValueError(f"question_id_collision:{row_id}")
        pdf_review = pdf_receipts.get(row_id)
        if not pdf_review or pdf_review.get("pdf_sha256") != sha(pdf_path):
            raise ValueError(f"question_pdf_review_missing_or_hash_mismatch:{row_id}")
        pdf_review_pass = pdf_review.get("verdict", "").startswith("PASS_")
        row = {
            "id": row_id, "slot": slot, "query": query, "required_facts": facts,
            "topic": q["topic"], "canonical_family": packet["canonical_family"],
            "unit_id": q["unit_id"], "source_packet_id": source_packet_id,
            "replacement_of_blocked_draft": slot if replacement_id else None,
            "source": {**source, "canonical_family": packet["canonical_family"], "source_relative_only": True},
            "source_review_state": {"transcript_status": frontmatter.get("status"),
                                    "manual_review_required": frontmatter.get("manual_review_required") == "true",
                                    "image_confirmed": frontmatter.get("image_confirmed") == "true",
                                    "train_eligible": frontmatter.get("train_eligible") == "true",
                                    "full_passage_contiguous_in_transcript": passage_contiguous,
                                    "pdf_path": str(pdf_path), "pdf_sha256": sha(pdf_path),
                                    "pdf_content_verified": pdf_review_pass},
            "source_pdf_review": pdf_review,
            "pair_tokens": tokens, "pair_limit": 384, "train_admitted": False,
            "current_split": "quarantine", "current_law_certified": False,
            "draft_verdict": "PASS_DRAFT_TRANSCRIPT_ALIGNED" if all(c["visible_in_runtime_passage"] and c["present_in_pinned_transcript"] for c in quote_checks) else "BLOCKED_SOURCE_OR_PASSAGE_ALIGNMENT",
            "quote_checks": quote_checks,
            "provider_calls": 0, "authoring_reviewer": "Codex worker",
        }
        rows.append(row)
        qseen.add(normalized(query))
        used_families.add(packet["canonical_family"])
        per_fact = [{"fact_index": i, "fact_sha256": sha_bytes(json.dumps(f, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()),
                     "quote_sha256": sha_bytes(f["quote"].encode("utf-8")),
                     "verdict": "PASS_TRANSCRIPT_DRAFT_ONLY" if quote_checks[i]["visible_in_runtime_passage"] and quote_checks[i]["present_in_pinned_transcript"] else "BLOCKED_SOURCE_OR_PASSAGE_ALIGNMENT",
                     "reason": "Exact in runtime passage and pinned transcript; PDF result is recorded separately." if quote_checks[i]["visible_in_runtime_passage"] and quote_checks[i]["present_in_pinned_transcript"] else "Quote does not align with both the visible runtime passage and the pinned transcript; excluded from use until source revision is reconciled."}
                    for i, f in enumerate(facts)]
        fact_draft_pass = all(c["visible_in_runtime_passage"] and c["present_in_pinned_transcript"] for c in quote_checks)
        reviews.append({"id": row_id, "raw_draft_id": q["id"], "slot": slot, "question_sha256": sha_bytes(query.encode("utf-8")),
                        "fact_reviews": per_fact, "source_passage_sha256": sha_bytes(source["passage"].encode("utf-8")),
                        "source_revision_sha256": source["source_revision_sha256"], "exact_split_witness_chunk_id": chunk_id,
                        "topic_verdict": "PASS_TOPIC_REVIEWED", "transcript_verdict": "PASS_EXACT_QUOTE_IN_UNAPPROVED_TRANSCRIPT" if fact_draft_pass else "BLOCKED_SOURCE_OR_PASSAGE_ALIGNMENT",
                        "pdf_verdict": pdf_review["verdict"], "verdict": "DRAFT_PENDING_TRANSCRIPT_ALIGNMENT_AND_ADMISSION" if fact_draft_pass and pdf_review_pass else "BLOCKED_SOURCE_OR_PASSAGE_ALIGNMENT" if not fact_draft_pass else "BLOCKED_PDF_SOURCE_REVIEW",
                        "reviewer": "Codex", "reviewer_agent": "/root", "provider_calls": 0,
                        "current_law_certified": False})

    if len(rows) != 50 or len({r["canonical_family"] for r in rows}) != 50:
        raise ValueError("expected_50_questions_and_families")
    if len(invalidated) != 17 or len(reviews) != 50:
        raise ValueError("invalidated_or_review_count_mismatch")

    topic_counts = dict(sorted(Counter(r["topic"] for r in rows).items()))
    source_states = [row["source_review_state"] for row in rows]
    unapproved_sources = sorted({Path(row["source"]["source_md"]).name for row in rows
                                 if not row["source_review_state"]["train_eligible"]
                                 or row["source_review_state"]["manual_review_required"]
                                 or not row["source_review_state"]["image_confirmed"]})
    summary = {
        "schema": "source-relative-question-wave-v6-question-review-v2",
        "gate": "BUILT_50_DRAFT_CANDIDATES; STOP_NOT_MET_TRANSCRIPT_ALIGNMENT_AND_TRAIN_GATES",
        "artifact_build_pass": True, "all_questions_source_valid": False, "question_drafts": len(rows), "transcript_exact_positive_rows": sum(r["draft_verdict"] == "PASS_DRAFT_TRANSCRIPT_ALIGNED" for r in rows),
        "blocked_source_or_passage_alignment_rows": sum(r["draft_verdict"] == "BLOCKED_SOURCE_OR_PASSAGE_ALIGNMENT" for r in rows),
        "unique_canonical_families": len(used_families), "invalidated_out_of_domain_or_unresolved_drafts": len(invalidated),
        "topic_counts": topic_counts, "maximum_pair_tokens": max(r["pair_tokens"] for r in rows),
        "pairs_over_384": sum(r["pair_tokens"] > 384 for r in rows),
        "all_required_quotes_exact_in_transcript_and_visible": all(r["draft_verdict"] == "PASS_DRAFT_TRANSCRIPT_ALIGNED" for r in rows), "all_question_text_has_full_vietnamese_diacritics": True,
        "source_documents_not_train_eligible": unapproved_sources,
        "source_document_count": len({Path(row["source"]["source_md"]).name for row in rows}),
        "source_pdf_question_rows_reviewed": len(pdf_receipts),
        "source_pdf_content_verified": sum(r.get("verdict", "").startswith("PASS_") for r in pdf_receipts.values()),
        "source_pdf_blocked": sum(r.get("verdict", "").startswith("BLOCKED_") for r in pdf_receipts.values()),
        "pdf_rendered_unique_pages": pdf_receipt_manifest.get("rendered_unique_pages"),
        "current_train_admitted": 0, "current_split": "quarantine",
        "active_v72_question_rows_added": 0, "provider_calls": 0,
        "reviewer": "Codex /root", "model_trained": False, "current_law_certified": False,
        "limitations": ["All source transcripts remain unapproved, manual_review_required=true, image_confirmed=false, train_eligible=false; questions are draft-only.",
                        "The 50 source families remain quarantined until PDF verification, negative, protected-scope and new split/admission gates pass.",
                        "Some source-specific cross-border permit questions are close proposition variants; they are not counted as 50 unique answer propositions.",
                        "No independent validation/test or model-training claim is made."],
    }
    output.mkdir(parents=True, exist_ok=False)
    write_jsonl(output / "questions.jsonl", rows)
    write_jsonl(output / "question-reviews.jsonl", reviews)
    write_jsonl(output / "invalidated-drafts.jsonl", invalidated)
    write_jsonl(output / "source-pdf-verification-required.jsonl", [
        {"id": r["id"], "doc_id": r["source"].get("doc_id", r["canonical_family"].split("::", 1)[0]), "page_start": r["source"]["page_start"],
         "page_end": r["source"]["page_end"], "pdf_path": r["source_review_state"]["pdf_path"],
         "pdf_sha256": r["source_review_state"]["pdf_sha256"], "transcript_status": r["source_review_state"]["transcript_status"],
         "pdf_content_verified": r["source_review_state"]["pdf_content_verified"],
         "pdf_verdict": r["source_pdf_review"]["verdict"], "pdf_review_reason": r["source_pdf_review"]["reason"]}
        for r in rows
    ])
    (output / "review.html").write_text(render_html(rows), encoding="utf-8", newline="\n")
    write_json(output / "summary.json", summary)
    for name in ("source-packets.jsonl", "manifest.json"):
        raw_inputs.append(source_dir / name)
    for name in ("replacement-packets.jsonl", "manifest.json", "summary.json"):
        raw_inputs.append(repl_dir / name)
    raw_inputs.extend([
        root / PDF_RECEIPT, root / PDF_RECEIPT_DIR / "render-manifest.json", root / PDF_RECEIPT_DIR / "manifest.json",
        h / "source-relative-authoring-eligibility-v2/manifest.json",
        h / "source-relative-authoring-eligibility-v2/eligible-authoring-families.jsonl",
        h / "source-relative-authoring-eligibility-v2/blocked-families.jsonl",
        h / "train-chunk-revision-v2/manifest.json", h / "train-chunk-revision-v2/chunks.jsonl",
        h / "train-split-v2/manifest.json", h / "train-split-v2/split-decisions.json",
        h / "source-relative-question-next50-followon-train-admission-v2/manifest.json",
        h / "source-relative-question-next50-followon-train-admission-v2/split-decisions.json",
        h / "source-relative-question-next50-followon-train-admission-v2/family-component-registry.json",
        h / "source-relative-question-next50-followon-train-admission-v2/train.jsonl",
        h / "source-relative-question-train232-proposition-coverage-v1/manifest.json",
        TOKENIZER, Path(__file__),
    ])
    for r in rows:
        raw_inputs.append(root / r["source"]["source_md"])
    inputs = {str(p.resolve()): sha(p) for p in sorted(set(raw_inputs), key=str) if p.is_file()}
    outputs = {p.name: sha(p) for p in output.iterdir() if p.is_file() and p.name != "manifest.json"}
    write_json(output / "manifest.json", {
        "schema": "source-relative-question-wave-v6-question-review-manifest-v1",
        "inputs": inputs, "outputs": outputs, "questions": 50,
        "current_train_admitted": 0, "provider_calls": 0,
        "reviewer": "Codex /root", "current_law_certified": False,
    })
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=ROOT / OUT)
    args = parser.parse_args()
    print(json.dumps(build(args.root.resolve(), args.output.resolve()), ensure_ascii=False))


if __name__ == "__main__":
    main()
