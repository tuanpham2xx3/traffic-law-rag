"""Assemble a source-relative next50 edition from hash-bound human/agent reviews.

This is an admission gate for a reviewed draft batch, not global TRAIN admission.
Candidate labels are consumed from explicit review artifacts, never inferred from
lexical scores. All original inputs are copied byte-for-byte into provenance.
"""
from __future__ import annotations

import argparse
from collections import Counter
import copy
import hashlib
import html
import json
import re
import shutil
from pathlib import Path

from tools.data.question_pilot50_gate import source_contains
from tools.data.question_pilot50_hardneg import load_verified_inputs
from tools.eval.verify_question_pilot50 import canonical_hash, digest

ROOT = Path(__file__).resolve().parents[2]
TMP = ROOT / "tmp/question-batch02"
DEFAULT_OUT = ROOT / "reports/unified37-question-next50-v2"
POOL_PATH = ROOT / "reports/unified37-question-pilot50-v1/source-pool.json"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def htext(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def body_key(text):
    """Triage identical prose with different leading item labels, not legal normalization."""
    text = re.sub(r"^\s*(?:\d+[.)]|[a-zđ][.)])\s*", "", text, count=1, flags=re.I)
    return re.sub(r"\s+", " ", text).strip().casefold()


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in rows), encoding="utf-8", newline="\n")


def readjl(path):
    """Read project JSONL revisions, including historical UTF-8 BOM files."""
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def no_corrupt_fields(q):
    fields = [q["query"]] + [x["text"] for x in q["required_facts"]]
    require(all("\ufffd" not in x for x in fields), "replacement_character:" + q["id"])
    require("?" not in q["query"].rstrip().rstrip("?"), "internal_question_mark:" + q["id"])
    require(all("?" not in f["text"] for f in q["required_facts"]), "fact_question_mark:" + q["id"])


class Sources:
    def __init__(self):
        self.pool, self.protected, self.tokenizer = load_verified_inputs(TMP)
        self.byid = {s["chunk_id"]: s for s in self.pool["candidate_units"]}
        self.checked = {}
        self.external_pins = {str(POOL_PATH.relative_to(ROOT)): digest(POOL_PATH)}
        self.tokenizer_hash = digest(Path(self.pool["runtime_tokenizer_path"]))

    def verify(self, chunk_id):
        if chunk_id in self.checked:
            return self.checked[chunk_id]
        s = self.byid[chunk_id]
        require(s["canonical_family"] not in self.protected and not set(s.get("component_families", [])) & self.protected,
                "protected_component:" + chunk_id)
        a = s["exact_split_admission"]
        require(a.get("train_admitted") is True and a.get("split", a.get("proposed_split")) == "train", "not_exact_train_admitted:" + chunk_id)
        require(s.get("selected37_exact_text_match") is True, "not_exact_selected_source:" + chunk_id)
        source_ok = False
        for pin in s.get("selected37_markdown_matches", []):
            p = Path(pin["markdown_path"])
            require(p.is_file() and digest(p) == pin["markdown_sha256"], "source_edition_drift:" + str(p))
            source_ok |= source_contains(p.read_text(encoding="utf-8-sig"), s["passage"])
            self.external_pins[str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)] = pin["markdown_sha256"]
        require(source_ok, "source_body_not_verified:" + chunk_id)
        w = s["split_witness"]
        wp = Path(w["path"])
        require(wp.is_file() and digest(wp) == w["sha256"], "split_witness_drift:" + chunk_id)
        data = json.loads(wp.read_text(encoding="utf-8-sig"))
        rows = data if isinstance(data, list) else data.get("decisions", [])
        matches = [x for x in rows if x.get("chunk_id") == chunk_id]
        require(len(matches) == 1, "split_witness_not_unique:" + chunk_id)
        row = matches[0]
        require(row.get("train_admitted") is True and row.get("split") == "train" and row.get("canonical_family") == s["canonical_family"] and row.get("source_group_id") == s["source_group"], "split_row_mismatch:" + chunk_id)
        self.external_pins[str(wp.relative_to(ROOT)) if wp.is_relative_to(ROOT) else str(wp)] = w["sha256"]
        self.checked[chunk_id] = s
        return s

    def candidate(self, chunk_id, query, passage, reviewed_context_sha256=None):
        s = self.verify(chunk_id)
        if passage not in (s["passage"], s.get("runtime_passage_proposed")):
            require(reviewed_context_sha256 == htext(passage), "runtime_passage_not_reviewed:" + chunk_id)
            require(source_contains(passage, s["passage"]), "reviewed_runtime_lost_source_body:" + chunk_id)
            # Explicit catalog reconstruction in a reviewed revision may prepend
            # a locator line. The remaining legal context must be contiguous in
            # the same exact hash-pinned selected source, not guessed metadata.
            locator, sep, legal = passage.partition("\n")
            require(bool(sep) and locator.startswith(s["doc_id"] + " | "), "reviewed_runtime_locator:" + chunk_id)
            require(any(source_contains(Path(pin["markdown_path"]).read_text(encoding="utf-8-sig"), legal) for pin in s["selected37_markdown_matches"]), "reviewed_runtime_legal_context_not_in_source:" + chunk_id)
        tokens = len(self.tokenizer.encode(query, passage).ids)
        require(tokens <= 384, "pair_token_overflow:" + chunk_id)
        return {"chunk_id": chunk_id, "doc_id": s["doc_id"], "canonical_family": s["canonical_family"],
                "source_group_id": s["source_group"], "source_content_hash": s["source_content_hash"],
                "source_revision_sha256": s.get("source_revision_sha256"), "source_eligibility": s.get("source_eligibility"),
                "source_document_frontmatter_status": s.get("source_document_frontmatter_status"),
                "page_start": s["page_start"], "page_end": s["page_end"],
                "split_witness": s["split_witness"], "exact_split_admission": s["exact_split_admission"],
                "selected37_markdown_matches": s["selected37_markdown_matches"],
                "passage": passage, "passage_sha256": htext(passage), "source_passage": s["passage"],
                "source_passage_sha256": htext(s["passage"]),
                "runtime_pair384": {"tokens": tokens, "max_length": 384, "tokenizer_sha256": self.tokenizer_hash, "entire_passage_visible": True}}


