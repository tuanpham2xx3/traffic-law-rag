"""Portable, bounded Torch experiment; locked test never selects a checkpoint."""
from __future__ import annotations
import argparse,gc,hashlib,importlib.metadata,json,math,random,time
from pathlib import Path

def read(p):return [json.loads(s) for s in p.read_text(encoding='utf-8').splitlines() if s.strip()]
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def verify(bundle):
 m=json.loads((bundle/'manifest.json').read_text(encoding='utf-8'))
 for name,h in m['sha256'].items():
  if hashlib.sha256((bundle/name).read_bytes()).hexdigest()!=h:raise ValueError('bundle_hash:'+name)
 return m

def load_base(m):
 from huggingface_hub import snapshot_download
 from transformers import AutoModelForSequenceClassification
 try:path=snapshot_download(m['base_model'],revision=m['base_model_revision'],local_files_only=True)
 except Exception:path=None
 if path is None or not any(Path(path).glob('*.safetensors')) and not any(Path(path).glob('pytorch_model*.bin')):
  path=snapshot_download(m['base_model'],revision=m['base_model_revision'],allow_patterns=['config.json','model.safetensors','pytorch_model.bin'])
 return AutoModelForSequenceClassification.from_pretrained(path,num_labels=1,local_files_only=True)

def preflight(bundle,m):
 import torch
 import onnxruntime as ort
 from transformers import AutoTokenizer
 from tokenizers import Tokenizer
 if not torch.cuda.is_available():raise RuntimeError('CUDA GPU runtime required for this bounded training run')
 versions={n:importlib.metadata.version(n) for n in ['torch','transformers','datasets','accelerate','onnxruntime']}
 tokenizer=AutoTokenizer.from_pretrained(bundle/'tokenizer',local_files_only=True)
 rust=Tokenizer.from_file(str(bundle/'tokenizer/tokenizer.json'));rust.no_truncation()
 probes=[('Xe máy vượt đèn đỏ bị xử lý thế nào?','Người điều khiển xe phải chấp hành tín hiệu đèn giao thông.'),('Giấy phép liên vận','Hồ sơ đề nghị cấp giấy phép.')]
 if any(tokenizer(q,p)['input_ids']!=rust.encode(q,p).ids for q,p in probes):raise ValueError('tokenizer_id_parity_failed')
 model=load_base(m).to('cuda').eval()
 with torch.inference_mode():
  sample=tokenizer([probes[0][0]],[probes[0][1]],return_tensors='pt').to('cuda');logits=model(**sample).logits
  if logits.shape!=(1,1) or not torch.isfinite(logits).all():raise ValueError('base_forward_shape_or_finiteness')
 del model;gc.collect();torch.cuda.empty_cache()
 session=ort.InferenceSession(str(bundle/'baseline/model-int8.onnx'),providers=['CPUExecutionProvider'])
 inputs=tokenizer([probes[0][0]],[probes[0][1]],return_tensors='np')
 output=session.run(None,{i.name:inputs[i.name] for i in session.get_inputs()})[0]
 if output.shape!=(1,1):raise ValueError('onnx_forward_shape')
 del session
 return tokenizer,{'gate':'PASS_DEPENDENCY_AND_MODEL_PREFLIGHT','versions':versions,'gpu':torch.cuda.get_device_name(0),'gpu_vram_gib':round(torch.cuda.get_device_properties(0).total_memory/2**30,2),'tokenizer_id_parity':True,'base_forward':True,'current_onnx_forward':True}

