# shellcheck shell=bash
# 返回 77 表示硬件条件不足，不能记为测试通过。
test_base() {
    local tool package status
    for tool in curl git python3 ffmpeg espeak-ng jq zstd; do command -v "$tool"; done
    "$UV" --version
    for package in libportaudio2 python3-venv; do
        status=$(dpkg-query -W -f='${Status}' "$package" 2>/dev/null || true)
        [[ "$status" == 'install ok installed' ]] || die "$package 未安装，请先运行 bash scripts/install-base.sh。"
        printf '%s: %s\n' "$package" "$status"
    done
    write_json_result base '{"status":"passed","scope":"base commands and PortAudio dependency"}'
    log '基础依赖测试通过。'
}
test_driver() {
    nvidia-smi
    nvidia-smi --query-gpu=name,driver_version,memory.total,compute_cap --format=csv
    write_json_result driver '{"status":"passed","scope":"nvidia-smi"}'
}
test_whisper() {
    python_device whisper
    fetch_whisper_sample
    "$KIT_HOME/envs/whisper/bin/python" "$ROOT/tests/test_whisper.py" \
        --audio "$KIT_HOME/cache/jfk.flac" --device "$SELECTED_DEVICE" \
        --model "$WHISPER_MODEL" --model-dir "$KIT_HOME/models/whisper" \
        --output "$KIT_HOME/results/whisper.json"
}
test_realtime() {
    python_device whisper
    fetch_whisper_sample
    "$KIT_HOME/envs/whisper/bin/python" "$ROOT/examples/realtime_whisper.py" \
        --self-test "$KIT_HOME/cache/jfk.flac" --device "$SELECTED_DEVICE" \
        --model "$WHISPER_MODEL" --model-dir "$KIT_HOME/models/whisper" \
        --output "$KIT_HOME/results/realtime.json"
}
test_microphone() {
    require_env whisper
    "$KIT_HOME/envs/whisper/bin/python" "$ROOT/examples/realtime_whisper.py" \
        --model-dir "$KIT_HOME/models/whisper" --check-microphone \
        --output "$KIT_HOME/results/microphone.json"
}
test_yolo() {
    python_device yolo
    local image="$ROOT/tests/fixtures/astronaut.png"
    if ! (cd -- "$(dirname -- "$image")" && printf '%s  astronaut.png\n' \
            '88431cd9653ccd539741b555fb0a46b61558b301d4110412b5bc28b5e3ea6cb5' | sha256sum -c --status); then
        die 'YOLO 样图缺失或校验失败，请重新获取完整工具包。'
    fi
    fetch 'https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt' \
        "$KIT_HOME/models/yolo11n.pt" '0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1'
    "$KIT_HOME/envs/yolo/bin/python" "$ROOT/tests/test_yolo.py" \
        --image "$image" --weights "$KIT_HOME/models/yolo11n.pt" \
        --device "$SELECTED_DEVICE" --output-dir "$KIT_HOME/results/yolo"
}
test_ollama() {
    local expect=$DEVICE service_env
    if [[ "$expect" == auto ]]; then
        service_env=$(systemctl show -p Environment --value ollama.service)
        if [[ " $service_env " == *' CUDA_VISIBLE_DEVICES=-1 '* ]]; then
            expect=cpu
        else
            select_device
            expect=$SELECTED_DEVICE
        fi
    fi
    python3 "$ROOT/tests/test_ollama.py" --model "$OLLAMA_MODEL" --expected-device "$expect" \
        --expected-version "$OLLAMA_VERSION" --output "$KIT_HOME/results/ollama.json"
}
test_isaacsim() {
    isaac_preflight
    require_env isaacsim
    "$KIT_HOME/envs/isaacsim/bin/python" "$ROOT/tests/test_isaacsim.py" \
        --output "$KIT_HOME/results/isaacsim.json"
}
test_all() {
    local name result failed=0
    local summary="$KIT_HOME/results/summary.tsv"
    printf 'component\tstatus\texit_code\n' > "$summary"
    # 启动独立 Bash，保留每项的 set -e，单项失败后仍汇总其他测试。
    for name in base whisper realtime ollama yolo; do
        log "开始测试：$name"
        set +e
        bash "$ROOT/kit.sh" test "$name" --device "$DEVICE"
        result=$?
        set -e
        if ((result == 0)); then
            printf '%s\tPASS\t0\n' "$name" >> "$summary"
        elif ((result == 77)); then
            printf '%s\tSKIP\t77\n' "$name" >> "$summary"
        else
            printf '%s\tFAIL\t%s\n' "$name" "$result" >> "$summary"
            failed=1
        fi
    done
    log "测试汇总：$summary（实时识别的文件自测不代表麦克风已验证）"
    return "$failed"
}
