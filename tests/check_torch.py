"""验证 PyTorch 确实能够执行 CUDA 运算；RTX 50 必须实际跑一次矩阵计算。"""
import argparse
import json

import torch

parser = argparse.ArgumentParser()
parser.add_argument("--require-cuda", action="store_true")
args = parser.parse_args()
info = {"torch": torch.__version__, "cuda_runtime": torch.version.cuda, "cuda_available": torch.cuda.is_available()}
if args.require_cuda:
    if not torch.cuda.is_available():
        raise SystemExit("CUDA 环境存在，但 GPU 不可用。检查驱动并重启；不能记为 GPU 测试通过。")
    value = (torch.ones((64, 64), device="cuda") @ torch.ones((64, 64), device="cuda"))[0, 0].item()
    if value != 64:
        raise SystemExit("CUDA 矩阵计算结果错误")
    info.update(gpu=torch.cuda.get_device_name(), capability=torch.cuda.get_device_capability(), matrix_result=value)
print(json.dumps(info, ensure_ascii=False, indent=2))