def load_reviews(packet_name, review_path, selected):
    pp = TMP / packet_name
    packets = readjl(pp)
    reviews = readjl(review_path)
    pmap, rmap = {x["question_id"]: x for x in packets}, {x["question_id"]: x for x in reviews}
    require(len(pmap) == len(packets) == len(rmap) == len(reviews), "duplicate_or_missing_packet_review")
    require(set(pmap) == set(rmap), "packet_review_question_set_mismatch")
    result = {}
    for qid, p in pmap.items():
        require(qid in selected, "review_not_selected:" + qid)
        raw = copy.deepcopy(p)
        ph = raw.pop("packet_sha256")
        require(canonical_hash(raw) == ph, "packet_hash_mismatch:" + qid)
        q = selected[qid]
        facts = [q["required_fact"]] if q.get("required_fact") else q["required_facts"]
        require(p["query"] == q["query"] and p["required_facts"] == facts and p["parent_question_sha256"] == canonical_hash(q), "packet_question_fact_binding:" + qid)
        r = rmap[qid]
        require(r["packet_sha256"] == ph and r["parent_question_sha256"] == canonical_hash(q), "review_binding:" + qid)
        if r.get("primary_review_file"):
            primary = TMP / r["primary_review_file"]
            require(primary.is_file() and digest(primary) == r.get("primary_review_file_sha256"), "primary_review_lineage:" + qid)
        require(r.get("provider_calls") == 0 and isinstance(r.get("provider_calls"), int) and r.get("reviewer", "").startswith("Codex "), "review_provenance:" + qid)
        cmap = {c["chunk_id"]: c for c in p["candidates"]}
        crmap = {c["chunk_id"]: c for c in r["candidate_reviews"]}
        require(len(cmap) == len(p["candidates"]) == len(crmap) == len(r["candidate_reviews"]) and set(cmap) == set(crmap), "candidate_review_set_mismatch:" + qid)
        for cid, c in cmap.items():
            cr = crmap[cid]
            require(htext(c["passage"]) == c["passage_sha256"] == cr["passage_sha256"], "candidate_passage_hash:" + qid + ":" + cid)
            require(cr["verdict"] in ("none", "partial", "full", "uncertain") and bool(cr.get("reason")), "candidate_verdict_schema:" + qid)
            if cr["verdict"] == "none":
                require(cr.get("supported_fact_indices") == [], "none_supports_fact:" + qid + ":" + cid)
        chosen = r["selected_negative_chunk_ids"]
        require(len(chosen) == len(set(chosen)) and len(chosen) >= 2, "negative_id_count:" + qid)
        keys = []
        for cid in chosen:
            require(cid in cmap and crmap[cid]["verdict"] == "none" and crmap[cid].get("supported_fact_indices") == [], "partial_or_unknown_selected_negative:" + qid + ":" + cid)
            keys.append(body_key(cmap[cid]["passage"]))
        require(len(keys) == len(set(keys)), "duplicate_negative_prose:" + qid)
        result[qid] = (p, r, pp, review_path)
    return result


