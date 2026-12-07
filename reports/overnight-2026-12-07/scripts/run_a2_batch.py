import gc
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, "/content")
import torch
import colab_train_p5

for mode, lr in [("A2_1_pairmargin_rankanchor", "1.5e-5"), ("A2_2_hybrid_lowlr", "1e-5")]:
    print(f"\n=== Launching {mode} (lr={lr}) ===", flush=True)
    sys.argv = [
        "colab_train_p5.py",
        "--mode", mode,
        "--bundle", "/content/bundle-v5",
        "--cache", "/content/step0/train431_teacher_cache.jsonl",
        "--step0-summary", "/content/step0/step0_summary.json",
        "--output", f"/content/runs/{mode}",
        "--epochs", "2",
        "--lr", lr,
    ]
    colab_train_p5.main()
    gc.collect()
    torch.cuda.empty_cache()
