import argparse
import json
import re
import time
from pathlib import Path

import torch
import whisper

parser = argparse.ArgumentParser()
parser.add_argument("--audio", required=True)
parser.add_argument("--device", choices=["cpu", "cuda"], required=True)
parser.add_argument("--model", default="tiny")
parser.add_argument("--model-dir", required=True)
parser.add_argument("--output", required=True)
args = parser.parse_args()
torch.set_num_threads(8)
start = time.monotonic()
model = whisper.load_model(args.model, device=args.device, download_root=args.model_dir)
result = model.transcribe(args.audio, language="en", fp16=args.device == "cuda", verbose=False)
normalized = re.sub(r"[^a-z ]", "", result["text"].lower())
if "country" not in normalized or "you" not in normalized:
    raise SystemExit(f"转写未匹配已知语音内容：{result['text']}")
report = {"status": "passed", "device": args.device, "model": args.model,
          "text": result["text"], "seconds_including_load": round(time.monotonic() - start, 2),
          "scope": "Known English audio, actual Whisper inference; Chinese accuracy not measured"}
Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(report, ensure_ascii=False, indent=2))