def metrics(cases,predict):
 totals={k:[] for k in ['MRR@10','nDCG@10','Recall@3','Recall@5','Recall@10','Recall@20','all_hit@3','all_hit@5','all_hit@10']};details=[];sizes=[]
 for case in cases:
  cs=case['candidates'];relevant=set(case['relevant_chunk_ids']);sizes.append(len(cs))
  start=time.perf_counter();scores=predict(case['query'],[c['passage'] for c in cs]);elapsed=time.perf_counter()-start
  order=sorted(range(len(cs)),key=lambda i:(-scores[i],i))
  if relevant:
   ranked=[cs[i]['chunk_id'] for i in order]
   hits=[int(k in relevant) for k in ranked]
   totals['MRR@10'].append(next((1/(i+1) for i,h in enumerate(hits[:10]) if h),0.0))
   ideal=sum(1/math.log2(i+2) for i in range(min(10,len(relevant))))
   totals['nDCG@10'].append(sum(h/math.log2(i+2) for i,h in enumerate(hits[:10]))/ideal if ideal else 0.0)
   for k in [3,5,10,20]:totals[f'Recall@{k}'].append(len(set(ranked[:k])&relevant)/len(relevant))
   for k in [3,5,10]:totals[f'all_hit@{k}'].append(float(relevant<=set(ranked[:k])))
  details.append({'id':case.get('query_id') or case.get('id'),'ranked_chunk_ids':[cs[i]['chunk_id'] for i in order],'elapsed_seconds':elapsed,'reference_count':len(relevant)})
 return {**{k:sum(v)/len(v) if v else None for k,v in totals.items()},'evidence_queries':len(totals['MRR@10']),'candidate_pool_min':min(sizes),'candidate_pool_max':max(sizes),'Recall@10_informative':max(sizes)>10,'Recall@20_informative':max(sizes)>20,'wrong_accept_measured':False,'latency_note':'Engine timings in this local experiment; not end-to-end serving latency.','details':details}

def torch_predict(model,tokenizer):
 import torch
 def predict(q,passages):
  model.eval();scores=[]
  for i in range(0,len(passages),4):
   ps=passages[i:i+4];batch=tokenizer([q]*len(ps),ps,padding=True,truncation=True,max_length=384,return_tensors='pt').to('cuda')
   with torch.inference_mode(),torch.autocast('cuda',dtype=torch.float16):scores.extend(model(**batch).logits.float().reshape(-1).cpu().tolist())
  return scores
 return predict

def onnx_predict(bundle,tokenizer):
 import onnxruntime as ort
 opts=ort.SessionOptions();opts.intra_op_num_threads=2;opts.inter_op_num_threads=1
 session=ort.InferenceSession(str(bundle/'baseline/model-int8.onnx'),sess_options=opts,providers=['CPUExecutionProvider'])
 def predict(q,passages):
  scores=[]
  for i in range(0,len(passages),4):
   ps=passages[i:i+4];batch=tokenizer([q]*len(ps),ps,padding=True,truncation=True,max_length=384,return_tensors='np')
   scores.extend(session.run(None,{x.name:batch[x.name] for x in session.get_inputs()})[0].reshape(-1).tolist())
  return scores
 return predict

def train(bundle,out,m,tokenizer,validation,batch_size):
 import torch
 from transformers import set_seed,get_linear_schedule_with_warmup
 from torch.utils.data import DataLoader
 set_seed(m['seed']);random.seed(m['seed']);model=load_base(m).to('cuda');model.gradient_checkpointing_enable()
 pairs=read(bundle/'train_pairs.jsonl');accum=8//batch_size
 def collate(items):
  encoded=tokenizer([x['query'] for x in items],[x['passage'] for x in items],padding=True,truncation=True,max_length=384,return_tensors='pt')
  return encoded,torch.tensor([x['label'] for x in items],dtype=torch.float32)
 generator=torch.Generator().manual_seed(m['seed']);loader=DataLoader(pairs,batch_size=batch_size,shuffle=True,collate_fn=collate,num_workers=0,generator=generator)
 optimizer=torch.optim.AdamW(model.parameters(),lr=m['learning_rate'],weight_decay=0.01)
 steps=math.ceil(len(loader)/accum)*m['epochs'];scheduler=get_linear_schedule_with_warmup(optimizer,int(steps*0.1),steps);scaler=torch.amp.GradScaler('cuda')
 history=[];optimizer.zero_grad(set_to_none=True)
 for epoch in range(1,m['epochs']+1):
  model.train();losses=[];started=time.perf_counter()
  for i,(encoded,labels) in enumerate(loader,1):
   encoded={k:v.to('cuda') for k,v in encoded.items()};labels=labels.to('cuda')
   with torch.autocast('cuda',dtype=torch.float16):logits=model(**encoded).logits.float().reshape(-1);loss=torch.nn.functional.binary_cross_entropy_with_logits(logits,labels)
   if not torch.isfinite(loss):raise ValueError('nonfinite_training_loss')
   scaler.scale(loss/accum).backward();losses.append(float(loss.detach().cpu()))
   if i%accum==0 or i==len(loader):
    scaler.unscale_(optimizer);torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);scaler.step(optimizer);scaler.update();scheduler.step();optimizer.zero_grad(set_to_none=True)
   if i%50==0:print(json.dumps({'phase':'train','epoch':epoch,'batch':i,'batches':len(loader),'mean_loss':sum(losses)/len(losses)}),flush=True)
  checkpoint=out/f'checkpoint-epoch{epoch}';model.save_pretrained(checkpoint);tokenizer.save_pretrained(checkpoint)
  result=metrics(validation,torch_predict(model,tokenizer));history.append({'epoch':epoch,'checkpoint':checkpoint.name,'mean_train_loss':sum(losses)/len(losses),'train_seconds':time.perf_counter()-started,'validation':result})
  write(out/'history.json',history);print(json.dumps({'phase':'epoch_complete','epoch':epoch,'validation_MRR@10':result['MRR@10'],'validation_nDCG@10':result['nDCG@10']}),flush=True)
 del model,optimizer,loader;gc.collect();torch.cuda.empty_cache()
 return history

