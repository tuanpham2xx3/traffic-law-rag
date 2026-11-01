"""Hash-bound Codex visual context overlays; old table artifacts stay immutable."""
from collections import Counter
import json
from pathlib import Path
import re

from tools.data.unified37_tables import digest, load_jsonl


def record_hash(record):
    return digest(json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())


def apply_context(unit, receipt):
    raw = unit["raw_record"]
    cells = raw["source_cells"]
    numeric = {k: v for k, v in cells.items() if re.search(r"Price|Mức giá", k, re.I)}
    errors = []
    if record_hash(raw) != receipt["raw_record_sha256"]:
        errors.append("visual_raw_record_hash_mismatch")
    if list(cells) != receipt["headers"]:
        errors.append("visual_header_binding_mismatch")
    if numeric != receipt["numeric_cells"]:
        errors.append("visual_numeric_binding_mismatch")
    if not receipt.get("unit"):
        errors.append("visual_unit_missing")
    if not unit.get("source_pdf_identity_bound") or unit["pdf_binding"]["sha256"] != receipt["pdf_sha256"]:
        errors.append("visual_pdf_binding_mismatch")
    if raw["page_start"] != receipt["page"]:
        errors.append("visual_page_binding_mismatch")
    if not receipt.get("visual_images") or not receipt.get("caption"):
        errors.append("visual_context_evidence_missing")
    result = dict(unit, visual_context_receipt=receipt, raw_fact_sha256=record_hash(raw), blocked_reasons=errors,
                  source_relative_usable=not errors, train_admitted=False, current_law_certified=False,
                  new_visual_fidelity_verified=not errors, semantic_scope="exact reviewed source row with explicit fee context; not consolidated current law")
    if errors:
        return result
    statement = f"{raw['doc_id']}; {receipt['caption']}; PDF page {receipt['page']}; "
    category = receipt.get("category") or raw.get("category")
    if category:
        statement += f"category: {category}; "
    statement += f"subject: {raw['subject']}; "
    statement += "; ".join(f"{k}: {v if v else '[no ordinal printed; not zero]'}" for k, v in cells.items())
    statement += f"; unit for fee columns: {receipt['unit']}; notes: {receipt['notes']}"
    result["statement"] = statement
    return result


# Independently transcribed visible fee-column sequences, in source page order.
# These constants do not come from the inherited fact numeric fields.
EXPECTED = {
    ("08-VBHN-BTC-2023", 7): "680/540 510/420 570/460 570/460 400/320 290/240 540/430 350/280 400/320 400/320 350/280 460/370 540/430 400/320 350/280 430/350 570/460 290/190",
    ("08-VBHN-BTC-2023", 8): "290/190 570/460 570/460 400/320 710/710 850/850 1.130/1.130 1.410/1.410 2.110/2.110 2.390/2.390 2.810/2.810 3.510/3.510 3.790/3.790 4.210/4.210 4.910/4.910 5.610/5.610 540/140 550/170 580/220 600/270 630/330 710/420",
    ("08-VBHN-BTC-2023", 10): "910 560",
    ("TT-238-2016-TT-BTC", 5): "340/270 450/360 530/420 390/310 340/270 420/340 560/450 280/180 280/180 560/450 560/450 390/310 700/700 840/840 1.120/1.120 1.400/1.400 2.100/2.100 2.380/2.380 2.800/2.800 3.500/3.500 3.780/3.780 4.200/4.200",
    ("TT-238-2016-TT-BTC", 6): "4.900/4.900 5.600/5.600 530/130 540/160 570/210 590/260 620/320 700/410",
    ("TT-238-2016-TT-BTC", 7): "300 150 910 560 450",
    ("TT-55-2022-TT-BTC", 5): "510/420 610/490 570/460 680/540 510/420 570/460 570/460 400/320 290/240 540/430 350/280 400/320 400/320 350/280 460/370 540/430 400/320 350/280 430/350 570/460",
    ("TT-55-2022-TT-BTC", 6): "290/190 290/190 570/460 570/460 400/320 710/710 850/850 1.130/1.130 1.410/1.410 2.110/2.110 2.390/2.390 2.810/2.810 3.510/3.510 3.790/3.790 4.210/4.210 4.910/4.910 5.610/5.610 540/140 550/170",
    ("TT-55-2022-TT-BTC", 7): "580/220 600/270 630/330 710/420",
}