def render_review(questions):
    esc = html.escape
    cards = []
    for q in questions:
        facts = "".join("<li>" + esc(f["text"]) + "<blockquote>" + esc(f["source_quote"]) + "</blockquote></li>" for f in q["required_facts"])
        passages = "".join(f'<details {"open" if c["label"] == "positive" else ""}><summary>{esc(c["label"])} · {esc(c["doc_id"])} · p.{c["page_start"]}–{c["page_end"]} · {c["runtime_pair384"]["tokens"]}/384</summary><pre>{esc(c["passage"])}</pre><p>{esc(c["review_reason"])}</p></details>' for c in q["candidates"])
        cards.append(f'<article><small>{esc(q["id"])} · {esc(q["topic"])}</small><h2>{esc(q["query"])}</h2><ol>{facts}</ol>{passages}</article>')
    return '<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>50 câu tiếp theo — source-relative</title><style>body{font:16px/1.6 system-ui,sans-serif;max-width:1100px;margin:auto;padding:24px;background:#f5f7fa;color:#172b3a}article{background:white;padding:24px;margin:24px 0;border:1px solid #cbd5df;border-radius:12px}h2{font-size:21px}pre,blockquote{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f5f7;padding:16px}summary{cursor:pointer;font-weight:600;padding:10px}small{color:#526579}details{border-top:1px solid #ddd}</style><h1>Lô 50 câu tiếp theo</h1><p>Đã rà nguồn, positive và negative; chỉ dùng theo nguồn đã khóa. Chưa được nhận vào TRAIN tổng và chưa chứng nhận hiệu lực hiện hành.</p>' + ''.join(cards) + '</html>\n'


