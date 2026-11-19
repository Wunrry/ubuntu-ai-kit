#!/usr/bin/env bash
# 维护者入口：更新锁文件后，必须重新执行真实推理测试。
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
UV=${AI_KIT_HOME:-$HOME/.local/share/ubuntu-ai-kit}/tools/bin/uv
[[ -x "$UV" ]] || { printf '先运行 scripts/install-base.sh\n' >&2; exit 1; }
cd "$ROOT"
# shellcheck source=config/versions.env
source config/versions.env
for profile in cpu "$CUDA_PROFILE"; do
    for component in whisper yolo; do
        "$UV" pip compile "config/$component.in" --override "config/$profile.txt" \
            --python-version 3.12 --python-platform x86_64-unknown-linux-gnu \
            --extra-index-url "https://download.pytorch.org/whl/$profile" \
            --index-strategy unsafe-best-match --generate-hashes --emit-index-url \
            --output-file "locks/$component-$profile.txt"
    done
done
