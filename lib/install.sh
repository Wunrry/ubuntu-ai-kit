# shellcheck shell=bash
install_base() {
    log '安装 Ubuntu 基础依赖（包括全新系统可能没有的 curl）。'
    sudo apt-get update
    sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        ca-certificates curl wget git python3 python3-venv python3-pip \
        ffmpeg espeak-ng build-essential pkg-config libgl1 libglib2.0-0 libegl1 \
        libxkbcommon0 libxcb-cursor0 libxi6 libxrandr2 libxt6 libglu1-mesa \
        libportaudio2 portaudio19-dev pciutils ubuntu-drivers-common mokutil zstd unzip jq
    python3 -m venv "$KIT_HOME/tools"
    PIP_TIMEOUT="${PIP_TIMEOUT:-${PIP_DEFAULT_TIMEOUT:-60}}" PIP_RETRIES="${PIP_RETRIES:-5}" \
        "$KIT_HOME/tools/bin/python" -m pip install --disable-pip-version-check "uv==$UV_VERSION"
    "$UV" --version
    printf '%s\n' 'Ubuntu 24.04 base ready' > "$KIT_HOME/state/base"
    log '基础环境完成；系统 Python 未安装 AI 软件包。'
}
install_driver() {
    ensure_base
    local gpus driver_package=nvidia-driver-580-open candidate metadata
    gpus=$(nvidia_display_devices)
    [[ -n "$gpus" ]] || die '未检测到 NVIDIA 显卡。'
    # 新装系统的 PCI 名称库可能只显示 Device；2f18 是实测笔记本的设备 ID。
    if grep -Eiq 'GeForce RTX 50[0-9]{2}([^[:alnum:]]|$)|GB20[0-9]|\[10de:2f18\]' <<< "$gpus"; then
        candidate=$(LC_ALL=C apt-cache policy "$driver_package" | awk '$1 == "Candidate:" { print $2 }')
        if [[ ! "$candidate" =~ ^([0-9]+:)?580\. ]]; then
            die "$driver_package 没有 R580 候选版本（${candidate:-无}）。请检查 Ubuntu restricted 软件源，运行 sudo apt-get update 后重试。"
        fi
        metadata=$(LC_ALL=C apt-cache show "$driver_package=$candidate") || \
            die "无法读取 $driver_package=$candidate 的 APT 元数据，请刷新软件源后重试。"
        # 同名过渡包可能指向其他驱动分支；只接受依赖 R580 实际组件的候选包。
        if ! grep -Eq '^Depends:.*[ ,]nvidia-(dkms|kernel-source)-580-open([ ,(]|$)' <<< "$metadata"; then
            die "$driver_package=$candidate 未依赖 R580 开源内核组件，安装已停止。请检查 APT 候选包。"
        fi
        log "RTX 50 系列：安装 $driver_package=$candidate（R580 开源内核模块）。"
        sudo apt-get install -y "$driver_package=$candidate"
    else
        log '按 Ubuntu 的硬件推荐安装驱动。此分支不使用 open 驱动强装旧显卡。'
        sudo ubuntu-drivers install
    fi
    log '驱动安装结束。保存工作后重启，再执行 scripts/test-driver.sh。'
    log 'Secure Boot 开启时，按重启画面完成 MOK 注册；脚本不自动重启。'
    mokutil --sb-state || true
}
install_whisper() {
    ensure_base
    install_python_env whisper openai-whisper
    log 'Whisper 安装完成。运行 scripts/test-whisper.sh 下载 tiny 模型并验证转写。'
}
install_realtime() {
    install_whisper
    log '实时识别与 Whisper 共用隔离环境，已包含 sounddevice 和音频依赖。'
    log '启动：scripts/start-realtime.sh --language zh；设备列表：scripts/start-realtime.sh --list-devices'
}
install_yolo() {
    ensure_base
    install_python_env yolo ultralytics
    log 'YOLO 安装完成。运行 scripts/test-yolo.sh 下载模型并执行目标检测。'
}
install_ollama() {
    ensure_base
    select_device
    local archive="$KIT_HOME/cache/ollama-$OLLAMA_VERSION-amd64.tar.zst"
    local prefix="/opt/ubuntu-ai-kit/ollama/$OLLAMA_VERSION" unit_tmp override_tmp existing command_path fragment
    command_path=$(command -v ollama || true)
    for existing in /usr/local/bin/ollama "$command_path"; do
        if [[ ( -e "$existing" || -L "$existing" ) && "$(readlink -m -- "$existing")" != /opt/ubuntu-ai-kit/ollama/* ]]; then
            die "发现工具包之外的 Ollama：$existing；请先处理已有安装。"
        fi
    done
    # 只认可主服务文件中的标记，避免把第三方服务的 drop-in 误当成所有权证明。
    fragment=$(systemctl show -p FragmentPath --value ollama.service)
    if [[ -n "$fragment" ]] && ! grep -Fxq '# Managed by ubuntu-ai-kit' "$fragment"; then
        die '发现工具包之外的 ollama.service，请先处理已有服务。'
    fi
    fetch "https://github.com/ollama/ollama/releases/download/v$OLLAMA_VERSION/ollama-linux-amd64.tar.zst" \
        "$archive" "$OLLAMA_ARCHIVE_SHA256"
    if [[ ! -f "$prefix/.ai-kit-complete" ]]; then
        sudo mkdir -p "$prefix"
        sudo tar --zstd -xf "$archive" -C "$prefix"
        # 完整解压后才写标记；中断安装可以重新执行以补齐文件。
        sudo touch "$prefix/.ai-kit-complete"
    fi
    [[ -x "$prefix/bin/ollama" ]] || die 'Ollama 压缩包结构与预期不符。'
    if ! getent passwd ollama >/dev/null; then
        sudo useradd --system --user-group --home-dir /var/lib/ollama --create-home --shell /usr/sbin/nologin ollama
    fi
    local gpu_group
    for gpu_group in video render; do
        if getent group "$gpu_group" >/dev/null; then sudo usermod -aG "$gpu_group" ollama; fi
    done
    sudo install -d -o ollama -g ollama /var/lib/ollama/models
    sudo ln -sfn "$prefix/bin/ollama" /usr/local/bin/ollama
    unit_tmp=$(mktemp)
    cat > "$unit_tmp" <<UNIT
# Managed by ubuntu-ai-kit
[Unit]
Description=Ollama local inference (Ubuntu AI Kit)
After=network-online.target
Wants=network-online.target
[Service]
Type=simple
User=ollama
Group=ollama
ExecStart=$prefix/bin/ollama serve
WorkingDirectory=/var/lib/ollama
Environment="HOME=/var/lib/ollama"
Environment="OLLAMA_MODELS=/var/lib/ollama/models"
Environment="OLLAMA_HOST=127.0.0.1:11434"
Restart=on-failure
RestartSec=3
[Install]
WantedBy=multi-user.target
UNIT
    sudo install -m 644 "$unit_tmp" /etc/systemd/system/ollama.service
    rm -f -- "$unit_tmp"
    sudo mkdir -p /etc/systemd/system/ollama.service.d
    override_tmp=$(mktemp)
    if [[ "$SELECTED_DEVICE" == cpu ]]; then
        printf '[Service]\nEnvironment="CUDA_VISIBLE_DEVICES=-1"\n' > "$override_tmp"
    else
        printf '[Service]\n' > "$override_tmp"
    fi
    sudo install -m 644 "$override_tmp" /etc/systemd/system/ollama.service.d/10-ai-kit-device.conf
    rm -f -- "$override_tmp"
    sudo systemctl daemon-reload
    sudo systemctl enable ollama.service
    sudo systemctl restart ollama.service
    local ready=0 attempt
    for ((attempt=1; attempt<=30; attempt++)); do
        if systemctl is-active --quiet ollama.service && \
           curl --noproxy '*' -fs --max-time 2 http://127.0.0.1:11434/api/version | \
               jq -e --arg version "$OLLAMA_VERSION" '.version == $version' >/dev/null; then
            ready=1
            break
        fi
        sleep 1
    done
    ((ready)) || die 'Ollama 服务未就绪；查看 journalctl -u ollama。'
    log "下载测试模型：$OLLAMA_MODEL"
    OLLAMA_HOST=127.0.0.1:11434 NO_PROXY=127.0.0.1 no_proxy=127.0.0.1 "$prefix/bin/ollama" pull "$OLLAMA_MODEL"
    log 'Ollama 安装完成，服务仅监听本机 127.0.0.1:11434。'
}
install_isaacsim() {
    ensure_base
    local env_dir="$KIT_HOME/envs/isaacsim"
    (
        configure_uv_network isaacsim
        "$UV" python install "$ISAACSIM_PYTHON"
        "$UV" venv --python "$ISAACSIM_PYTHON" --allow-existing "$env_dir"
        # NVIDIA 官方 5.1.0 安装方式。独立 Python 3.11，避免污染系统 3.12。
        "$UV" pip install --python "$env_dir/bin/python" \
            "isaacsim[all,extscache]==$ISAACSIM_VERSION" --extra-index-url https://pypi.nvidia.com --index-strategy unsafe-best-match
    )
    "$UV" pip freeze --python "$env_dir/bin/python" > "$KIT_HOME/locks/isaacsim-installed.txt"
    log 'Isaac Sim 包安装完成；该分支在 K620 上不做运行验证。'
    log '首次启动按 NVIDIA 提示阅读并接受许可，然后运行 scripts/test-isaacsim.sh。'
}
install_all() {
    install_base
    install_whisper
    install_ollama
    install_yolo
    log '包含实时识别；安装完成。下一步：scripts/test-all.sh。Isaac Sim 与驱动安装为独立入口。'
}
run_whisper() {
    require_env whisper
    "$KIT_HOME/envs/whisper/bin/whisper" --model "$WHISPER_MODEL" --model_dir "$KIT_HOME/models/whisper" "$@"
}
run_realtime() {
    require_env whisper
    "$KIT_HOME/envs/whisper/bin/python" "$ROOT/examples/realtime_whisper.py" \
        --model "$WHISPER_MODEL" --model-dir "$KIT_HOME/models/whisper" \
        --transcript "$KIT_HOME/results/realtime-$(date '+%Y%m%d-%H%M%S').jsonl" "$@"
}
run_yolo() {
    require_env yolo
    "$KIT_HOME/envs/yolo/bin/yolo" "$@"
}
run_isaacsim() {
    require_env isaacsim
    # 兼容旧版命令，避免把该工具包选项传给 NVIDIA launcher。
    if [[ "${1:-}" == --experimental ]]; then shift; fi
    isaac_preflight
    "$KIT_HOME/envs/isaacsim/bin/isaacsim" "$@"
}
