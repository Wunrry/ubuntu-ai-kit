# shellcheck shell=bash
# shellcheck source=config/versions.env
source "$ROOT/config/versions.env"
# shellcheck source=lib/network.sh
source "$ROOT/lib/network.sh"
SUDO_KEEPALIVE_PID=
KIT_HOME=${AI_KIT_HOME:-$HOME/.local/share/ubuntu-ai-kit}
UV="$KIT_HOME/tools/bin/uv"
log() { printf '[%s] %s\n' "$(date '+%H:%M:%S')" "$*"; }
die() { printf '错误：%s\n' "$*" >&2; exit 1; }
check_host() {
    ((EUID != 0)) || die '请以普通用户执行；脚本会自行调用 sudo。'
    [[ "$(uname -m)" == x86_64 ]] || die '仅支持 x86_64。'
    # shellcheck source=/dev/null
    source /etc/os-release
    [[ "$ID" == ubuntu && "$VERSION_ID" == 24.04 ]] || die '本套脚本针对 Ubuntu 24.04 LTS。'
    [[ "$KIT_HOME" == /* && "$KIT_HOME" != / ]] || die 'AI_KIT_HOME 必须为非根目录的绝对路径。'
}
init_paths() {
    mkdir -p "$KIT_HOME"/{envs,cache,models,logs,results,state,locks,tools}
    export UV_CACHE_DIR="$KIT_HOME/cache/uv"
    export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"
    export YOLO_CONFIG_DIR="$KIT_HOME/state/ultralytics"
    export MPLCONFIGDIR="$KIT_HOME/cache/matplotlib"
    mkdir -p "$YOLO_CONFIG_DIR" "$MPLCONFIGDIR"
    export OMP_NUM_THREADS="${OMP_NUM_THREADS:-8}"
    export MKL_NUM_THREADS="${MKL_NUM_THREADS:-8}"
}
init_log() {
    LOG_FILE="$KIT_HOME/logs/$(date '+%Y%m%d-%H%M%S')-$1-$$.log"
    exec > >(tee -a "$LOG_FILE") 2>&1
    log "日志：$LOG_FILE"
}
report_error() {
    local status=$1 line=$2
    if ((status == 77)); then
        printf '条件不足（退出码 77）：本项未通过验证；日志：%s\n' "$LOG_FILE" >&2
    else
        printf '失败：第 %s 行，退出码 %s；日志：%s\n' "$line" "$status" "$LOG_FILE" >&2
    fi
}
start_sudo() {
    log '安装需要管理员权限。请输入 sudo 密码（终端不会显示输入）。'
    # sudo 从控制终端读取密码，不经过 tee，不保存在环境变量或文件中。
    sudo -v
    (
        while kill -0 "$$" 2>/dev/null; do
            sudo -n -v || exit
            sleep 25
        done
    ) 9>&- &
    SUDO_KEEPALIVE_PID=$!
}
cleanup() {
    if [[ -n "$SUDO_KEEPALIVE_PID" ]]; then
        kill "$SUDO_KEEPALIVE_PID" 2>/dev/null || true
        wait "$SUDO_KEEPALIVE_PID" 2>/dev/null || true
    fi
}
fetch() {
    local url=$1 destination=$2 expected=${3:-}
    mkdir -p "$(dirname -- "$destination")"
    if [[ -f "$destination" && -n "$expected" ]] && printf '%s  %s\n' "$expected" "$destination" | sha256sum -c --status; then
        log "复用已校验下载：$(basename -- "$destination")"
        return
    fi
    curl --fail --location --retry 4 --retry-delay 2 --connect-timeout 30 \
        --output "$destination.part" "$url"
    if [[ -n "$expected" ]]; then
        printf '%s  %s\n' "$expected" "$destination.part" | sha256sum -c -
    fi
    mv -f -- "$destination.part" "$destination"
}
ensure_base() {
    if [[ ! -x "$UV" ]] || ! dpkg-query -W -f='${Status}' libportaudio2 2>/dev/null | grep -q 'install ok installed'; then
        install_base
    fi
}
nvidia_display_devices() {
    LC_ALL=C lspci -nn | awk '/\[(0300|0302|0380)\]:/ && /\[10de:/ { print }'
}
select_device() {
    local info cap max_cap=0 gpus
    SELECTED_DEVICE=$DEVICE
    if [[ "$DEVICE" == cpu ]]; then log '选择计算设备：cpu'; return; fi
    if command -v nvidia-smi >/dev/null && info=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader 2>/dev/null); then
        while IFS= read -r cap; do
            if awk -v c="$cap" 'BEGIN {exit !(c >= 7.5)}'; then max_cap=1; fi
        done <<< "$info"
        if ((max_cap)); then SELECTED_DEVICE=cuda; else SELECTED_DEVICE=cpu; fi
    else
        gpus=$(nvidia_display_devices)
        # PCI 名称数据库可能尚未识别新卡；只为明确已知的 K620 自动回退。
        if [[ "$DEVICE" == cuda || -n "$(grep -viF '[10de:13bb]' <<< "$gpus" || true)" ]]; then
            die 'NVIDIA GPU 驱动不可用。先执行 bash scripts/install-driver.sh，重启并运行 bash scripts/test-driver.sh。也可显式传 --device cpu。'
        fi
        SELECTED_DEVICE=cpu
    fi
    if [[ "$DEVICE" == cuda && "$SELECTED_DEVICE" != cuda ]]; then
        die '本套 CUDA 环境要求计算能力 >= 7.5；当前显卡不支持，请使用 --device cpu。'
    fi
    log "选择计算设备：$SELECTED_DEVICE"
}
require_cuda_driver() {
    local driver
    driver=$(nvidia-smi --query-gpu=driver_version --format=csv,noheader)
    driver=${driver%%$'\n'*}
    if ! dpkg --compare-versions "$driver" ge "$CUDA_MIN_DRIVER"; then
        die "$CUDA_PROFILE 要求 NVIDIA 驱动至少为 $CUDA_MIN_DRIVER；当前为 $driver。请安装新驱动并重启。"
    fi
}
install_python_env() {
    local name=$1 requirement=$2
    select_device
    local profile=cpu env_dir="$KIT_HOME/envs/$name" lock_file
    if [[ "$SELECTED_DEVICE" == cuda ]]; then
        profile=$CUDA_PROFILE
        require_cuda_driver
    fi
    lock_file="$ROOT/locks/$name-$profile.txt"
    [[ -s "$lock_file" ]] || die "缺少依赖锁文件：$lock_file"
    if [[ -f "$env_dir/.profile" && "$(<"$env_dir/.profile")" != "$profile" ]]; then
        die "已有 $name 环境使用另一计算设备。请先将 $env_dir 移走备份，再重新安装。"
    fi
    "$UV" venv --python /usr/bin/python3 --allow-existing "$env_dir"
    (
        configure_uv_network "$profile"
        "$UV" pip sync --python "$env_dir/bin/python" --require-hashes --index-strategy unsafe-best-match "$lock_file"
    )
    "$UV" pip check --python "$env_dir/bin/python"
    if [[ "$profile" == "$CUDA_PROFILE" ]]; then
        "$env_dir/bin/python" "$ROOT/tests/check_torch.py" --require-cuda
    fi
    printf '%s\n' "$profile" > "$env_dir/.profile"
    cp -- "$lock_file" "$KIT_HOME/locks/$name-$profile.txt"
    "$env_dir/bin/python" -c "import importlib.metadata as m; print('$name:', m.version('$requirement'))"
}
require_env() {
    local name=$1
    [[ -x "$KIT_HOME/envs/$name/bin/python" ]] || die "尚未安装 $name，请先运行 bash scripts/install-$name.sh。"
    if [[ "$name" != isaacsim ]]; then
        local profile_file="$KIT_HOME/envs/$name/.profile"
        [[ -s "$profile_file" ]] || die "$name 安装尚未完成，请重跑 bash scripts/install-$name.sh。"
        case "$(<"$profile_file")" in
            cpu|"$CUDA_PROFILE") ;;
            *) die "$name 使用旧版计算环境。请备份 $KIT_HOME/envs/$name 后重新安装。" ;;
        esac
    fi
}
python_device() {
    local name=$1
    require_env "$name"
    if [[ "$DEVICE" == cpu ]]; then SELECTED_DEVICE=cpu; return; fi
    if [[ "$(<"$KIT_HOME/envs/$name/.profile")" == "$CUDA_PROFILE" ]]; then
        "$KIT_HOME/envs/$name/bin/python" "$ROOT/tests/check_torch.py" --require-cuda
        SELECTED_DEVICE=cuda
    else
        [[ "$DEVICE" != cuda ]] || die '当前环境为 CPU 版本，请重新安装 CUDA 环境。'
        SELECTED_DEVICE=cpu
    fi
}
write_json_result() {
    local name=$1 value=$2
    printf '%s\n' "$value" > "$KIT_HOME/results/$name.json"
}
fetch_whisper_sample() {
    fetch 'https://raw.githubusercontent.com/openai/whisper/31243bad24cc746f07d4c8bfdd2d974872cb1803/tests/jfk.flac' \
        "$KIT_HOME/cache/jfk.flac" '63a4b1e4c1dc655ac70961ffbf518acd249df237e5a0152faae9a4a836949715'
}
isaac_preflight() {
    local args=()
    ((EXPERIMENTAL == 0)) || args+=(--experimental)
    python3 "$ROOT/tests/check_isaacsim.py" "${args[@]}" --data-dir "$KIT_HOME" \
        --output "$KIT_HOME/results/isaacsim-preflight.json"
}
doctor() {
    python3 "$ROOT/tests/doctor.py" --output "$KIT_HOME/results/doctor.json"
    if [[ -e /var/run/reboot-required ]]; then log '系统提示需要重启。请在保存工作后重启，再测试驱动。'; fi
}
