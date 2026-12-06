import torch
print("KERNEL_OK", torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else "NO_GPU", flush=True)
