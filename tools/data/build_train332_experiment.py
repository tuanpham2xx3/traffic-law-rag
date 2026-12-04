"""Export the frozen data, unchanged regression splits and a bounded runner."""
from __future__ import annotations
import hashlib,json,shutil
from pathlib import Path
from tools.data.amendment_colab_bundle import MODEL,MODEL_REVISION
from tools.data.amendment_train_promotion import _verify_manifest
ROOT=Path(__file__).resolve().parents[2]
H=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
DATA=ROOT/'reports/train332-freeze-v1'
OUT=ROOT/'reports/train332-colab-v2'
MODELS=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return [json.loads(s) for s in p.read_text(encoding='utf-8').splitlines() if s.strip()]
def run():
 if OUT.exists():raise FileExistsError(OUT)
 if _verify_manifest(ROOT,DATA):raise ValueError('frozen_dataset_manifest')
 train=rows(DATA/'train.jsonl');pairs=rows(DATA/'training-pairs.jsonl')
 val=rows(H/'baseline-package-v1/validation.jsonl');test=rows(H/'baseline-package-v1/test.jsonl')
 if len(train)!=332 or len(pairs)!=1041 or len(val)!=20 or len(test)!=30:raise ValueError('experiment_counts')
 train_queries={' '.join(r['query'].casefold().split()) for r in train}
 if train_queries & {' '.join(r['query'].casefold().split()) for r in [*val,*test]}:raise ValueError('eval_query_text_overlap')
 OUT.mkdir(parents=True);(OUT/'tokenizer').mkdir();(OUT/'baseline').mkdir()
 (OUT/'train_pairs.jsonl').write_bytes((DATA/'training-pairs.jsonl').read_bytes())
 for src,name in [(H/'baseline-package-v1/validation.jsonl','validation.jsonl'),(H/'baseline-package-v1/test.jsonl','locked_test.jsonl'),(ROOT/'tools/training/train332_experiment.py','train.py')]:shutil.copyfile(src,OUT/name)
 shutil.copyfile(ROOT/'tools/training/train332_acceptance.py',OUT/'train332_acceptance.py')
 shutil.copyfile(MODELS/'model-int8.onnx',OUT/'baseline/model-int8.onnx')
 for name in ['config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','sentencepiece.bpe.model']:
  shutil.copyfile(MODELS/name,OUT/'tokenizer'/name)
 cells=[('markdown','# TRAIN332 — corrected dataset experiment\nSame fixed20 validation and30 regression-test cases. The notebook does not certify production quality. Select GPU; keep output outside the bundle.'),
  ('code','from google.colab import drive\ndrive.mount("/content/drive")\nfrom pathlib import Path\nimport sys, subprocess\nfound=list(Path("/content/drive/MyDrive").rglob("train332-colab-v2/manifest.json"))\nassert len(found)==1, found\nBUNDLE=found[0].parent\nOUTPUT=BUNDLE.parent/"train332-experiment-output-v2"\nprint(BUNDLE, OUTPUT)'),
  ('code','VENV=Path("/content/venvs/train332")\nif not (VENV/"bin/python").exists():\n    subprocess.run([sys.executable,"-m","venv","--system-site-packages",str(VENV)],check=True)\nPY=str(VENV/"bin/python")\nsubprocess.run([PY,"-m","pip","install","--quiet","transformers==4.57.6","datasets==4.8.5","accelerate==1.13.0","onnxruntime>=1.25,<2"],check=True)'),
  ('code','subprocess.run([PY,str(BUNDLE/"train.py"),"--bundle",str(BUNDLE),"--output",str(OUTPUT)+"-preflight","--preflight-only"],check=True)'),
  ('code','subprocess.run([PY,str(BUNDLE/"train.py"),"--bundle",str(BUNDLE),"--output",str(OUTPUT)],check=True)'),
  ('markdown','Read decision.json. RETAIN_CURRENT_BASELINE means the experiment did not improve the acceptance metrics. Recall@10/@20 is non-discriminative with10-candidate pools. Production acceptance and export parity are separate gates.')]
 notebook={'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'name':'python3','display_name':'Python 3'}},'cells':[{'cell_type':kind,'metadata':{},'source':body.splitlines(True),**({'execution_count':None,'outputs':[]} if kind=='code' else {})} for kind,body in cells]}
 (OUT/'train332.ipynb').write_text(json.dumps(notebook,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 m={'schema':'train332-controlled-experiment-v1','base_model':MODEL,'base_model_revision':MODEL_REVISION,'seed':20261103,'epochs':2,'learning_rate':2e-5,'effective_batch_size':8,'train_queries':332,'train_pairs':1041,'validation_queries':20,'locked_test_queries':30,'evaluation_role':'previously_observed_fixed_pool_regression; not new blind gold','input_dataset_manifest_sha256':sha(DATA/'manifest.json'),'input_validation_sha256':sha(H/'baseline-package-v1/validation.jsonl'),'input_test_sha256':sha(H/'baseline-package-v1/test.jsonl'),'sha256':{str(p.relative_to(OUT)).replace('\\','/'):sha(p) for p in OUT.rglob('*') if p.is_file() and p.suffix!='.ipynb'},'notebook_template_sha256':sha(OUT/'train332.ipynb'),'model_trained':False,'production_promoted':False}
 (OUT/'manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps({'gate':'PASS_PORTABLE_CONTROLLED_EXPERIMENT_EXPORT','directory':str(OUT),'train_queries':332,'train_pairs':1041,'validation':20,'locked_test':30,'bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())},indent=2))
if __name__=='__main__':run()
