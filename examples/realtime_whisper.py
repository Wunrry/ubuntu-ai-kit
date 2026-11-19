"""本地麦克风分句识别：能量端点检测 + Whisper。不是逐字流式模型。"""
import argparse
import json
import math
import queue
import sys
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np
import sounddevice as sd
import torch
import whisper
from scipy.signal import resample_poly

RATE = 16000


class Segmenter:
    """同一分句路径用于麦克风和文件自测；输入始终为 16 kHz 单声道浮点音频。"""

    def __init__(self, energy=0.008, silence=0.6, maximum=6.0):
        self.energy = energy
        self.silence_limit = int(silence * RATE)
        self.maximum = int(maximum * RATE)
        self.minimum = int(0.35 * RATE)
        self.leading = deque(maxlen=2)
        self.frames = []
        self.size = 0
        self.silent = 0
        self.voiced = 0

    def feed(self, frame):
        loud = float(np.sqrt(np.mean(np.square(frame)))) >= self.energy
        if not self.frames:
            if not loud:
                self.leading.append(frame.copy())
                return None
            self.frames = list(self.leading)
            self.size = sum(len(part) for part in self.frames)
            self.leading.clear()
        self.frames.append(frame.copy())
        self.size += len(frame)
        self.silent = 0 if loud else self.silent + len(frame)
        if loud:
            self.voiced += len(frame)
        if self.size >= self.maximum or self.silent >= self.silence_limit:
            return self.flush()
        return None

    def flush(self):
        audio = np.concatenate(self.frames) if self.frames and self.voiced >= self.minimum else None
        self.frames = []
        self.size = self.silent = self.voiced = 0
        return audio


def devices_report():
    devices = [dict(device) for device in sd.query_devices()]
    return {"devices": devices, "default_input": int(sd.default.device[0]),
            "input_devices": [d for d in devices if d["max_input_channels"] > 0]}


def input_settings(device):
    info = sd.query_devices(device, "input")
    try:
        sd.check_input_settings(device=device, channels=1, dtype="float32", samplerate=RATE)
        rate = RATE
    except sd.PortAudioError:
        rate = int(info["default_samplerate"])
        sd.check_input_settings(device=device, channels=1, dtype="float32", samplerate=rate)
    return info, rate


