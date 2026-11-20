# shellcheck shell=bash

start_sleep_inhibitor() {
    if [[ "${AI_KIT_KEEP_AWAKE:-1}" == 0 ]]; then
        log '已按 AI_KIT_KEEP_AWAKE=0 跳过防休眠。'
        return 0
    fi

    if command -v systemd-inhibit >/dev/null; then
        # Only the lock holder runs with sudo. It exits at EOF when the
        # installer closes the coprocess pipe; nothing is saved to disk.
        coproc AI_KIT_SLEEP_LOCK {
            sudo -n -- systemd-inhibit --no-ask-password --what=sleep:idle --mode=block \
                --who='Ubuntu AI Kit' --why='Installing software and downloading dependencies' \
                /bin/bash -c 'printf "ready\n"; IFS= read -r _ || true' 9>&- || exit "$?"
        }
        local ready_fd=${AI_KIT_SLEEP_LOCK[0]:-} reply
        if [[ -n "$ready_fd" ]] && IFS= read -r -t 5 -u "$ready_fd" reply && [[ "$reply" == ready ]]; then
            log '安装期间已临时阻止自动休眠。笔记本请接电并保持开盖。'
            return 0
        fi
        stop_sleep_inhibitor
    fi

    log '警告：无法启用临时防休眠，安装将继续。请在 Ubuntu「设置 → 电源」关闭自动挂起，并保持笔记本开盖。'
}

stop_sleep_inhibitor() {
    local hold_fd=${AI_KIT_SLEEP_LOCK[1]:-}
    if [[ -n "$hold_fd" ]]; then
        exec {hold_fd}>&-
    fi
}
