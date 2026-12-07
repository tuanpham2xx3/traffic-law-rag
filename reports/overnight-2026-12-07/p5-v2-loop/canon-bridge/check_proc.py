import subprocess
print(subprocess.check_output(["bash", "-c", "ls -lht /content/canon/eval_c4/*; date -u"], text=True))
