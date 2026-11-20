# shellcheck shell=bash

index_responds_quickly() {
    local seconds
    # HEAD avoids transferring the package index. Ignore .curlrc so the probe
    # cannot inherit retries or other options that defeat the time limit.
    seconds=$(LC_ALL=C curl --disable --silent --fail --head --location \
        --connect-timeout 2 --max-time 4 --output /dev/null \
        --write-out '%{time_starttransfer}' "$1") || return 1
    LC_ALL=C awk -v seconds="$seconds" 'BEGIN {
        exit !(seconds ~ /^[0-9]+([.][0-9]+)?$/ && seconds > 0 && seconds <= 1)
    }'
}

configure_uv_network() {
    local profile=$1 selection='保守' offline=${UV_OFFLINE:-}
    # Short probes cannot predict whether large transfers will stall. Keep the
    # read timeout and retry budget even when the indexes respond quickly.
    export UV_HTTP_TIMEOUT="${UV_HTTP_TIMEOUT:-${UV_REQUEST_TIMEOUT:-${HTTP_TIMEOUT:-300}}}"
    export UV_HTTP_RETRIES="${UV_HTTP_RETRIES:-10}"
    export UV_HTTP_CONNECT_TIMEOUT="${UV_HTTP_CONNECT_TIMEOUT:-30}"

    if [[ -n "${UV_CONCURRENT_DOWNLOADS:-}" ]]; then
        selection='用户配置'
        export UV_CONCURRENT_DOWNLOADS
    else
        export UV_CONCURRENT_DOWNLOADS=2
        case "${offline,,}" in
            true|1|yes|on) selection='离线，不探测' ;;
            *)
                # CUDA and Isaac Sim have large wheels; limit concurrency even
                # when their package indexes are responsive.
                if [[ "$profile" == cpu ]] && command -v curl >/dev/null; then
                    if index_responds_quickly 'https://pypi.org/simple/uv/' &&
                       index_responds_quickly 'https://download.pytorch.org/whl/cpu/torch/'; then
                        UV_CONCURRENT_DOWNLOADS=4
                        selection='索引响应快'
                    else
                        selection='索引响应慢或探测失败'
                    fi
                fi
                ;;
        esac
    fi
    log "uv 网络（$profile，$selection）：读取超时 ${UV_HTTP_TIMEOUT}s，连接超时 ${UV_HTTP_CONNECT_TIMEOUT}s，重试 ${UV_HTTP_RETRIES} 次，下载并发 ${UV_CONCURRENT_DOWNLOADS}"
}
