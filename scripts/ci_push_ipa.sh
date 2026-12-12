#!/usr/bin/env bash
# 把打包好的 ipa 推到 `ipa` 分支 —— 本机读不到 Actions API，产物只能靠这条路取。
#
# 用法：bash scripts/ci_push_ipa.sh <ipa 文件> [sha256 文件]
# 行为：分支上**只保留最新一份**（孤儿提交 + 强推），避免每跑一次就在历史里
#       多压一份几十 MB 的二进制。
#
# 两个坑：
#   1. 不要在 job 工作区里直接 checkout/commit —— 那里有 llama.xcframework 和构建产物，
#      `git add -A` 会撞 GitHub 100MB 单文件上限。这里用一个独立的临时仓库。
#   2. 仓库是私有的，push 走 CI 的 checkout 凭据（actions/checkout 已配好 origin），
#      所以临时仓库用 `git init` 后手动加 remote，而不是复制 .git。
set -euo pipefail

IPA="${1:?用法: ci_push_ipa.sh <ipa 文件> [sha256 文件]}"
SUMF="${2:-}"
SHA="$(git rev-parse --short HEAD 2>/dev/null || echo nogit)"
RUN="${GITHUB_RUN_ID:-local}"
NAME="$(basename "$IPA")"
ORIGIN_URL="$(git config --get remote.origin.url)"

WORK="$(mktemp -d)"
cd "$WORK"
git init -q
git config user.name "ci-ipa-bot"
git config user.email "ci-ipa-bot@users.noreply.github.com"
git remote add origin "$ORIGIN_URL"
git checkout -q --orphan ipa
cp "$IPA" "./$NAME"
if [ -n "$SUMF" ] && [ -f "$SUMF" ]; then
  cp "$SUMF" "./$NAME.sha256"
else
  ( command -v sha256sum >/dev/null && sha256sum "./$NAME" || shasum -a 256 "./$NAME" ) > "./$NAME.sha256"
fi
{
  echo "sha=$SHA"
  echo "run=$RUN"
  echo "ref=${GITHUB_REF:-local}"
  echo "time=$(date -u +%FT%TZ)"
  echo "bytes=$(wc -c < "./$NAME" | tr -d ' ')"
} > commit-meta.txt
git add "./$NAME" "./$NAME.sha256" commit-meta.txt
git commit -qm "ipa: ${SHA} run=${RUN}"
git push -q --force origin HEAD:ipa
echo "ipa 已推到 ipa 分支：${NAME}（$(( $(wc -c < "./$NAME") / 1048576 )) MB）"
