#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")" && pwd)
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
# shellcheck source=lib/power.sh
source "$ROOT/lib/power.sh"
# shellcheck source=lib/install.sh
source "$ROOT/lib/install.sh"
# shellcheck source=lib/test.sh
source "$ROOT/lib/test.sh"

usage() {
    cat <<'HELP'
Ubuntu AI Kit — Ubuntu 24.04 x86_64
用法：bash kit.sh <命令> [组件] [选项]
  install base|driver|whisper|realtime|ollama|yolo|isaacsim|all
  test    base|driver|whisper|realtime|microphone|ollama|yolo|isaacsim|all
  run     whisper|realtime|yolo|isaacsim [传给程序的参数...]
  doctor                         保存环境检查报告
  check-isaacsim                  Isaac Sim 5.1 硬件预检
安装/测试选项：
  --device auto|cpu|cuda          默认 auto；K620 自动用 CPU
  --experimental                允许显存低于 16 GB 的 RTX 实验安装 Isaac Sim
环境变量：AI_KIT_HOME（默认 ~/.local/share/ubuntu-ai-kit）
          AI_KIT_KEEP_AWAKE=0（跳过安装期间的临时防休眠）
安装时请求 sudo 认证并自动续期；请以普通用户运行。
install all / test all 包含实时识别，不包含 Isaac Sim 和驱动安装。
驱动需单独安装，重启后再继续；脚本不自动重启。
HELP
}

command_name=${1:---help}
case "$command_name" in -h|--help|help) usage; exit 0 ;; esac
shift
component=
case "$command_name" in
    install|test|run) component=${1:-}; [[ -n "$component" ]] || die '缺少组件名称；运行 bash kit.sh --help'; shift ;;
    doctor|check-isaacsim) ;;
    *) usage; exit 2 ;;
esac
DEVICE=auto
EXPERIMENTAL=0
if [[ "$command_name" != run ]]; then
    while (($#)); do
        case "$1" in
            --device) (($# >= 2)) || die '--device 缺少参数'; DEVICE=$2; shift 2 ;;
            --experimental) EXPERIMENTAL=1; shift ;;
            -h|--help) usage; exit 0 ;;
            *) die "未知参数：$1" ;;
        esac
    done
    case "$DEVICE" in auto|cpu|cuda) ;; *) die '--device 只能为 auto、cpu 或 cuda' ;; esac
    if ((EXPERIMENTAL)) && [[ "$component" != isaacsim && "$command_name" != check-isaacsim ]]; then
        die '--experimental 仅用于 Isaac Sim。'
    fi
fi
# 在产生系统修改或请求密码之前校验命令。
case "$command_name:$component" in
    install:base|install:driver|install:whisper|install:realtime|install:ollama|install:yolo|install:isaacsim|install:all|test:base|test:driver|test:whisper|test:realtime|test:microphone|test:ollama|test:yolo|test:isaacsim|test:all|run:whisper|run:realtime|run:yolo|run:isaacsim|doctor:|check-isaacsim:) ;;
    *) die "不支持的命令或组件：$command_name $component" ;;
esac
check_host
init_paths
init_log "$command_name-${component:-environment}"
trap 'stop_sleep_inhibitor; cleanup' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'report_error "$?" "$LINENO"' ERR
case "$command_name" in
    install)
        # flock 防止两个安装进程同时改变环境或 systemd 配置。
        exec 9>"$KIT_HOME/install.lock"
        flock -n 9 || die '已有安装任务正在运行，请等待结束。'
        if [[ "$component" == isaacsim ]]; then isaac_preflight; fi
        start_sudo
        start_sleep_inhibitor
        "install_${component}"
        ;;
    test) "test_${component}" ;;
    run) "run_${component}" "$@" ;;
    doctor) doctor ;;
    check-isaacsim) isaac_preflight ;;
esac
