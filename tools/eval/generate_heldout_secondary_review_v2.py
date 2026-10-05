"""Generate secondary-AI heldout drafts; explicitly not independent adjudication."""
import hashlib, importlib.util, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INV = ROOT / 'reports/calibrated-evidence-policy-v2/campaign-intake/heldout-source-inventory-v2.jsonl'
CORPUS = ROOT / 'data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl'
OUT = ROOT / 'reports/calibrated-evidence-policy-v2/campaign-intake/heldout-secondary-ai-drafts-v2.jsonl'
spec = importlib.util.spec_from_file_location('candidate_generator', Path(__file__).with_name('generate_gold_candidates_v2.py'))
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

def main():
    inventory = [json.loads(x) for x in INV.read_text(encoding='utf8').splitlines() if x.strip()]
    corpus = {json.loads(x)['chunk_id']: json.loads(x) for x in CORPUS.read_text(encoding='utf8').splitlines() if x.strip()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    existing = [] if not OUT.exists() else [json.loads(x) for x in OUT.read_text(encoding='utf8').splitlines() if x.strip()]
    done = {r['case_id'] for r in existing}
    with OUT.open('a', encoding='utf8') as out:
        for i, item in enumerate(inventory, 1):
            if item['heldout_id'] in done:
                continue
            source = corpus[item['chunk_id']]
            try:
                case = mod.call(source)
            except Exception as exc:
                case = {'query': '', 'required_intents': [], 'expected_facts': [], 'citations': [], 'case_type': 'generation_failed', 'generation_error': type(exc).__name__}
            case.update(case_id=item['heldout_id'], source_chunk_id=source['chunk_id'], source_doc_id=source['doc_id'], source_hash=hashlib.sha256(source['text'].encode()).hexdigest(), status='secondary_ai_not_independent', provenance='gemini-via-9router-secondary')
            out.write(json.dumps(case, ensure_ascii=False) + '\n'); out.flush()
            print({'completed': i, 'total': len(inventory)}, flush=True)

if __name__ == '__main__': main()
