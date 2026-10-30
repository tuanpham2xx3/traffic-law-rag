import json
from pathlib import Path
import pytest
from tools.data.question_pool_worker_route import load_config, make_sender, make_client


def envfile(tmp_path,model="new-model",alias="actual-new"):
 p=tmp_path/"worker.env"
 p.write_text(f"QUESTION_POOL_WORKER_MODEL={model}\nQUESTION_POOL_WORKER_ACTUAL_MODELS={alias}\n",encoding="utf-8")
 return p


def transport(tmp_path,actual="actual-new",finish="stop",ok=True,missing=False):
 calls=[]
 def post(folder,prompt,name,**kwargs):
  calls.append(kwargs)
  if not missing:(Path(folder)/(name+".wire.json")).write_text(json.dumps({"model":actual,"choices":[{"finish_reason":finish}]}),encoding="utf-8")
  return {"ok":ok,"model":kwargs["model"],"response":{"value":123},"usage":{"total_tokens":7}}
 return post,calls


def test_config_missing_no_fallback(tmp_path):
 with pytest.raises(ValueError):load_config(tmp_path/"missing",environ={})


def test_env_change_forwards_request(tmp_path):
 p=envfile(tmp_path);cfg=load_config(p,environ={});post,calls=transport(tmp_path)
 r=make_sender(tmp_path,cfg,post)("hello","a")
 assert r["ok"] and r["response"]=={"value":123} and r["actual_model"]=="actual-new"
 assert calls==[{"model":"new-model","timeout_seconds":90}]
 p=envfile(tmp_path,"changed","different");post,calls=transport(tmp_path,"different")
 assert make_sender(tmp_path,load_config(p,environ={}),post)("hello","b")["ok"]
 assert calls[0]["model"]=="changed"


@pytest.mark.parametrize("alias,finish,ok,missing",[("old","stop",True,False),("actual-new","length",True,False),("actual-new","stop",False,False),("actual-new","stop",True,True)])
def test_route_failure_never_admits_response(tmp_path,alias,finish,ok,missing):
 cfg=load_config(envfile(tmp_path),environ={});post,_=transport(tmp_path,alias,finish,ok,missing)
 r=make_sender(tmp_path,cfg,post)("q","a")
 assert r["ok"] is False and "response" not in r
 assert r["error"]=="model_route_unverified"


def test_timeout_upper_bound(tmp_path):
 p=envfile(tmp_path);p.write_text(p.read_text()+"QUESTION_POOL_WORKER_TIMEOUT_SECONDS=91\n")
 with pytest.raises(ValueError):load_config(p,environ={})


def test_process_environment_override(tmp_path,monkeypatch):
 p=envfile(tmp_path);monkeypatch.setenv("QUESTION_POOL_WORKER_MODEL","process-model")
 assert load_config(p)["model"]=="process-model"
 assert load_config(p,environ={})["model"]=="new-model"


def test_client_receipt_payload_same_model(tmp_path):
 p=envfile(tmp_path);post,calls=transport(tmp_path)
 client=make_client(tmp_path/'raw',tmp_path,{"request_limit":5,"token_reservation_limit":100000,"authorization":"test"},env_file=p,post=post)
 r,name=client.request("query")
 request=json.loads((tmp_path/'raw'/(name+'.request.json')).read_text())
 assert r["ok"] and request["model"]==calls[0]["model"]=="new-model"


def test_actual_http_payload_uses_env_model(tmp_path,monkeypatch):
 from tools.data import question_pool_coverage_execution_v3_2 as api
 import urllib.request
 cfg=load_config(envfile(tmp_path),environ={});captured=[]
 class Response:
  def __enter__(self):return self
  def __exit__(self,*args):pass
  def read(self):return json.dumps({"model":"actual-new","choices":[{"finish_reason":"stop","message":{"content":"{\"value\":123}"}}]}).encode()
 def urlopen(request,timeout):
  captured.append((json.loads(request.data),timeout))
  return Response()
 monkeypatch.setattr(api,"load_router_key",lambda:"test-dummy-key")
 monkeypatch.setattr(urllib.request,"urlopen",urlopen)
 result=make_sender(tmp_path,cfg)("question","http")
 assert result["ok"] is True and result["response"]=={"value":123}
 assert captured[0][0]["model"]=="new-model" and captured[0][1]==90


def test_legacy_cli_rejected_before_provider(tmp_path):
 import subprocess,sys
 p=subprocess.run([sys.executable,"-m","tools.data.question_pool_worker_route","--legacy","historical-resume"],capture_output=True,text=True)
 assert p.returncode!=0 and "legacy_execution_disabled" in p.stderr
