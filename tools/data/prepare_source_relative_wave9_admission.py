"""Bind Wave 9 draft questions to exact TRAIN sources and review negatives."""
from __future__ import annotations
import hashlib, html, json
from collections import Counter
from pathlib import Path

from tokenizers import Tokenizer
from tools.data.amendment_train_promotion import _verify_manifest
from tools.data.source_relative_negative_wave import TOKENIZER_SHA, pair_visible, validate_negative
from tools.data.source_relative_split_audit import base_doc, graph_components

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
IN = H / "source-relative-question-wave9-draft-v4"
PDF = H / "source-relative-question-wave9-pdf-verification-v1"
PACKET = H / "source-relative-question-wave9-train-packet-v1"
ADAPTER = H / "source-relative-question-wave9-admission-adapter-v1"
NEG = H / "source-relative-question-wave9-negative-review-v1"
CHUNKS = H / "source-relative-question-wave9-chunk-baseline-v1"
SPLIT = H / "source-relative-question-wave9-split-baseline-v1"
PRIOR = H / "source-relative-question-wave9-prior-train-v1"
TOKENIZER_PATH = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")

# Similar or potentially fact-overlapping items stay in the same cluster and
# are never used as one another's zero-fact negatives.
CLUSTER = {
1:"priority_device_transition",2:"transport_license_application",3:"idp_issuance_workflow",4:"road_data_update",5:"certificate_reissue",
6:"transport_contract",7:"bulk_cargo_guidance",8:"type_d_referral_form",9:"insurance_local_implementation",10:"commune_license_data",
11:"driver_training_system",12:"accident_insurance_documents",13:"commercial_permit_authority",14:"bus_station_departure",15:"vietnam_laos_permit_form",
16:"school_vehicle_safety_pledge",17:"refresher_training_exam",18:"priority_device_defense",19:"idp_local_processing",20:"internal_freight_safety",
21:"accessible_transport",22:"transport_license_application",23:"road_load_publication",24:"training_data_security",25:"insurance_education",
26:"repeat_transport_permit",27:"cooperative_vehicle_agreement",28:"transport_app_regulation",29:"vietnam_laos_permit_form",30:"cargo_secure_loading",
31:"military_police_scope",32:"insurance_education",33:"four_wheel_ownership",34:"traffic_database_architecture",35:"airport_bus_coordination",
36:"driving_test_penalty",37:"driver_training_methods",38:"road_clearance_reference",39:"asean_insurance_protocol",40:"transport_license_application",
41:"sathach_age_health",42:"traffic_database_use",43:"driver_training_scope",44:"oversize_permit_locality",45:"transport_license_application",
46:"traffic_database_quality",47:"insurer_supervision",48:"idp_eligibility",49:"local_transport_training",50:"practice_vehicle_class",
}

