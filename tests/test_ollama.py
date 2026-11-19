import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:11434"
LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def api(path, body=None, timeout=30):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    with LOCAL_OPENER.open(request, timeout=timeout) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--expected-version", required=True)
    parser.add_argument("--expected-device", choices=["cpu", "cuda"], required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    version = api("/api/version")["version"]
    if version != args.expected_version:
        raise SystemExit(f"Ollama 服务版本不符：期望 {args.expected_version}，实际 {version}")
    tags = api("/api/tags")
    item = next((m for m in tags["models"] if m["name"] == args.model), None)
    if item is None:
        raise SystemExit(f"缺少模型；请运行 ollama pull {args.model}")
    start = time.monotonic()
    result = api("/api/generate", {
        "model": args.model, "prompt": "请用中文简单介绍你自己。", "stream": False,
        "keep_alive": "2m", "options": {"temperature": 0, "num_predict": 64, "seed": 42},
    }, timeout=300)
    if not result.get("done") or not result.get("response", "").strip():
        raise SystemExit(f"Ollama 没有返回有效回答：{result}")
    running = api("/api/ps")["models"]
    loaded = next((m for m in running if m["name"] == args.model), None)
    if loaded is None:
        raise SystemExit("推理完成后无法确认模型加载设备")
    vram = loaded.get("size_vram", 0)
    if args.expected_device == "cuda" and vram <= 0:
        raise SystemExit("要求 GPU 推理，但模型未加载到 GPU；检查驱动和 journalctl -u ollama")
    if args.expected_device == "cpu" and vram > 0:
        raise SystemExit("要求 CPU 推理，但检测到 GPU 占用；检查服务设备配置")
    report = {"status": "passed", "version": version, "model": args.model,
              "model_digest": item["digest"], "device": args.expected_device, "size_vram": vram,
              "response": result["response"], "seconds": round(time.monotonic() - start, 2)}
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (urllib.error.URLError, TimeoutError) as exc:
        raise SystemExit(f"Ollama API 连接失败：{exc}；检查 systemctl status ollama") from exc
