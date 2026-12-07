import subprocess
import sys
import torch
import transformers

print("python:", sys.version.split()[0])
print("torch:", torch.__version__, "cuda:", torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else None)
print("transformers:", transformers.__version__)
print("gpu:", subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"]).decode().strip())
for mod in ("onnx", "onnxruntime", "onnxscript", "yaml", "psutil", "rank_bm25", "pydantic", "fastapi", "httpx", "scipy", "sklearn"):
    try:
        __import__(mod)
        print("OK:", mod)
    except ImportError as e:
        print("MISSING:", mod, e)