def assemble(output, a_review, b_review):
    require(not output.exists(), "immutable_output_exists:" + str(output))
    for p in [a_review, b_review]:
        require(p.is_file(), "final_review_missing:" + str(p))
    qs_path = TMP / "accepted-positives-selected.jsonl"
    raw_questions = readjl(qs_path)
    require(len(raw_questions) == 50, "not_50_questions")
    selected = {q["id"]: q for q in raw_questions}
    require(len(selected) == 50, "duplicate_question_ids")
    reviews = load_reviews("negative-review-from-author-a-v2.jsonl", a_review, selected)
    reviews.update(load_reviews("negative-review-from-author-b-v2.jsonl", b_review, selected))
    require(set(reviews) == set(selected), "negative_review_coverage")
    sources = Sources()
    questions, ledger, inputs = [], [], {qs_path, TMP / "selection-ledger.json", POOL_PATH, a_review, b_review}
    for qid, authored in selected.items():
        af, rf = TMP / authored["_author_file"], TMP / authored["_review_file"]
        require(digest(af) == authored["_author_sha256"] and digest(rf) == authored["_review_sha256"], "positive_author_review_file_hash:" + qid)
        author_rows = [r for r in readjl(af) if r.get("id") == qid]
        expected = {k: v for k, v in authored.items() if not k.startswith("_")}
        require(any(r == expected for r in author_rows), "positive_author_row_binding:" + qid)
        positive_review = next(r for r in readjl(rf) if r.get("id") == qid)
        require(positive_review["verdict"] == "PASS" and positive_review["author_file_sha256"] == digest(af), "positive_review_not_pass:" + qid)
        p, r, pp, rp = reviews[qid]
        inputs.update([af, rf, pp, rp])
        if r.get("primary_review_file"):
            inputs.add(TMP / r["primary_review_file"])
        facts = copy.deepcopy(p["required_facts"])
        q = {k: authored.get(k) for k in ["id", "query", "intent", "topic", "style"]}
        q.update({"schema": "unified37-question-next50-source-relative-v1", "required_facts": facts,
                  "fact_revision_sha256": canonical_hash(facts), "parent_question_sha256": canonical_hash(authored),
                  "source_relative_only": True, "current_law_certified": False, "train_admitted": False,
                  "provider_calls": 0, "author": "Codex /root/" + ("batch02_author_a" if authored["_author_file"].startswith("author-a-") else "batch02_author_b"),
                  "positive_reviewer": positive_review["reviewer"], "negative_reviewer": r["reviewer"],
                  "positive_review_file_sha256": digest(rf), "negative_review_file_sha256": digest(rp),
                  "review_status": "source_positive_negative_token_review_pass", "candidates": []})
        no_corrupt_fields(q)
        src = sources.verify(authored["positive_chunk_id"])
        candidate_passages = [src["passage"], src.get("runtime_passage_proposed")]
        positive_passage = next((x for x in candidate_passages if x and htext(x) == positive_review.get("runtime_passage_sha256")), None)
        # Some old reviews pin body and proposed runtime separately; either exact
        # source-bound passage is supported, but never fabricate contextual text.
        if positive_passage is None:
            positive_passage = positive_review.get("runtime_passage")
            require(isinstance(positive_passage, str) and htext(positive_passage) == positive_review.get("runtime_passage_sha256"), "positive_runtime_hash_not_bound:" + qid)
        pc = sources.candidate(src["chunk_id"], q["query"], positive_passage, positive_review.get("runtime_passage_sha256"))
        require(all(source_contains(positive_passage, f["source_quote"]) for f in facts), "positive_quote_not_visible:" + qid)
        pc.update({"label": "positive", "supported_fact_indices": list(range(len(facts))), "reviewer": positive_review["reviewer"], "review_reason": positive_review["reason"]})
        q["candidates"].append(pc)
        cmap = {c["chunk_id"]: c for c in p["candidates"]}
        crmap = {c["chunk_id"]: c for c in r["candidate_reviews"]}
        for cid in r["selected_negative_chunk_ids"]:
            c = sources.candidate(cid, q["query"], cmap[cid]["passage"])
            require(c["passage_sha256"] == cmap[cid]["passage_sha256"], "negative_runtime_hash:" + qid)
            c.update({"label": "negative", "supported_fact_indices": [], "reviewer": r["reviewer"], "review_reason": crmap[cid]["reason"], "difficulty": "lexical_candidate_reviewed_zero_fact_support"})
            q["candidates"].append(c)
        for cid, cr in crmap.items():
            row = {"question_id": qid, "query": q["query"], "required_facts": facts, "fact_revision_sha256": q["fact_revision_sha256"],
                   "packet_sha256": p["packet_sha256"], "review_file_sha256": digest(rp), "reviewer": r["reviewer"],
                   "provider_calls": 0, "selected_negative": cid in r["selected_negative_chunk_ids"], "candidate": copy.deepcopy(cmap[cid]), "raw_review": copy.deepcopy(cr)}
            ledger.append(row)
        questions.append(q)
    norm_queries = [re.sub(r"\s+", " ", q["query"]).strip().casefold() for q in questions]
    require(len(set(norm_queries)) == 50, "duplicate_query")
    output.mkdir(parents=True)
    provenance = output / "provenance"
    provenance.mkdir()
    for optional in ["root-dispositions.jsonl", "prior-exact-positive-overlap.json", "negative-review-from-author-a.jsonl", "negative-review-from-author-b.jsonl", "negative-review-result-author-a-by-b-v3.jsonl", "negative-review-result-author-a-by-b-v2.jsonl", "negative-review-result-author-b-by-a-v2.jsonl", "negative-review-result-author-a-root-v4.jsonl", "negative-review-result-author-b-by-rootworker-v3.jsonl", "negative-review-result-author-a-by-b-v2.jsonl"]:
        p = TMP / optional
        if p.exists():
            inputs.add(p)
    copied = []
    for p in sorted(inputs):
        dest = provenance / p.name
        require(not dest.exists(), "provenance_filename_collision:" + str(p))
        shutil.copyfile(p, dest)
        copied.append({"original_path": str(p.relative_to(ROOT)), "path": str(dest.relative_to(output)), "sha256": digest(dest), "bytes": dest.stat().st_size})
    write_jsonl(output / "questions.jsonl", questions)
    write_jsonl(output / "candidate-label-ledger.jsonl", ledger)
    write_json(output / "provenance-index.json", copied)
    summary = {"schema": "unified37-question-next50-summary-v1", "gate": "PASS_NEXT50_SOURCE_LABEL_TOKEN_REVIEW", "questions": len(questions),
               "positive_pairs": 50, "negative_pairs": sum(len(q["candidates"]) - 1 for q in questions),
               "minimum_negatives_per_question": min(len(q["candidates"]) - 1 for q in questions),
               "maximum_pair_tokens": max(c["runtime_pair384"]["tokens"] for q in questions for c in q["candidates"]),
               "reviewed_candidate_pairs": len(ledger), "candidate_verdict_counts": dict(Counter(x["raw_review"]["verdict"] for x in ledger)),
               "positive_source_documents": dict(Counter(q["candidates"][0]["doc_id"] for q in questions)),
               "source_relative_only": True, "train_admitted": False, "current_law_certified": False, "provider_calls": 0,
               "test_question_contents_opened": False,
               "limitations": ["Semantic labels are Codex Silver judgments, not a guarantee of legal correctness.", "Exact current chunk TRAIN split witnesses do not themselves admit these new questions into global TRAIN.", "Lexical mining is not production retrieval; no model gain is claimed.", "Historical partial-review support indices are preserved verbatim in raw_review; selected negatives always support zero facts."]}
    write_json(output / "summary.json", summary)
    (output / "review.html").write_text(render_review(questions), encoding="utf-8", newline="\n")
    (output / "README.md").write_text("# Lô 50 câu tiếp theo\n\nGate: `" + summary["gate"] + "`.\n\n50 câu hỏi source-relative, " + str(summary["negative_pairs"]) + " negative đã review, tối thiểu " + str(summary["minimum_negatives_per_question"]) + " negative/câu; max " + str(summary["maximum_pair_tokens"]) + "/384 tokens.\n\nChưa được nhận vào TRAIN tổng; không chứng nhận hiệu lực hiện hành. Xem `review.html`, `questions.jsonl`, `candidate-label-ledger.jsonl` và provenance cho kiểm chứng.\n", encoding="utf-8", newline="\n")
    manifest = {"schema": "unified37-question-next50-manifest-v1", "gate": summary["gate"], "provider_calls": 0,
                "source_relative_only": True, "train_admitted": False,
                "external_source_pins": [{"path": p, "sha256": h} for p, h in sorted(sources.external_pins.items())],
                "tokenizer_sha256": sources.tokenizer_hash,
                "artifacts": [{"path": p.relative_to(output).as_posix(), "sha256": digest(p), "bytes": p.stat().st_size} for p in sorted(output.rglob("*")) if p.is_file()]}
    write_json(output / "manifest.json", manifest)
    verify_edition(output)
    return summary


