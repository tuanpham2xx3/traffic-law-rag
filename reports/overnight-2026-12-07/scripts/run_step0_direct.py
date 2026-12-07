import sys
sys.dont_write_bytecode = True
print("Starting Step 0 (in-process)...", flush=True)
sys.path.insert(0, "/content")
import colab_step0_teacher

sys.argv = [
    "colab_step0_teacher.py",
    "--bundle", "/content/bundle-v5",
    "--grouped-train", "/content/train431_grouped_15.jsonl",
    "--output", "/content/step0",
    "--teacher-model", "BAAI/bge-reranker-v2-m3",
]
colab_step0_teacher.main()