BIỂU2_NOTES = (
    "Giá trong Biểu 2 cho kiểm định thiết bị, xe máy chuyên dùng đang lưu hành. "
    "(*) Thể tích gầu được tính là thể tích của gầu lớn nhất. "
    "(**) Thiết bị nâng: chỉ kiểm định phần di chuyển thu 40%, chỉ phần nâng thu 60% mức giá Biểu 2. "
    "(***) Bình xi téc, bình nhiên liệu CNG/LPG có chu kỳ kiểm tra từ 1 năm trở lên: mức giá định kỳ hằng năm nhân số năm của chu kỳ. "
    "Thiết bị nhiều tính năng chỉ tính tính năng có mức giá cao nhất. "
    "Kiểm định lại cùng ngày miễn lần 1 và 2, từ lần 3 thu 50%; sau 01 đến hết 07 ngày thu 50%; sau 7 ngày tính như lần đầu, theo cách tính ngày nghỉ trong nguồn. "
    "Thiết bị chưa quy định: cơ quan có thẩm quyền thống nhất mức giá tương tự. Kiểm định giám định theo yêu cầu thỏa thuận không vượt quá 3 lần Biểu 2."
)


def build(bundle=Path("data/laws/unified37/v1")):
    target = bundle / "tables/fee-context-v1"
    output = bundle / "semantic/fee-context-units-v1.jsonl"
    if output.exists():
        raise FileExistsError(output)
    old = load_jsonl(bundle / "semantic/inherited-context-units-v1.jsonl")
    blocked = [u for u in old if not u["source_relative_usable"]]
    reviewed = {}
    receipts = []
    for (doc, page), expected in EXPECTED.items():
        selected = [u for u in blocked if u["raw_record"]["doc_id"] == doc and u["raw_record"]["page_start"] == page]
        if doc == "08-VBHN-BTC-2023" and page == 10:
            selected = selected[:2]  # damaged Biểu4 value is deliberately not recovered
        expected_rows = [s.split("/") for s in expected.split()]
        if len(expected_rows) != len(selected):
            raise ValueError("reviewed page sequence count mismatch")
        for index, (unit, values) in enumerate(zip(selected, expected_rows)):
            raw = unit["raw_record"]
            copied_pdf = bundle / unit["pdf_binding"]["path"]
            if digest(copied_pdf.read_bytes()) != unit["pdf_binding"]["sha256"]:
                raise ValueError("actual copied PDF hash mismatch")
            numeric = {k: v for k, v in raw["source_cells"].items() if re.search(r"Mức giá", k, re.I)}
            if list(numeric.values()) != values:
                raise ValueError("reviewed numeric sequence mismatch: " + raw["fact_id"])
            is_238_last = doc == "TT-238-2016-TT-BTC" and page == 7
            section = "Biểu 2 — Mức giá dịch vụ kiểm định an toàn kỹ thuật và bảo vệ môi trường đối với thiết bị, xe máy chuyên dùng đang lưu hành"
            unit_label = "1.000 đồng/xe" if doc == "08-VBHN-BTC-2023" else "1.000 đồng/chiếc"
            anchor = 6 if doc == "08-VBHN-BTC-2023" else 4
            note_page = 9 if doc == "08-VBHN-BTC-2023" else (6 if doc == "TT-238-2016-TT-BTC" else 7)
            notes = BIỂU2_NOTES
            category = raw.get("category")
            if not category:
                if doc == "08-VBHN-BTC-2023" and page == 7:
                    category = "I. Máy làm đất và vật liệu"
                elif doc == "TT-238-2016-TT-BTC" and page == 5:
                    category = "II. Xe, máy thiết bị gia cố nền móng, mặt đường"
                elif doc == "TT-238-2016-TT-BTC" and page == 6:
                    category = "VI. Các loại thiết bị nâng: cần trục, xe nâng, cần cẩu có sức nâng (**)"
                elif doc == "TT-55-2022-TT-BTC" and page == 5:
                    category = "I. Máy làm đất và vật liệu"
                elif doc == "TT-55-2022-TT-BTC" and page == 7:
                    category = "VII. Các loại xi téc, bình nhiên liệu CNG, LPG (***)"
            if is_238_last or (doc == "08-VBHN-BTC-2023" and page == 10):
                anchor = page; note_page = page; category = None
                if is_238_last and index < 2:
                    section = "III.1. Biểu 3a — Nội dung thẩm định thiết kế cải tạo"
                    unit_label = "1.000 đồng/chiếc"
                    notes = "Mức giá theo đúng hàng nội dung thẩm định thiết kế cải tạo của Biểu 3a; không lấy đơn vị của Biểu 3b hoặc Biểu 4."
                elif not is_238_last or index < 4:
                    section = "III.2. Biểu 3b — Nội dung nghiệm thu cải tạo"
                    unit_label = "1.000 đồng/xe"
                    notes = "Mức giá theo đúng hàng nghiệm thu cải tạo của Biểu 3b; không gộp caption hoặc ghi chú của Biểu 4."
                else:
                    section = "IV.1. Biểu 4 — Đánh giá, hiệu chuẩn thiết bị kiểm tra xe cơ giới"
                    unit_label = "1.000 đồng/thiết bị"
                    notes = "IV.2: Trường hợp phải sửa chữa, hiệu chỉnh và đánh giá/hiệu chuẩn lại theo các điều kiện nêu trong nguồn, giá đánh giá/hiệu chuẩn lại tính như Biểu 4."
            image_pages = sorted({page, anchor, note_page})
            if section.startswith("Biểu 2"):
                # Every continuation page was visually inspected, not only endpoint headers.
                image_pages = sorted(set(range(anchor, note_page + 1)))
            images = [target / "images" / f"{doc}-p{p}.png" for p in image_pages]
            if not all(p.is_file() for p in images):
                raise ValueError("missing actual visual image")
            receipt = dict(unit_id=raw["fact_id"], raw_record_sha256=record_hash(raw), pdf_sha256=unit["pdf_binding"]["sha256"], page=page,
                           headers=list(raw["source_cells"]), numeric_cells=numeric, expected_values_transcribed=values, caption=section, unit=unit_label,
                           category=category, notes=notes, reviewer="Codex /root/inventory37_tables", review_method="actual rendered local PDF pages visually inspected; fee-column numbers checked against independent printed sequence",
                           visual_images=[dict(path=str(p), sha256=digest(p.read_bytes())) for p in images],
                           context_pages=image_pages, blank_ordinal_disposition="source intentionally supplies no ordinal for category IV single row; blank retained, no value invented" if raw["source_cells"].get("TT") == "" else None)
            result = apply_context(unit, receipt)
            if not result["source_relative_usable"]:
                raise ValueError(result["blocked_reasons"])
            receipts.append(receipt)
            reviewed[raw["fact_id"]] = result
    units = []
    for old_unit in blocked:
        key = old_unit["raw_record"]["fact_id"]
        if key in reviewed:
            units.append(reviewed[key])
        else:
            reasons = list(old_unit["blocked_reasons"])
            if key == "08-VBHN-BTC-2023::p10::vision-table::row-003":
                reasons.append("current_pdf_amount_scan_damaged_not_resolved_by_other_editions")
            units.append(dict(old_unit, blocked_reasons=reasons, fee_context_disposition="not recovered; no new evidence sufficient"))
    def write(path, rows):
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    write(target / "visual-receipts.jsonl", receipts)
    write(output, units)
    summary = dict(prior_blocked=len(blocked), reviewed_recovered=len(receipts), remaining_blocked=sum(not u["source_relative_usable"] for u in units),
                   by_document=dict(Counter(r["unit_id"].split("::")[0] for r in receipts)), provider_calls=0, train_admitted=False, current_law_certified=False,
                   remaining_reasons=dict(Counter(reason for u in units if not u["source_relative_usable"] for reason in u["blocked_reasons"])),
                   scope="only formerly blocked inherited rows; historical437 usable retained separately; no complete source/PDF certification")
    (target / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
