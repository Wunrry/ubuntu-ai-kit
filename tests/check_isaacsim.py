"""Isaac Sim 5.1 保守预检。77=硬件或驱动条件不满足，0=可继续。"""
import argparse
import csv
import io
import json
import platform
import shutil
import subprocess
from pathlib import Path


def inspect(data_dir=None):
    errors = []
    warnings = []
    ram_gib = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                       if line.startswith("MemTotal:"))) / 1024**2
    home = Path.home()
    data_dir = data_dir or home
    data_free_gib = shutil.disk_usage(data_dir).free / 1024**3
    home_free_gib = shutil.disk_usage(home).free / 1024**3
    report = {"isaacsim": "5.1.0", "ram_gib": round(ram_gib, 1),
              "data_dir": str(data_dir), "data_free_gib": round(data_free_gib, 1),
              "home_free_gib": round(home_free_gib, 1),
              "errors": errors, "warnings": warnings}
    if platform.machine() != "x86_64":
        errors.append("此脚本仅支持 x86_64")
    if ram_gib < 30:
        errors.append("内存不足：官方最低 32 GB（为系统保留量设置约 30 GiB 阈值）")
    if data_free_gib < 50:
        errors.append("工具包数据目录所在文件系统可用空间不足 50 GiB；建议预留 100 GiB")
    if home_free_gib < 50:
        warnings.append("HOME 可用空间不足 50 GiB；请核对 Isaac Sim 扩展与缓存的实际位置和可用空间")
    try:
        p = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=20)
        if p.returncode:
            errors.append("nvidia-smi 失败，请先处理驱动并重启：" + p.stderr.strip())
        else:
            gpus = []
            compatible = False
            for row in csv.reader(io.StringIO(p.stdout), skipinitialspace=True):
                if len(row) != 3:
                    warnings.append("无法解析一行 nvidia-smi GPU 输出")
                    continue
                name, memory, driver = [value.strip() for value in row]
                vram_mib = int(memory) if memory.isdecimal() else None
                gpu = {"name": name, "vram_mib": vram_mib, "driver": driver}
                gpus.append(gpu)
                # 本项目面向 GeForce/Quadro RTX。其他 RT 型号需人工核对，不能只按显存判断。
                if "RTX" not in name.upper():
                    warnings.append(f"{name} 不在本脚本的 RTX 支持范围内")
                    continue
                parts = driver.split(".")
                if not all(part.isdecimal() for part in parts):
                    warnings.append(f"无法确认 {name} 的驱动版本：{driver}")
                    continue
                version = tuple(int(part) for part in parts)
                if version < (580, 65, 6):
                    warnings.append(f"{name} 驱动 {driver} 低于本项目 5.1.0 基线 580.65.06")
                    continue
                compatible = True
                if "GEFORCE RTX 50" in name.upper() and version[0] != 580:
                    warnings.append(f"{name} 当前使用 R{version[0]}（{driver}）。"
                                    "Isaac Sim 5.1.0 在 RTX 50 系列上优先使用 nvidia-driver-580-open；"
                                    "R595 已出现过启动崩溃。参见 docs/TROUBLESHOOTING.md。")
                if vram_mib is None:
                    warnings.append(f"无法读取 {name} 的显存容量；请核对 NVIDIA 兼容性检查结果")
                elif vram_mib < 16000:
                    warnings.append(f"{name}（{vram_mib} MiB）低于官方 16 GB 最低规格。"
                                    "可继续安装；请先运行兼容性检查和基础场景，复杂工作负载需要单独验证。")
            report["gpus"] = gpus
            if not compatible:
                errors.append("没有满足本项目 Isaac Sim 5.1 预检条件的 GPU；不支持 CPU 仿真回退")
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        errors.append(f"无法查询 NVIDIA GPU：{exc}")
    if errors:
        report["status"] = "blocked"
    elif warnings:
        report["status"] = "preflight_passed_with_warnings"
    else:
        report["status"] = "preflight_passed"
    report["note"] = "预检仅允许继续安装；实际运行需通过 NVIDIA Compatibility Checker 和基础场景测试"
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--experimental", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--data-dir", type=Path, default=Path.home())
    parser.add_argument("--output")
    args = parser.parse_args()
    if not args.data_dir.is_dir():
        parser.error(f"数据目录不存在：{args.data_dir}")
    report = inspect(args.data_dir)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n")
    print(text)
    return 77 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
