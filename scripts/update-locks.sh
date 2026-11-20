#!/usr/bin/env bash
# 维护者入口：更新锁文件后，必须重新执行真实推理测试。
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
# shellcheck source=lib/common.sh
source "$ROOT/lib/common.sh"
[[ -x "$UV" ]] || die '先运行 bash scripts/install-base.sh'
cd "$ROOT"
for profile in cpu "$CUDA_PROFILE"; do
    (
        configure_uv_network "$profile"
        for component in whisper yolo; do
            "$UV" pip compile "config/$component.in" --override "config/$profile.txt" \
                --python-version 3.12 --python-platform x86_64-unknown-linux-gnu \
                --extra-index-url "https://download.pytorch.org/whl/$profile" \
                --index-strategy unsafe-best-match --generate-hashes --emit-index-url \
                --output-file "locks/$component-$profile.txt"
        done
    )
done