def run(bundle,out,only_preflight=False):
 import torch
 from transformers import AutoModelForSequenceClassification,set_seed
 if out.exists():raise FileExistsError(out)
 m=verify(bundle);out.mkdir(parents=True);tokenizer,env=preflight(bundle,m);write(out/'environment.json',env)
 if only_preflight:print(json.dumps(env,indent=2));return
 validation=read(bundle/'validation.jsonl');test=read(bundle/'locked_test.jsonl')
 baseline=onnx_predict(bundle,tokenizer)
 baseline_val=metrics(validation,baseline);baseline_test=metrics(test,baseline)
 write(out/'baseline.json',{'validation':baseline_val,'locked_test':baseline_test,'model_sha256':m['sha256']['baseline/model-int8.onnx']})
 del baseline;gc.collect()
 print(json.dumps({'phase':'baseline_complete','validation_MRR@10':baseline_val['MRR@10'],'locked_test_MRR@10':baseline_test['MRR@10']}),flush=True)
 history=None;attempts=[]
 for batch_size in [2,1]:
  attempt=out/f'attempt-batch{batch_size}';attempt.mkdir()
  try:history=train(bundle,attempt,m,tokenizer,validation,batch_size);attempts.append({'batch_size':batch_size,'status':'PASS','effective_batch_size':8});break
  except torch.OutOfMemoryError:
   attempts.append({'batch_size':batch_size,'status':'CUDA_OOM','effective_batch_size':8});gc.collect();torch.cuda.empty_cache()
 write(out/'training-attempts.json',attempts)
 if history is None:raise RuntimeError('CUDA_OOM_at_batch1; external_larger_GPU_required')
 chosen=max(history,key=lambda h:(h['validation']['MRR@10'],h['validation']['nDCG@10'],-h['epoch']))
 chosen_path=attempt/chosen['checkpoint'];model=AutoModelForSequenceClassification.from_pretrained(chosen_path,local_files_only=True).to('cuda')
 candidate_test=metrics(test,torch_predict(model,tokenizer));write(out/'candidate-locked-test.json',candidate_test)
 from train332_acceptance import decide
 acceptance=decide(baseline_val,chosen['validation'],baseline_test,candidate_test)
 decision={'gate':acceptance['gate'],'acceptance':acceptance,'checkpoint':str(chosen_path.relative_to(out)),'selected_using':'validation MRR@10 then nDCG@10; locked test not used for selection','baseline_validation':{k:v for k,v in baseline_val.items() if k!='details'},'chosen_validation':{k:v for k,v in chosen['validation'].items() if k!='details'},'baseline_locked_test':{k:v for k,v in baseline_test.items() if k!='details'},'candidate_locked_test':{k:v for k,v in candidate_test.items() if k!='details'},'production_promoted':False,'model_trained':True,'limitations':['Previously observed20-validation/30-test regression set; not a new blind benchmark.','10-candidate pools make Recall@10/@20 and all-hit@10 non-discriminative.','Serving guards, wrong-accepts, full-pool recall and ONNX parity require separate acceptance.'],'seed':m['seed'],'epochs':m['epochs'],'training_pairs':m['train_pairs']}
 write(out/'decision.json',decision)
 write(out/'manifest.json',{'bundle_manifest_sha256':hashlib.sha256((bundle/'manifest.json').read_bytes()).hexdigest(),'sha256':{str(p.relative_to(out)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file()},'model_trained':True,'production_promoted':False})
 print(json.dumps(decision,indent=2),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--bundle',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--preflight-only',action='store_true');a=p.parse_args();run(a.bundle.resolve(),a.output.resolve(),a.preflight_only)
