import argparse
import json
import platform
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def command(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=30)
        return {"returncode": p.returncode, "stdout": p.stdout.strip(), "stderr": p.stderr.strip()}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"error": str(exc)}


parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True)
args = parser.parse_args()
report = {"timestamp": datetime.now(timezone.utc).isoformat(), "platform": platform.platform(),
          "os_release": Path("/etc/os-release").read_text(), "reboot_required": Path("/var/run/reboot-required").exists(),
          "memory": command(["free", "-h"]), "disk": command(["df", "-h", str(Path.home())]),
          "pci": command(["lspci"]), "nvidia": command(["nvidia-smi"]),
          "loaded_nvidia": Path("/proc/driver/nvidia/version").read_text() if Path("/proc/driver/nvidia/version").exists() else None,
          "secure_boot": command(["mokutil", "--sb-state"]),
          "tools": {name: shutil.which(name) for name in ["curl", "git", "python3", "ffmpeg", "ollama"]}}
Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(report, ensure_ascii=False, indent=2))
