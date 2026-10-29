"""Create a portable, hash-pinned Colab experiment from admitted amendment rows."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

H = Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
MODEL = 'cross-encoder/mmarco-mMiniLMv2-L12-H384-v1'
MODEL_REVISION = '1427fd652930e4ba29e8149678df786c240d8825'


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def flatten_train(rows: list[dict]) -> list[dict]:
    pairs = []
    for row in rows:
        if row.get('train_admitted') is not True or row.get('current_split') != 'train':
            raise ValueError('unadmitted_train_row:' + row['id'])
        positive = row['positive']
        passage = positive.get('passage')
        if not passage:
            raise ValueError('missing_positive_passage:' + row['id'])
        pairs.append({'query_id': row['id'], 'query': row['query'], 'passage': passage, 'label': 1.0})
        negatives = row['verified_negatives']
        distinct = set()
        for negative in negatives:
            if negative.get('label') != 'negative' or not (negative.get('verified_negative') is True or negative.get('verified') is True):
                raise ValueError('unverified_negative:' + row['id'])
            passage = negative.get('candidate_passage_visible') or negative.get('passage')
            if not passage:
                raise ValueError('missing_negative_passage:' + row['id'])
            distinct.add(' '.join(passage.split()).casefold())
            pairs.append({'query_id': row['id'], 'query': row['query'], 'passage': passage, 'label': 0.0})
        if len(distinct) < 2:
            raise ValueError('negative_deficit:' + row['id'])
    return pairs


RUNNER = r'''"""Portable training runner. Selection never reads locked_test.jsonl."""
import argparse, hashlib, importlib.metadata, json, math, random, time
from pathlib import Path

def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]

def verify(root):
    manifest = json.loads((root / "manifest.json").read_text())
    for name, digest in manifest["sha256"].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name
    return manifest

def metrics(model, cases):
    totals = {"mrr10": [], "ndcg10": [], "all_hit10": []}
    controls = []
    for case in cases:
        scores = model.predict([[case["query"], c["passage"]] for c in case["candidates"]], show_progress_bar=False).reshape(-1).tolist()
        ranked = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
        relevant = set(case["relevant_chunk_ids"])
        if not relevant:
            controls.append({"query_id": case["query_id"], "max_score": max(scores)})
            continue
        hits = [int(case["candidates"][i]["chunk_id"] in relevant) for i in ranked[:10]]
        totals["mrr10"].append(next((1/(i+1) for i,h in enumerate(hits) if h), 0))
        dcg = sum(h/math.log2(i+2) for i,h in enumerate(hits))
        ideal = sum(1/math.log2(i+2) for i in range(min(10,len(relevant))))
        totals["ndcg10"].append(dcg/ideal if ideal else 0)
        totals["all_hit10"].append(float(sum(hits) == len(relevant)))
    return {**{k:sum(v)/len(v) if v else 0 for k,v in totals.items()}, "evidence_cases":len(totals["mrr10"]), "controls":controls,
            "limitation":"Fixed 10-candidate pool; all-hit@10 is not discriminative. Unlabeled candidates are not certified negatives."}

def run(root, output):
    import torch
    from datasets import Dataset
    from sentence_transformers.cross_encoder import CrossEncoder, CrossEncoderTrainer, CrossEncoderTrainingArguments
    from sentence_transformers.cross_encoder.losses import BinaryCrossEntropyLoss
    manifest = verify(root)
    assert torch.cuda.is_available(), "Select GPU runtime"
    assert not output.exists(), "Use a fresh output directory; previous run is immutable"
    output.mkdir(parents=True)
    environment = {x:importlib.metadata.version(x) for x in ["torch","transformers","sentence-transformers","datasets","accelerate"]}
    (output/"environment.json").write_text(json.dumps(environment,indent=2))
    train = read(root/"train_pairs.jsonl")
    validation = read(root/"validation.jsonl")
    tokenizer = __import__("transformers").AutoTokenizer.from_pretrained(str(root/"tokenizer"))
    model_name = manifest["base_model"]
    def fresh():
        from transformers import set_seed
        set_seed(20261030)
        model = CrossEncoder(model_name, num_labels=1, max_length=384, revision=manifest["base_model_revision"])
        model.tokenizer = tokenizer
        return model
    baseline_model = fresh()
    baseline = metrics(baseline_model, validation)
    del baseline_model
    torch.cuda.empty_cache()
    history = []
    # Nested deterministic samples; same seed, initialization and epoch budget.
    query_ids = sorted({r["query_id"] for r in train}, key=lambda x:hashlib.sha256(("20261030:"+x).encode()).hexdigest())
    for size in [32,64,96]:
        selected = set(query_ids[:size])
        data = Dataset.from_list([{"sentence1":r["query"],"sentence2":r["passage"],"label":r["label"]} for r in train if r["query_id"] in selected])
        model = fresh()
        run_dir = output/f"n{size}"
        args = CrossEncoderTrainingArguments(output_dir=str(run_dir/"checkpoints"), num_train_epochs=2,
            per_device_train_batch_size=8, gradient_accumulation_steps=2, learning_rate=1e-5,
            warmup_ratio=0.1, fp16=True, seed=20261030, data_seed=20261030,
            save_strategy="epoch", logging_steps=10, report_to="none")
        trainer = CrossEncoderTrainer(model=model,args=args,train_dataset=data,loss=BinaryCrossEntropyLoss(model))
        trainer.train()
        # Evaluate each saved epoch checkpoint using validation only.
        for checkpoint in sorted((run_dir/"checkpoints").glob("checkpoint-*")):
            candidate = CrossEncoder(str(checkpoint),max_length=384)
            candidate.tokenizer = tokenizer
            score = metrics(candidate,validation)
            history.append({"train_queries":size,"checkpoint":str(checkpoint),"validation":score})
            del candidate
        del trainer,model
        torch.cuda.empty_cache()
        (output/"learning_curve.json").write_text(json.dumps({"baseline":baseline,"runs":history},indent=2))
    best = max(history,key=lambda x:(x["validation"]["mrr10"],x["validation"]["ndcg10"],-x["train_queries"]))
    # Predeclared validation gate. Historical evaluation has been inspected before;
    # the locked test is a reused regression set, not a pristine generalization test.
    accepted = best["validation"]["mrr10"] > baseline["mrr10"] and best["validation"]["ndcg10"] >= baseline["ndcg10"]-0.005
    decision = {"gate":"PASS_VALIDATION_IMPROVEMENT" if accepted else "STOP_NOT_MET_VALIDATION_IMPROVEMENT",
        "selected":best,"baseline":baseline,"test_opened":False,"production_promoted":False,
        "test_limitation":"Previously observed regression set; new independent test required for a new generalization claim"}
    (output/"selection.json").write_text(json.dumps(decision,indent=2))
    print(json.dumps(decision,indent=2))

def final_test(root, output):
    from sentence_transformers.cross_encoder import CrossEncoder
    verify(root)
    selection=json.loads((output/"selection.json").read_text())
    assert selection["gate"] == "PASS_VALIDATION_IMPROVEMENT", "No validation improvement; test remains locked"
    dest=output/"final_test.json"
    assert not dest.exists(), "Final test may run only once per experiment"
    model=CrossEncoder(selection["selected"]["checkpoint"],max_length=384)
    model.tokenizer=__import__("transformers").AutoTokenizer.from_pretrained(str(root/"tokenizer"))
    result={"gate":"FINAL_REGRESSION_RECORDED","metrics":metrics(model,read(root/"locked_test.jsonl")),"production_promoted":False}
    dest.write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))

def export_onnx(root, output):
    import subprocess, sys, numpy as np, torch, onnxruntime as ort
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    from onnxruntime.quantization import QuantType, quantize_dynamic
    verify(root)
    selection=json.loads((output/"selection.json").read_text())
    assert selection["gate"]=="PASS_VALIDATION_IMPROVEMENT", "Export requires validation improvement"
    dest=output/"export"
    assert not dest.exists(), "Export directory already exists"
    dest.mkdir()
    checkpoint=selection["selected"]["checkpoint"]
    subprocess.run([sys.executable,"-m","optimum.commands.optimum_cli","export","onnx","--model",checkpoint,
                    "--task","text-classification","--library-name","transformers",str(dest/"fp32")],check=True)
    source=dest/"fp32"/"model.onnx"
    quantize_dynamic(str(source),str(dest/"model-int8.onnx"),weight_type=QuantType.QInt8)
    tokenizer=AutoTokenizer.from_pretrained(str(root/"tokenizer"))
    model=AutoModelForSequenceClassification.from_pretrained(checkpoint).cpu().eval()
    sessions=[ort.InferenceSession(str(p),providers=["CPUExecutionProvider"]) for p in [source,dest/"model-int8.onnx"]]
    differences=[[],[]];agreements=[[],[]]
    for case in read(root/"validation.jsonl"):
        tokens=tokenizer([case["query"]]*len(case["candidates"]),[c["passage"] for c in case["candidates"]],padding=True,truncation=True,max_length=384,return_tensors="pt")
        with torch.no_grad():reference=model(**tokens).logits.numpy().reshape(-1)
        for i,session in enumerate(sessions):
            feed={v.name:tokens[v.name].numpy().astype(np.int64) for v in session.get_inputs()}
            actual=session.run(None,feed)[0].reshape(-1)
            differences[i].append(float(np.max(np.abs(reference-actual))))
            agreements[i].append(int(np.argmax(reference)==np.argmax(actual)))
    maximum=[max(v) for v in differences]
    top1=[sum(v)/len(v) for v in agreements]
    passed=maximum[0]<=0.001 and maximum[1]<=0.5 and top1[0]==1 and top1[1]>=0.95
    result={"gate":"PASS_EXPORT_PARITY" if passed else "STOP_NOT_MET_EXPORT_PARITY","max_logit_error":maximum,
            "top1_agreement":top1,"production_promoted":False,"resource_gate":"PENDING_TARGET_CPU_RAM_LATENCY"}
    (dest/"parity.json").write_text(json.dumps(result,indent=2))
    assert passed,result

if __name__ == "__main__":
    p=argparse.ArgumentParser();p.add_argument("--bundle",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--final-test",action="store_true");p.add_argument("--export-onnx",action="store_true");a=p.parse_args()
    assert not (a.final_test and a.export_onnx)
    (export_onnx if a.export_onnx else final_test if a.final_test else run)(a.bundle,a.output)
'''


def notebook() -> dict:
    cells = [
        ('markdown', '# Amendment reranker 96 — bounded experiment\nRun all trains and selects on validation only. Test stays locked. Existing dependencies are checked before training; no automatic pip upgrades.'),
        ('code', 'from google.colab import drive\ndrive.mount("/content/drive")\nfrom pathlib import Path\nimport json, subprocess, sys, importlib.metadata\nroots=list(Path("/content/drive/MyDrive").rglob("amendment-reranker-96-v1/manifest.json"))\nassert len(roots)==1, f"Expected one bundle, found {roots}"\nBUNDLE=roots[0].parent\nOUTPUT=BUNDLE.parent/"amendment-reranker-96-output-v1"\nprint(BUNDLE,OUTPUT)'),
        ('code', 'VENV=Path("/content/venvs/amendment-reranker")\nif not (VENV/"bin/python").exists():\n    subprocess.run([sys.executable,"-m","venv","--system-site-packages",str(VENV)],check=True)\nTRAIN_PY=str(VENV/"bin/python")\nsubprocess.run([TRAIN_PY,"-m","pip","install","--quiet","sentence-transformers==5.7.0","transformers==4.57.6","datasets==4.8.5","accelerate==1.14.0"],check=True)\nsubprocess.run([TRAIN_PY,"-c",\'import torch; from datasets import Dataset; from sentence_transformers.cross_encoder import CrossEncoder,CrossEncoderTrainer,CrossEncoderTrainingArguments; from sentence_transformers.cross_encoder.losses import BinaryCrossEntropyLoss; assert torch.cuda.is_available(), "Select GPU runtime"; print(torch.__version__,torch.cuda.get_device_name(0))\'],check=True)'),
        ('code', 'subprocess.run([TRAIN_PY,str(BUNDLE/"train.py"),"--bundle",str(BUNDLE),"--output",str(OUTPUT)],check=True)'),
        ('markdown', 'Read selection.json and learning_curve.json. STOP_NOT_MET means retain the base model. Final regression test is deliberately a separate command after selection. ONNX/INT8 export and parity remain a later acceptance gate; no production promotion occurs in this notebook.'),
    ]
    return {'nbformat':4,'nbformat_minor':5,'metadata':{'colab':{'name':'train_amendment_reranker_96.ipynb'},'kernelspec':{'display_name':'Python 3','name':'python3'}},'cells':[{'cell_type':kind,'metadata':{},'source':text.splitlines(True),**({'outputs':[],'execution_count':None} if kind=='code' else {})} for kind,text in cells]}


def build(root: Path, output: Path, tokenizer: Path) -> dict:
    if output.exists():
        raise FileExistsError(output)
    from tools.data.amendment_train_promotion import _verify_manifest, audit_promoted_dataset, _admission_content_issues
    from tools.data.amendment_train_readiness import audit_contract
    folders=['train-package-v3','dataset-contract-stage-v5','train-readiness-v8','baseline-package-v1','eval-rebind-v8','unfinetuned-baseline-v1','expansion-train-admission-v1']
    integrity=[issue for name in folders for issue in _verify_manifest(root,root/H/name)]
    if integrity:raise ValueError('input_manifest_integrity_failed:'+repr(integrity))
    contract=json.loads((root/H/'train-readiness-v8/contract.json').read_text(encoding='utf-8'))
    if not audit_contract(contract,root)['train_ready']:raise ValueError('readiness_reconstruction_failed')
    inputs = {'train':root/H/'train-package-v3/train.jsonl','dataset_gate':root/H/'dataset-contract-stage-v5/audit.json','readiness':root/H/'train-readiness-v8/audit.json', 'validation':root/H/'baseline-package-v1/validation.jsonl','test':root/H/'baseline-package-v1/test.jsonl'}
    dataset=json.loads(inputs['dataset_gate'].read_text(encoding='utf-8'))
    readiness=json.loads(inputs['readiness'].read_text(encoding='utf-8'))
    if dataset.get('passed') is not True or readiness.get('train_ready') is not True:
        raise ValueError('readiness_gate_failed')
    rows=load_rows(inputs['train']);pairs=flatten_train(rows)
    prior_split=json.loads((root/'reports/reranker-balanced-v1/P1-split-v3/split-decisions.json').read_text(encoding='utf-8'))
    baseline=json.loads((root/H/'unfinetuned-baseline-v1/result.json').read_text(encoding='utf-8'))
    admission=json.loads((root/H/'expansion-train-admission-v1/summary.json').read_text(encoding='utf-8'))
    audit=audit_promoted_dataset(train_rows=rows,validation_rows=load_rows(inputs['validation']),test_rows=load_rows(inputs['test']),
        eval_rows=load_rows(root/H/'eval-rebind-v8/candidate-pairs.jsonl'),baseline_result=baseline,
        split_by_chunk={r['chunk_id']:r for r in prior_split},admission=admission,manifests_reproducible=True,
        baseline_hash_matches=True,admission_content_issues=_admission_content_issues(rows,load_rows(root/H/'expansion-train-admission-v1/train-rows.jsonl')))
    if not audit['passed']:raise ValueError('dataset_reconstruction_failed:'+repr(audit['issues']))
    if len(rows)!=96 or len(load_rows(inputs['validation']))!=20 or len(load_rows(inputs['test']))!=30:
        raise ValueError('unexpected_split_counts')
    expected={r['tokenizer_sha256'] for r in rows}
    if expected!={sha(tokenizer/'tokenizer.json')}:
        raise ValueError('tokenizer_hash_mismatch')
    output.mkdir(parents=True)
    for name in ['train','validation','test']:
        shutil.copyfile(inputs[name],output/({'train':'train_provenance.jsonl','validation':'validation.jsonl','test':'locked_test.jsonl'}[name]))
    (output/'train_pairs.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in pairs),encoding='utf-8')
    (output/'train.py').write_text(RUNNER,encoding='utf-8')
    (output/'train_amendment_reranker_96.ipynb').write_text(json.dumps(notebook(),ensure_ascii=False,indent=2),encoding='utf-8')
    (output/'tokenizer').mkdir()
    for name in ['tokenizer.json','tokenizer_config.json','special_tokens_map.json','vocab.txt','sentencepiece.bpe.model','config.json']:
        if (tokenizer/name).is_file():shutil.copyfile(tokenizer/name,output/'tokenizer'/name)
    manifest={'schema':'amendment-colab-experiment-v1','base_model':MODEL,'base_model_revision':MODEL_REVISION,'train_queries':96,'train_pairs':len(pairs),'validation_queries':20,'locked_test_queries':30,'pair_max_length':384,'learning_curve_queries':[32,64,96],'epochs':2,'test_role':'previously_observed_regression','production_promoted':False,'inputs':{k:{'path':str(v),'sha256':sha(v)} for k,v in inputs.items()},'sha256':{str(p.relative_to(output)).replace('\\','/'):sha(p) for p in output.rglob('*') if p.is_file()}}
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    return manifest


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--output',type=Path,required=True);p.add_argument('--tokenizer',type=Path,default=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8'));a=p.parse_args();print(json.dumps(build(a.root.resolve(),a.output.resolve(),a.tokenizer),ensure_ascii=False,indent=2))
