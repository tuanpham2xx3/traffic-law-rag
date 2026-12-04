$db = Join-Path $env:APPDATA '9router/db/data.sqlite'
$key = py -c 'import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); print(c.execute("select apiKey from apiKeys where isActive=1 order by createdAt desc limit 1").fetchone()[0])' $db
$env:PYTHONPATH='backend'
$env:TRAFFIC_RAG_APP_MODE='demo_ip'
$env:TRAFFIC_RAG_DEMO_IDENTITY_SECRET='claim-phase-demo-secret-20261007-abcdef'
$env:TRAFFIC_RAG_SESSION_SECRET='claim-phase-session-secret-20261007-abcdef'
$env:TRAFFIC_RAG_CORPUS_DIR='.local/corpus/corpus/current'
$env:TRAFFIC_RAG_API_HOSTS='127.0.0.1'
$env:GEMINI_PROVIDER='antigravity'
$env:GEMINI_PRIMARY_MODEL='ag/gemini-3.7-flash-high'
$env:GEMINI_ANTIGRAVITY_BASE_URL='http://127.0.0.1:20128/v1'
$env:GEMINI_API_KEYS=$key
$env:TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE='serve'
$env:TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_KILL_SWITCH='0'
$env:TRAFFIC_RAG_RF15_MODE='serve'
$env:TRAFFIC_RAG_RF15_ENABLED='1'
$env:TRAFFIC_RAG_RF15_KILL_SWITCH='0'
$p=Start-Process py -ArgumentList '-m','uvicorn','traffic_rag.api.main:app','--host','127.0.0.1','--port','8000' -WorkingDirectory (Get-Location) -PassThru
$p.Id
