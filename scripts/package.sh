#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
PARENT=$(dirname -- "$ROOT")
NAME=$(basename -- "$ROOT")
ARCHIVE="$PARENT/$NAME.tar.gz"
if [[ "$(git -C "$ROOT" rev-parse --show-toplevel 2>/dev/null)" != "$ROOT" ]]; then
    printf '打包失败：请在工具包自己的 Git 仓库中审核并暂存发布文件。\n' >&2
    exit 1
fi
stage=$(mktemp -d "$PARENT/.ai-kit-package.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
# 只发布 Git 索引中的文件；本地日志、缓存和未暂存的修改不会进入安装包。
git -C "$ROOT" checkout-index --all --prefix="$stage/$NAME/"
if [[ ! -f "$stage/$NAME/kit.sh" || ! -f "$stage/$NAME/README.md" ]]; then
    printf '打包失败：Git 索引缺少 kit.sh 或 README.md。\n' >&2
    exit 1
fi
if [[ -n "$(find "$stage/$NAME" -type l -print -quit)" ]]; then
    printf '打包失败：Git 索引中存在软链接。\n' >&2
    exit 1
fi
tar -czf "$stage/$NAME.tar.gz" -C "$stage" "$NAME"
mv -- "$stage/$NAME.tar.gz" "$ARCHIVE"
(cd "$PARENT" && sha256sum "$NAME.tar.gz" > "$NAME.tar.gz.sha256")
printf '安装包：%s\n校验文件：%s.sha256\n' "$ARCHIVE" "$ARCHIVE"