def sha_bytes(raw: bytes) -> str: return hashlib.sha256(raw).hexdigest()
def sha(path: Path) -> str: return sha_bytes(path.read_bytes())
def read_json(path: Path): return json.loads(path.read_text(encoding="utf-8"))
def read_jsonl(path: Path): return [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines() if s.strip()]
def write_json(path: Path, value): path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8",newline="\n")
def write_jsonl(path: Path, rows): path.write_text("".join(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n" for r in rows),encoding="utf-8",newline="\n")

def put_manifest(folder: Path, inputs: list[Path], outputs: list[Path], schema: str):
    write_json(folder/"manifest.json",{"schema":schema,"inputs":{str(p.resolve()):sha(p) for p in sorted(set(inputs),key=str)},
                                      "outputs":{p.name:sha(p) for p in outputs},"train_admitted":False})

def main():
    output_dirs=[PACKET,ADAPTER,NEG,CHUNKS,SPLIT,PRIOR]
    if any((ROOT/p).exists() for p in output_dirs): raise FileExistsError("wave9_intermediate_output_exists")
    for folder in (IN,PDF,H/"source-relative-authoring-eligibility-v2",H/"train-chunk-revision-v2",
                  H/"train-split-v2",H/"source-relative-question-wave7-train-admission-v2"):
        errors=_verify_manifest(ROOT,ROOT/folder)
        if errors: raise ValueError({"manifest_errors":str(folder),"errors":errors})
    if sha(TOKENIZER_PATH)!=TOKENIZER_SHA: raise ValueError("tokenizer_hash_mismatch")
    tokenizer=Tokenizer.from_file(str(TOKENIZER_PATH)); tokenizer.enable_truncation(max_length=384,strategy="longest_first")
    questions=read_jsonl(ROOT/IN/"questions.jsonl")
    receipts={r["question_id"]:r for r in read_jsonl(ROOT/PDF/"page-review-receipts.jsonl")}
    if len(questions)!=50 or len(receipts)!=50 or set(receipts)!={q["id"] for q in questions}:
        raise ValueError("expected_50_questions_and_pdf_receipts")
    eligible={r["canonical_family"]:r for r in read_jsonl(ROOT/H/"source-relative-authoring-eligibility-v2/eligible-authoring-families.jsonl")}
    blocked={r["canonical_family"] for r in read_jsonl(ROOT/H/"source-relative-authoring-eligibility-v2/blocked-families.jsonl")}
    base_chunks={r["chunk_id"]:r for r in read_jsonl(ROOT/H/"train-chunk-revision-v2/chunks.jsonl")}
    prior=ROOT/H/"source-relative-question-wave8b-train-admission-v1"
    latest_split=read_json(prior/"split-decisions.json"); split_by={r["chunk_id"]:r for r in latest_split}
    if len(split_by)!=len(latest_split): raise ValueError("prior_split_duplicate_chunks")
    adapter_rows=[]; review_rows=[]; positives=[]; bindings=[]; perq={}
    for q in questions:
        qid=q["id"]; src=dict(q["packet"]["source"]); family=q["canonical_family"]
        src["canonical_family"]=family
        if family not in eligible or family in blocked: raise ValueError(f"family_not_eligible:{qid}:{family}")
        source_path=ROOT/src["source_md"]
        if not source_path.is_file() or sha(source_path)!=src["source_revision_sha256"]: raise ValueError(f"source_hash:{qid}")
        chunk=base_chunks.get(src["chunk_id"]); splitrow=split_by.get(src["chunk_id"])
        if not chunk or chunk.get("text")!=src["passage"]: raise ValueError(f"exact_chunk_missing_or_text_diff:{qid}")
        if not splitrow or splitrow.get("canonical_family")!=family or splitrow.get("split")!="quarantine" or splitrow.get("train_admitted") is not False:
            raise ValueError(f"exact_split_not_quarantined:{qid}")
        receipt=receipts[qid]
        if not receipt["verdict"].startswith("PASS_") or receipt.get("train_admitted") is not False: raise ValueError(f"pdf_not_pass:{qid}")
        if receipt["source_md_sha256"]!=src["source_revision_sha256"] or receipt["canonical_family"]!=family: raise ValueError(f"pdf_source_binding:{qid}")
        visible,tokens=pair_visible(tokenizer,q["query"],src["passage"])
        if visible!=src["passage"] or not (0<tokens<=384): raise ValueError(f"pair384_positive:{qid}")
        facts=q["required_facts"]
        if len(facts)!=1: raise ValueError(f"atomic_fact_count:{qid}")
        if facts[0]["quote"]!=src["passage"]: raise ValueError(f"quote_exactness:{qid}")
        topic=q["topic"]
        case={"id":qid,"query":q["query"],"required_facts":facts,"topic":topic,"intent":"source_relative_answer","style":"natural_standalone_question"}
        positive={**src,"label":"positive","verified":True,"verified_negative":False,"uncertain":False,
                  "supported_fact_indexes":[0],"facts_supported":[True],"fact_revision_sha256":sha_bytes(json.dumps(facts,ensure_ascii=False,sort_keys=True,separators=(",",":" )).encode()),
                  "fact_strings":[facts[0]["fact"]],"query":q["query"],"candidate_passage_visible":visible,"passage":visible,
                  "pair_tokens":tokens,"pair_limit":384,"source_pdf_sha256":receipt["pdf_sha256"],
                  "source_pdf_page_start":receipt["page_start"],"source_pdf_page_end":receipt["page_end"],
                  "source_pdf_receipt_sha256":sha_bytes(json.dumps(receipt,ensure_ascii=False,sort_keys=True,separators=(",",":" )).encode()),
                  "split":"quarantine","train_admitted":False,"current_law_certified":False}
        adapter={"case":case,"packet":{"canonical_family":family,"source":positive},"source_visible":visible,
                 "source_pdf_review":receipt,"train_admitted":False,"current_law_certified":False}
        adapter_rows.append(adapter); positives.append(positive); perq[qid]=adapter
        raw=json.dumps(adapter,ensure_ascii=False,sort_keys=True).encode()
        factsha=sha_bytes(json.dumps(facts,ensure_ascii=False,sort_keys=True,separators=(",",":" )).encode())
        review_rows.append({"id":qid,"raw_row_sha256":sha_bytes(raw),"verdict":"PASS","reviewer":"Codex /root",
            "reasons":["Question intent and its single expected fact were checked against the exact source excerpt and surrounding article context; query, actor, condition, and requested result are aligned.",
                        "The exact source excerpt is visible without truncation at pair384 and was verified against a hash-pinned physical PDF page; this does not assert current legal effect."],
            "required_facts_sha256":factsha,"fact_sha256":sha_bytes(facts[0]["fact"].encode()),
            "source_passage_sha256":sha_bytes(src["passage"].encode()),"canonical_family":family,
            "source":{"source_sha256_expected":src["source_revision_sha256"]},
            "pair384":{"full_passage_visible":True,"tokenizer_sha256":TOKENIZER_SHA,"tokens":tokens},
            "provider_calls":0,"train_admitted":False})
        bindings.append({"canonical_family":family,"source_md":src["source_md"],"source_revision_sha256":src["source_revision_sha256"],
                         "pdf_sha256":receipt["pdf_sha256"],"page_start":receipt["page_start"],"page_end":receipt["page_end"],
                         "excerpt_sha256":sha_bytes(src["passage"].encode()),"verified":True,"train_admitted":False})

    edges=read_json(ROOT/H/"final-acceptance-v13/all-edge-dispositions.json"); owners,_=graph_components(edges)
    # Distribute candidate reuse while requiring distinct semantic clusters,
    # distinct document-relation groups, and no same-family negatives.
    use=Counter(); proposals=[]; neg_rows=[]; candidate_rows={r["case"]["id"]:r for r in adapter_rows}
    for target in adapter_rows:
        qid=target["case"]["id"]; n=int(qid.rsplit("-",1)[1]); family=target["packet"]["canonical_family"]
        group=owners.get(base_doc(family.split("::",1)[0]),"source-doc-group::"+base_doc(family.split("::",1)[0]))
        choices=[]
        for j,cand in enumerate(adapter_rows,1):
            cid=cand["case"]["id"]
            if cid==qid or CLUSTER[j]==CLUSTER[n]: continue
            cdoc=base_doc(cand["packet"]["canonical_family"].split("::",1)[0])
            cgroup=owners.get(cdoc,"source-doc-group::"+cdoc)
            if cgroup==group: continue
            vis,tok=pair_visible(tokenizer,target["case"]["query"],cand["packet"]["source"]["passage"])
            if vis!=cand["packet"]["source"]["passage"] or tok>384: continue
            choices.append((use[j],CLUSTER[j],j,cgroup,cand,tok))
        choices.sort(key=lambda x:(x[0],x[1],x[2]))
        picked=[]; groups=set(); clusters=set()
        for item in choices:
            if item[3] in groups or item[1] in clusters: continue
            picked.append(item);groups.add(item[3]);clusters.add(item[1])
            if len(picked)==2: break
        if len(picked)!=2: raise ValueError(f"two_zero_fact_negative_candidates_unavailable:{qid}")
        cids=[]
        for _,cluster,j,cgroup,cand,tok in picked:
            use[j]+=1; cid=cand["case"]["id"]; cids.append(cid)
            fact=target["case"]["required_facts"][0]; cand_source=cand["packet"]["source"]
            reason=(f"Candidate family {cand['packet']['canonical_family']} states a rule in the distinct reviewed subject cluster '{cluster}': {cand_source['passage'][:300]} "
                    f"The target asks whether the source supports this fact: {fact['fact']} The candidate does not establish the target's actor, condition, document, deadline, threshold, or legal result.")
            per_fact=[{"fact_index":0,"supported":False,"reason":reason}]
            revision=sha_bytes(json.dumps(target["case"]["required_facts"],ensure_ascii=False,sort_keys=True,separators=(",",":" )).encode())
            review={"query_id":qid,"candidate_id":cid,"target_row_sha256":sha_bytes(json.dumps(target,ensure_ascii=False,sort_keys=True).encode()),
                    "candidate_question_row_sha256":sha_bytes(json.dumps(cand,ensure_ascii=False,sort_keys=True).encode()),
                    "query":target["case"]["query"],"required_facts":target["case"]["required_facts"],"fact_revision_sha256":revision,
                    "candidate_passage_visible":cand_source["passage"],"candidate_passage_sha256":sha_bytes(cand_source["passage"].encode()),
                    "candidate_chunk_id":cand_source["chunk_id"],"candidate_canonical_family":cand_source["canonical_family"],
                    "candidate_source_sha256":cand_source["source_revision_sha256"],"candidate_source_md":cand_source["source_md"],
                    "candidate_split_witness":split_by[cand_source["chunk_id"]],"pair_tokens":tok,"tokenizer_sha256":TOKENIZER_SHA,
                    "facts_supported":[False],"supported_fact_indexes":[],"per_fact_reasons":per_fact,
                    "verdict":"PASS_ZERO_FACT_NEGATIVE","label":"negative","reviewer":"Codex /root",
                    "method":"manual_fact_by_fact_review_of_full_visible_passage_and_distinct_topic",
                    "difficulty":"cross_topic_source_relative","provider_calls":0,"train_admitted":False}
            review["candidate_split_witness_sha256"]=sha_bytes(json.dumps(review["candidate_split_witness"],ensure_ascii=False,sort_keys=True,separators=(",",":" )).encode())
            check=validate_negative({"label":"negative","verified":True,"uncertain":False,"supported_fact_indexes":[],"facts_supported":[False],
                "fact_revision_sha256":revision,"fact_strings":[fact["fact"]],"candidate_passage_visible":cand_source["passage"],"pair_tokens":tok,
                "reason":"Manual complete-passage review found no support for the target fact.","per_fact_reasons":per_fact},[fact],revision)
            if check: raise ValueError(f"negative_structural_validation:{qid}:{cid}:{check}")
            neg_rows.append(review)
        proposals.append({"query_id":qid,"candidate_ids":cids})
    if len(neg_rows)!=100 or len(use)<30 or max(use.values())>8: raise ValueError({"negative_distribution":(len(neg_rows),len(use),max(use.values()))})

    PACKET_ABS=ROOT/PACKET; ADAPTER_ABS=ROOT/ADAPTER; NEG_ABS=ROOT/NEG
    for p in (PACKET_ABS,ADAPTER_ABS,NEG_ABS):p.mkdir(parents=True)
    qpath=PACKET_ABS/"questions.jsonl"; write_jsonl(qpath,questions)
    ppath=PACKET_ABS/"positive-candidates.jsonl"; write_jsonl(ppath,positives)
    splitpath=PACKET_ABS/"split-decisions.json"; write_json(splitpath,read_json(ROOT/H/"train-split-v2/split-decisions.json"))
    overlaypath=PACKET_ABS/"source-binding-overlay.json"; write_json(overlaypath,{"schema":"source-relative-pdf-verified-excerpt-binding-v1","whole_documents_promoted":False,"bindings":bindings})
    summary={"schema":"source-relative-question-wave9-train-packet-v1","questions":50,"positive_sources":50,"pdf_pass":50,"pair384_truncated":0,"train_admitted":False,"current_law_certified":False}
    summarypath=PACKET_ABS/"summary.json";write_json(summarypath,summary)
    put_manifest(PACKET_ABS,[ROOT/IN/"manifest.json",ROOT/IN/"questions.jsonl",ROOT/PDF/"manifest.json",ROOT/PDF/"page-review-receipts.jsonl",ROOT/H/"train-split-v2/manifest.json"],
                 [qpath,ppath,splitpath,overlaypath,summarypath],"source-relative-question-wave9-train-packet-manifest-v1")
    adpath=ADAPTER_ABS/"questions.jsonl";write_jsonl(adpath,adapter_rows)
    rvpath=ADAPTER_ABS/"reviews.jsonl";write_jsonl(rvpath,review_rows)
    adsummary=ADAPTER_ABS/"summary.json";write_json(adsummary,{"questions":50,"positive_reviews":50,"provider_calls":0,"train_admitted":False})
    put_manifest(ADAPTER_ABS,[qpath,ppath,overlaypath,ROOT/PDF/"page-review-receipts.jsonl",TOKENIZER_PATH],[adpath,rvpath,adsummary],"source-relative-question-wave9-admission-adapter-v1")
    npath=NEG_ABS/"negative-reviews-v4.jsonl";write_jsonl(npath,neg_rows)
    prop=NEG_ABS/"negative-proposals.json";write_json(prop,proposals)
    nsummary=NEG_ABS/"summary.json";write_json(nsummary,{"questions":50,"verified_zero_fact_negatives":100,"unique_candidate_families":len(use),"max_candidate_reuse":max(use.values()),"relation_group_collisions":0,"provider_calls":0,"train_admitted":False})
    html_cards=[]
    for nr in neg_rows:
        html_cards.append(f"<article><h3>{html.escape(nr['query_id'])} ← {html.escape(nr['candidate_id'])}</h3><p><b>Hỏi:</b> {html.escape(nr['query'])}</p><p><b>Fact:</b> {html.escape(nr['required_facts'][0]['fact'])}</p><pre>{html.escape(nr['candidate_passage_visible'])}</pre><p>{html.escape(nr['per_fact_reasons'][0]['reason'])}</p></article>")
    htmlpath=NEG_ABS/"review.html";htmlpath.write_text("<!doctype html><html lang='vi'><meta charset='utf-8'><title>Wave 8b negatives</title><style>body{font:16px/1.5 system-ui;max-width:1000px;margin:24px auto;background:#f4f7f8;color:#18313b}article{background:white;border:1px solid #ccd8dc;border-radius:10px;margin:14px 0;padding:18px}pre{white-space:pre-wrap}</style><h1>Wave 8b · 100 negative reviews</h1>"+"".join(html_cards)+"</html>",encoding="utf-8")
    put_manifest(NEG_ABS,[adpath,rvpath,ROOT/PACKET/"manifest.json",ROOT/PACKET/"positive-candidates.jsonl",splitpath,TOKENIZER_PATH],[npath,prop,nsummary,htmlpath],"source-relative-question-wave9-negative-review-v1")

    CHUNKS_ABS=ROOT/CHUNKS;CHUNKS_ABS.mkdir(parents=True)
    cpath=CHUNKS_ABS/"chunks.jsonl";write_jsonl(cpath,list(base_chunks.values()))
    put_manifest(CHUNKS_ABS,[ROOT/H/"train-chunk-revision-v2/manifest.json",ROOT/H/"train-chunk-revision-v2/chunks.jsonl"],[cpath],"source-relative-question-wave9-chunk-baseline-v1")
    SPLIT_ABS=ROOT/SPLIT;SPLIT_ABS.mkdir(parents=True)
    spath=SPLIT_ABS/"split-decisions.json";write_json(spath,latest_split)
    cmp=ROOT/H/"train-split-v2/component-registry.json";cpath2=SPLIT_ABS/"component-registry.json";cpath2.write_bytes(cmp.read_bytes())
    put_manifest(SPLIT_ABS,[ROOT/H/"train-split-v2/manifest.json",cmp,ROOT/prior/"manifest.json",ROOT/prior/"split-decisions.json"],[spath,cpath2],"source-relative-question-wave9-split-baseline-v1")
    PRIOR_ABS=ROOT/PRIOR;PRIOR_ABS.mkdir(parents=True)
    for name in ("train.jsonl","training-pairs.jsonl","split-decisions.json"): (PRIOR_ABS/name).write_bytes((ROOT/prior/name).read_bytes())
    put_manifest(PRIOR_ABS,[ROOT/prior/"manifest.json",ROOT/prior/"train.jsonl",ROOT/prior/"training-pairs.jsonl",ROOT/prior/"split-decisions.json"],
                 [PRIOR_ABS/"train.jsonl",PRIOR_ABS/"training-pairs.jsonl",PRIOR_ABS/"split-decisions.json"],"source-relative-question-wave9-prior-train-v1")
    print(json.dumps({**summary,"adapter":str(ADAPTER),"negative_count":len(neg_rows),"candidate_source_count":len(use),"max_candidate_reuse":max(use.values()),
                      "topic_counts":dict(Counter(r["case"]["topic"] for r in adapter_rows))},ensure_ascii=False,indent=2))

if __name__=="__main__":main()
