"""Portable training runner. Selection never reads locked_test.jsonl."""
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