def verify_edition(output):
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    for pin in manifest["artifacts"]:
        p = output / pin["path"]
        require(p.is_file() and digest(p) == pin["sha256"], "edition_artifact_drift:" + pin["path"])
    questions = readjl(output / "questions.jsonl")
    require(len(questions) == 50 and len({q["id"] for q in questions}) == 50, "edition_question_count")
    for q in questions:
        require(q.get("source_relative_only") is True and q.get("train_admitted") is False and q.get("current_law_certified") is False and q.get("provider_calls") == 0, "edition_scope_flags")
        require(q["fact_revision_sha256"] == canonical_hash(q["required_facts"]), "edition_fact_revision")
        no_corrupt_fields(q)
        neg = [c for c in q["candidates"] if c["label"] == "negative"]
        require(len(neg) >= 2 and len({body_key(c["passage"]) for c in neg}) == len(neg), "edition_negative_count_or_diversity")
        for c in q["candidates"]:
            require(htext(c["passage"]) == c["passage_sha256"] and c["runtime_pair384"]["tokens"] <= 384, "edition_passage_or_tokens")
            require(c["label"] != "negative" or c["supported_fact_indices"] == [], "edition_partial_as_negative")
    return {"gate": manifest["gate"], "verified_questions": 50, "artifact_hashes_verified": len(manifest["artifacts"])}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--a-review", type=Path, default=TMP / "negative-review-result-author-a-root-v5.jsonl")
    parser.add_argument("--b-review", type=Path, default=TMP / "negative-review-result-author-b-root-selection-v4.jsonl")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify_edition(args.output) if args.verify else assemble(args.output, args.a_review, args.b_review), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
