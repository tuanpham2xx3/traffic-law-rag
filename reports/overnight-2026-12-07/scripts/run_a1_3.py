import gc
import importlib
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, "/content")
import torch
import colab_train_p5
importlib.reload(colab_train_p5)

print("\n=== Launching A1_3_sharper_distill (lr=2.5e-5) ===", flush=True)
sys.argv = [
    "colab_train_p5.py",
    "--mode", "A1_3_sharper_distill",
    "--bundle", "/content/bundle-v5",
    "--cache", "/content/step0/train431_teacher_cache.jsonl",
    "--step0-summary", "/content/step0/step0_summary.json",
    "--output", "/content/runs/A1_3_sharper_distill",
    "--epochs", "2",
    "--lr", "2.5e-5",
]
colab_train_p5.main()
gc.collect()
torch.cuda.empty_cache()
