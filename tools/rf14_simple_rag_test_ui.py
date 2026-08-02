"""Minimal loopback UI for manually testing a sandbox Gemini key with RAG."""
from __future__ import annotations
import html, json, subprocess, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs
from pathlib import Path
import httpx

ROOT=Path('/home/tuan/traffic-rag-rf14-sandbox'); ENV=ROOT/'secrets/production.env'; SUP=ROOT/'supervisor/supervisord.conf'; API='http://127.0.0.1:8014'; API_HOST='rf14-sandbox-api.example.test'; ORIGIN='https://rf14-sandbox-public.example.test'
PAGE='''<!doctype html><meta charset=utf-8><title>RAG Sandbox</title><style>body{font:16px system-ui;max-width:760px;margin:40px auto;padding:0 18px;background:#f7f8fa;color:#172033}p{color:#596276}input,textarea{width:100%;box-sizing:border-box;padding:12px;border:1px solid #c7ced9;border-radius:8px;font:inherit}textarea{height:80px}button{margin-top:10px;padding:10px 16px;border:0;border-radius:8px;background:#1458d4;color:white;font-weight:600}.chat{height:360px;overflow:auto;background:white;border:1px solid #dbe1ea;border-radius:10px;padding:14px}.m{white-space:pre-wrap;max-width:80%;padding:10px 12px;border-radius:10px;margin:8px 0}.u{background:#dce9ff;margin-left:auto}.a{background:#f0f2f5}.status{color:#596276;font-size:13px}</style><h1>RAG Sandbox Chat</h1><p>Local-only. Key is saved only to sandbox runtime env, never to repo or artifacts.</p><form id=keyForm><label>Gemini sandbox API key</label><input name=key type=password required maxlength=512><button>Save key and restart RAG</button></form><p id=status class=status>Configure a sandbox key, then chat.</p><div id=chat class=chat></div><form id=askForm><textarea name=q required placeholder="Hỏi một câu pháp luật giao thông..."></textarea><button>Send</button></form><script>const chat=document.querySelector('#chat'),status=document.querySelector('#status');const add=(x,c)=>{let d=document.createElement('div');d.className='m '+c;d.textContent=x;chat.append(d);chat.scrollTop=chat.scrollHeight};document.querySelector('#keyForm').onsubmit=async e=>{e.preventDefault();status.textContent='Saving and restarting...';let r=await fetch('/configure',{method:'POST',headers:{Accept:'application/json'},body:new URLSearchParams({key:e.target.key.value})});status.textContent=(await r.json()).message};document.querySelector('#askForm').onsubmit=async e=>{e.preventDefault();let q=e.target.q.value.trim();if(!q)return;add(q,'u');e.target.q.value='';status.textContent='RAG is processing...';let r=await fetch('/ask',{method:'POST',headers:{Accept:'application/json'},body:new URLSearchParams({q})});let j=await r.json();add(j.text,'a');status.textContent='Done'};</script>'''
def env_set(key,val):
 lines=ENV.read_text().splitlines(); found=False; out=[]
 for line in lines:
  if line.startswith(key+'='): out.append(key+'='+val); found=True
  else: out.append(line)
 if not found: out.append(key+'='+val)
 tmp=ENV.with_suffix('.tmp'); tmp.write_text('\n'.join(out)+'\n'); tmp.chmod(0o600); tmp.replace(ENV)
class H(BaseHTTPRequestHandler):
 def log_message(self,*a): pass
 def send_page(self,out=''):
  b=PAGE.replace('{out}',out).encode(); self.send_response(200);self.send_header('Content-Type','text/html;charset=utf-8');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def send_json(self,payload):
  b=json.dumps(payload,ensure_ascii=False).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_GET(self): self.send_page()
 def do_POST(self):
  n=int(self.headers.get('content-length','0')); f=parse_qs(self.rfile.read(n).decode());
  if self.path=='/configure':
   key=f.get('key',[''])[0].strip()
   if not key or len(key)>512 or any(x.isspace() for x in key): return self.send_page('<div id=out>Invalid key.</div>')
   env_set('GEMINI_PROVIDER','google_gemini');env_set('GEMINI_API_KEYS',key)
   subprocess.run([str(ROOT/'venv/bin/supervisorctl'),'-c',str(SUP),'restart','traffic-rag-api'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
   return self.send_json({'message':'Saved and restarted. You can chat now.'})
  q=f.get('q',[''])[0].strip()
  try:
   s=httpx.Client(); h={'Host':API_HOST,'Origin':ORIGIN}; created=s.post(API+'/v1/session',headers=h,json={'turnstile_token':'test-pass','action':'chat_session'},timeout=10); created.raise_for_status(); csrf=created.json().get('csrf_token'); cookie=s.cookies.get('__Host-traffic_rag_session');
   if not csrf or not cookie: raise RuntimeError('sandbox_session_missing')
   a=s.post(API+'/v1/ask',headers={**h,'X-CSRF-Token':csrf,'Cookie':'__Host-traffic_rag_session='+cookie},json={'message':q,'idempotency_key':'manual-ui-'+str(time.time_ns())},timeout=20); a.raise_for_status(); rid=a.json().get('request_id')
   if not rid: raise RuntimeError('ask_request_not_accepted')
   result={}
   for _ in range(120):
    result=s.get(API+'/v1/requests/'+rid,headers={**h,'Cookie':'__Host-traffic_rag_session='+cookie},timeout=10).json()
    if result.get('status') in {'completed','failed','rejected','cancelled'}: break
    time.sleep(.25)
   self.send_json({'text':json.dumps(result.get('result') or result,ensure_ascii=False,indent=2)})
  except Exception as e: self.send_json({'text':'Request failed: '+type(e).__name__})
def main():
 if not ENV.exists(): raise SystemExit('sandbox env missing')
 ThreadingHTTPServer(('127.0.0.1',8899),H).serve_forever()
if __name__=='__main__': main()
