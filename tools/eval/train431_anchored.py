"""One bounded S431 anchoring experiment; imports the immutable bundle scorer."""
import argparse
import importlib.util
import json
import math
import random
import time
from pathlib import Path

CONFIG = dict(seed=20261105, epochs=2, learning_rate=2e-5, max_length=384,
              batch_size=4, gradient_accumulation=2, anchoring_weight=0.1)


def load_core(bundle):
    spec = importlib.util.spec_from_file_location('frozen_core', bundle / 'train431_learning_curve.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.verify_bundle(bundle)
    return module


def select(core, baseline, runs):
    # The existing policy remains authoritative; additionally require zero coverage loss.
    eligible = [r for r in runs if r['metrics']['macro']['all_fact_coverage10'] >=
                baseline['macro']['all_fact_coverage10']]
    decision = core.choose_validation_winner(baseline, eligible)
    if decision['decision'] == 'RETAIN_BASELINE':
        decision['decision'] = 'RETAIN_BASELINE_FINAL'
    return dict(decision, locked_test_read=False, model_promoted=False,
                test_open_authorized=False)


def run(bundle, output):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    core = load_core(bundle)
    if output.exists():
        raise FileExistsError(output)
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA_REQUIRED')
    output.mkdir(parents=True)
    core._write_json(output / 'contract.json', dict(schema='train431-anchoring-contract-v1',
        config=CONFIG, bundle_manifest_sha256=core.sha256_file(bundle / 'manifest.json'),
        objective='BCE(student,label) + 0.1*MSE(student_logit, frozen_base_logit)',
        rationale='Fixed conservative pilot coefficient; not selected by validation search',
        locked_test_read=False, maximum_optimizer_epochs=2))
    random.seed(CONFIG['seed'])
    torch.manual_seed(CONFIG['seed'])
    torch.cuda.manual_seed_all(CONFIG['seed'])
    tokenizer = AutoTokenizer.from_pretrained(bundle / 'tokenizer', local_files_only=True)
    rows = core.read_subset(bundle, 'S431')
    validation = core.read_jsonl(bundle / 'validation.jsonl')
    roles = core.read_jsonl(bundle / 'validation-roles.jsonl')
    model = AutoModelForSequenceClassification.from_pretrained(bundle / 'base-model', local_files_only=True).cuda()
    model.eval()
    teacher = []
    with torch.no_grad():
        for start in range(0, len(rows), CONFIG['batch_size']):
            batch = rows[start:start + CONFIG['batch_size']]
            encoded = tokenizer([r['query'] for r in batch], [r['passage'] for r in batch],
                padding=True, truncation=True, max_length=384, return_tensors='pt').to('cuda')
            teacher.extend(model(**encoded).logits.reshape(-1).float().cpu().tolist())
    if len(teacher) != 1349 or not all(math.isfinite(x) for x in teacher):
        raise ValueError('teacher_cache_invalid')
    cache = [dict(pair_id=r['pair_id'], label=r['label'], logit=t,
                  visible_passage_sha256=r['visible_passage_sha256']) for r, t in zip(rows, teacher)]
    core._write_json(output / 'teacher-cache.json', dict(rows=cache, optimizer_steps=0,
        train_sha256=core.sha256_file(bundle / 'S431/train-pairs.jsonl'), locked_test_read=False))

    def evaluate(name):
        model.eval()
        scores = core.predict_validation(model, tokenizer, validation, CONFIG, 'cuda')
        target = output / name
        target.mkdir()
        (target / 'validation-scores.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n'
            for r in core.score_rows(validation, scores)), encoding='utf-8')
        return core.score_validation(validation, scores, roles)

    baseline = evaluate('baseline')
    optimizer = torch.optim.AdamW(model.parameters(), lr=CONFIG['learning_rate'])
    runs = []
    steps = 0
    for epoch in (1, 2):
        model.train()
        order = list(range(len(rows)))
        random.Random(CONFIG['seed'] + epoch).shuffle(order)
        optimizer.zero_grad(set_to_none=True)
        logs = []
        started = time.perf_counter()
        batches = list(range(0, len(order), CONFIG['batch_size']))
        for number, start in enumerate(batches):
            indices = order[start:start + CONFIG['batch_size']]
            batch = [rows[i] for i in indices]
            encoded = tokenizer([r['query'] for r in batch], [r['passage'] for r in batch],
                padding=True, truncation=True, max_length=384, return_tensors='pt').to('cuda')
            logits = model(**encoded).logits.reshape(-1).float()
            labels = torch.tensor([r['label'] for r in batch], device='cuda', dtype=torch.float32)
            targets = torch.tensor([teacher[i] for i in indices], device='cuda')
            bce = torch.nn.functional.binary_cross_entropy_with_logits(logits, labels)
            anchor = torch.nn.functional.mse_loss(logits, targets)
            loss = bce + CONFIG['anchoring_weight'] * anchor
            if not torch.isfinite(loss):
                raise ValueError('nonfinite_loss')
            # Correct final partial accumulation window rather than halving its gradient.
            window = min(2, len(batches) - (number // 2) * 2)
            (loss / window).backward()
            if (number + 1) % 2 == 0 or number + 1 == len(batches):
                norm = torch.nn.utils.clip_grad_norm_(model.parameters(), float('inf'), error_if_nonfinite=True)
                optimizer.step()
                steps += 1
                optimizer.zero_grad(set_to_none=True)
                logs.append(dict(step=steps, bce=float(bce.detach()), anchor=float(anchor.detach()),
                    total=float(loss.detach()), gradient_norm=float(norm), examples_processed=start + len(batch)))
        name = f'S431-anchor-epoch{epoch}'
        metrics = evaluate(name)
        checkpoint = output / name / 'checkpoint'
        model.save_pretrained(checkpoint, safe_serialization=True)
        tokenizer.save_pretrained(checkpoint)
        summary = dict(run_id=name, epoch=epoch, train_query_count=431, metrics=metrics,
            optimizer_steps=steps, elapsed_seconds=time.perf_counter()-started, logs=logs,
            checkpoint_sha256={p.name:core.sha256_file(p) for p in checkpoint.iterdir() if p.is_file()})
        core._write_json(output / name / 'summary.json', summary)
        runs.append(summary)
        print(name, metrics['macro'], flush=True)
    core._write_json(output / 'runs.json', dict(baseline=baseline, runs=runs, config=CONFIG,
        locked_test_read=False, bundle_manifest_sha256=core.sha256_file(bundle/'manifest.json')))
    decision = select(core, baseline, runs)
    decision['runs_sha256'] = core.sha256_file(output/'runs.json')
    core._write_json(output/'selection.json', decision)
    print(json.dumps(decision, indent=2), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.bundle, args.output)