def resample(audio, rate):
    if rate == RATE:
        return audio
    divisor = math.gcd(rate, RATE)
    return resample_poly(audio, RATE // divisor, rate // divisor).astype(np.float32)


def check_microphone(device, seconds):
    info, rate = input_settings(device)
    print(f"正在录音 {seconds:g} 秒，请说话。设备：{info['name']}，采样率：{rate}", flush=True)
    audio = sd.rec(int(seconds * rate), samplerate=rate, channels=1, dtype="float32", device=device, blocking=True)
    rms = float(np.sqrt(np.mean(np.square(audio))))
    peak = float(np.max(np.abs(audio)))
    return {"capture_opened": True, "device": info["name"], "sample_rate": rate,
            "seconds": seconds, "rms": rms, "peak": peak, "signal_detected": rms > 0.0001,
            "note": "有音频信号不代表中文转写准确度已验证；原始录音不会保存"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--list-devices", action="store_true")
    p.add_argument("--check-microphone", action="store_true")
    p.add_argument("--microphone-seconds", type=float, default=3.0)
    p.add_argument("--input-device", help="设备编号或名称；默认使用系统输入设备")
    p.add_argument("--language", default="zh", help="默认中文；en 英文；auto 自动检测")
    p.add_argument("--model", default="tiny", help="tiny 延迟低；base/small 通常更准确")
    p.add_argument("--model-dir", required=True)
    p.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    p.add_argument("--energy", type=float, default=0.008, help="能量阈值；嘈杂环境可提高")
    p.add_argument("--silence", type=float, default=0.6, help="静音多少秒后转写")
    p.add_argument("--max-seconds", type=float, default=6.0, help="连续讲话最长分段秒数")
    p.add_argument("--self-test", metavar="AUDIO", help="用文件驱动同一分句及推理路径，不打开麦克风")
    p.add_argument("--transcript", help="追加保存识别文字的 JSONL 文件")
    p.add_argument("--output", help="自测或麦克风检查的 JSON 结果文件")
    args = p.parse_args()
    if args.microphone_seconds <= 0 or args.silence <= 0 or args.max_seconds < 1 or args.energy <= 0:
        p.error("时长和能量阈值必须为正；max-seconds 至少为 1")
    device = int(args.input_device) if args.input_device and args.input_device.isdigit() else args.input_device
    if args.list_devices:
        print(json.dumps(devices_report(), ensure_ascii=False, indent=2))
        return 0
    if args.check_microphone:
        report = check_microphone(device, args.microphone_seconds)
        text = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output:
            Path(args.output).write_text(text + "\n")
        print(text)
        return 0 if report["signal_detected"] else 77
    selected = ("cuda" if torch.cuda.is_available() else "cpu") if args.device == "auto" else args.device
    if selected == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("指定了 CUDA，但 GPU 不可用")
    torch.set_num_threads(8)
    print(f"加载 Whisper {args.model}，设备 {selected}；默认中文，Ctrl+C 退出。", flush=True)
    model = whisper.load_model(args.model, device=selected, download_root=args.model_dir)
    segmenter = Segmenter(args.energy, args.silence, args.max_seconds)
    texts = []
    durations = []
    transcript = Path(args.transcript) if args.transcript else None
    if transcript:
        transcript.parent.mkdir(parents=True, exist_ok=True)
        print(f"转写文字保存到：{transcript}", flush=True)

    def recognize(audio):
        if audio is None:
            return
        start = time.monotonic()
        result = model.transcribe(audio, language="en" if args.self_test else None if args.language == "auto" else args.language,
                                  fp16=selected == "cuda", condition_on_previous_text=False, verbose=None)
        text = result["text"].strip()
        elapsed = time.monotonic() - start
        durations.append(elapsed)
        if text:
            texts.append(text)
            record = {"time": datetime.now().astimezone().isoformat(), "text": text,
                      "audio_seconds": round(len(audio) / RATE, 2), "inference_seconds": round(elapsed, 2)}
            print(f"[{record['time']}] {text}  （推理 {elapsed:.2f}s）", flush=True)
            if transcript:
                with transcript.open("a") as handle:
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    if args.self_test:
        audio = whisper.load_audio(args.self_test)
        for start in range(0, len(audio), RATE // 10):
            recognize(segmenter.feed(audio[start:start + RATE // 10]))
        recognize(segmenter.flush())
        text = " ".join(texts)
        if "country" not in text.lower():
            raise RuntimeError(f"分句转写未匹配样例内容：{text}")
        try:
            inputs = devices_report()
        except sd.PortAudioError as exc:
            inputs = {"error": str(exc), "input_devices": []}
        report = {"status": "passed", "scope": "file-driven endpoint segmentation and Whisper inference",
                  "microphone_capture": "not_tested", "device": selected, "segments": texts,
                  "inference_seconds": durations, "audio_devices": inputs}
        result = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output:
            Path(args.output).write_text(result + "\n")
        print(result)
        return 0

    info, rate = input_settings(device)
    samples = queue.Queue(maxsize=100)
    dropped = 0
    statuses = []

    def callback(indata, frames, timing, status):
        nonlocal dropped
        if status:
            statuses.append(str(status))
        try:
            samples.put_nowait(indata[:, 0].copy())
        except queue.Full:
            dropped += 1

    print(f"开始监听：{info['name']}；停顿 {args.silence:g} 秒或讲话满 {args.max_seconds:g} 秒后识别。", flush=True)
    try:
        with sd.InputStream(device=device, samplerate=rate, channels=1, dtype="float32",
                            blocksize=rate // 10, callback=callback):
            while True:
                frame = samples.get(timeout=3)
                recognize(segmenter.feed(resample(frame, rate)))
                if dropped:
                    print(f"处理速度不足，丢弃 {dropped} 个音频块；可改用 tiny 模型或 GPU。", file=sys.stderr)
                    dropped = 0
                if statuses:
                    print("音频状态：" + "; ".join(statuses), file=sys.stderr)
                    statuses.clear()
    except KeyboardInterrupt:
        print("\n停止录音，处理最后一段……", flush=True)
        recognize(segmenter.flush())
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (sd.PortAudioError, queue.Empty, RuntimeError) as exc:
        print(f"实时识别失败：{exc}。可先用 --list-devices 查看设备，再指定 --input-device。", file=sys.stderr)
        raise SystemExit(1) from exc
