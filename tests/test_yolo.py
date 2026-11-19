import argparse
import json
import time
from pathlib import Path

from ultralytics import YOLO

parser = argparse.ArgumentParser()
parser.add_argument("--image", required=True)
parser.add_argument("--weights", required=True)
parser.add_argument("--device", choices=["cpu", "cuda"], required=True)
parser.add_argument("--output-dir", required=True)
args = parser.parse_args()
out = Path(args.output_dir)
out.mkdir(parents=True, exist_ok=True)
start = time.monotonic()
model = YOLO(args.weights)
result = model.predict(args.image, device=0 if args.device == "cuda" else "cpu", verbose=False)[0]
objects = [{"class": result.names[int(c)], "confidence": float(p)}
           for c, p in zip(result.boxes.cls.cpu(), result.boxes.conf.cpu())]
minimum = 0.5
if not any(item["class"] == "person" and item["confidence"] >= minimum for item in objects):
    raise SystemExit(f"宇航员样图未检出置信度至少为 {minimum} 的 person：{objects}")
for item in objects:
    item["confidence"] = round(item["confidence"], 4)
annotated = out / "astronaut-detected.jpg"
result.save(filename=str(annotated))
report = {"status": "passed", "device": args.device, "seconds": round(time.monotonic() - start, 2),
          "sample": Path(args.image).name, "expected_class": "person", "minimum_confidence": minimum,
          "objects": objects, "annotated_image": str(annotated)}
(out / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(report, ensure_ascii=False, indent=2))
