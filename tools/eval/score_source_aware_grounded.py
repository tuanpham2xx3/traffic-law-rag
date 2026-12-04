"""Post-generation matched-edition scoring; no original-ID or legal-accuracy claim."""
import json
from pathlib import Path
from traffic_eval.gold_v2.core import load_cases
from tools.eval.final_grounded_shadow import verify
from tools.eval.final_grounded_score import score_rows
from tools.eval.proposition_shadow import read, sha, write
from tools.eval.prepare_source_aware_generation import ROOT
from tools.eval.run_source_aware_benchmark_daytona import files


def main():
    verify(ROOT)
    report = read(ROOT / 'report.json')
    if any(sha(ROOT/n) != h for n,h in report['provider_output_pins'].items()):
        raise ValueError('provider_output_drift')
    request = read(Path('reports/source-aware-retrieval-next-v1/source-aware-request.json'))
    paths = [files()['dev.yaml'], files()['validation.yaml']]
    for p, name in zip(paths, ('dev.yaml', 'validation.yaml'), strict=True):
        if sha(p) != request['input_pins'][name]: raise ValueError('matched_gold_drift')
    score = score_rows(report['rows'], load_cases(paths))
    score.update(gold_edition='pending_inspected_tt65_nd168_locator_v1', fresh_human_approval=False,
        selected_retrieval_arm='candidate_k', live_success_measured=False,
        evaluator_pins={str(p): sha(p) for p in paths + [ROOT/'report.json', Path(__file__),
            Path('tools/eval/final_grounded_score.py'), Path('traffic_eval/gold_v2/core.py')]})
    write(ROOT, 'matched-gold-score.json', score)
    print(json.dumps({k:v for k,v in score.items() if k not in ('rows', 'evaluator_pins')}))


if __name__ == '__main__': main()
