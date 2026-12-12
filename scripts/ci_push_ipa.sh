#!/usr/bin/env bash
# 把打包好的 ipa 推到 `ipa` 分支 —— 本机读不到 Actions API，产物只能靠这条路取。
#
# 用法：bash scripts/ci_push_ipa.sh <ipa 文件> [sha256 文件]
# 行为：分支上**只保留最新一份**（孤儿提交 + 强推），避免每跑一次就在历史里
#       多压一份几十 MB 的二进制。
#
# 三个坑（都踩过）：
#   1. 不要在 job 工作区里直接 checkout/commit —— 那里有 llama.xcframework 和构建产物，
#      `git add -A` 会撞 GitHub 100MB 单文件上限。这里用一个独立的临时仓库。
#   2. 临时仓库没有凭据！actions/checkout 是用 `http.https://github.com/.extraheader`
#      注入 token 的，只存在于工作区那个仓库的 config 里。新起的 `git init` 推不上去，
#      表现为 job 红、`ipa` 分支根本没建出来。所以要把 http.* 配置搬过去。
#   3. `git checkout --orphan` 在裸的新仓库里可以，但要在 add 之前做；
#      先 add 再 checkout 会把文件留在索引里，提交出来是空的。
set -euo pipefail

IPA="${1:?用法: ci_push_ipa.sh <ipa 文件> [sha256 文件]}"
SUMF="${2:-}"

# 参数是相对路径的话，先转绝对 —— 脚本后面会 cd 到临时仓库，
# 相对路径会在那里失效（表现：`cp: app/...ipa: No such file or directory`）。
IPA="$(cd "$(dirname "$IPA")" && pwd)/$(basename "$IPA")"
if [ -n "$SUMF" ]; then
  SUMF="$(cd "$(dirname "$SUMF")" && pwd)/$(basename "$SUMF")"
fi
echo "ipa=$IPA"
test -s "$IPA" || { echo "ipa 文件不存在或为空：$IPA"; exit 2; }

# —— 在「当前仓库」里取信息，必须放在 cd 之前 ——
SHA="$(git rev-parse --short HEAD 2>/dev/null || echo nogit)"
RUN="${GITHUB_RUN_ID:-local}"
ORIGIN_URL="$(git config --get remote.origin.url)"
HTTP_CFG="$(git config --local --list | grep -E '^http\..*\.extraheader' || true)"
echo "origin=$ORIGIN_URL"
echo "http cfg lines: $(printf '%s' "$HTTP_CFG" | grep -c . || true)"
NAME="$(basename "$IPA")"

WORK="$(mktemp -d)"
echo "work=$WORK"
cd "$WORK"
git init -q
git config user.name "ci-ipa-bot"
git config user.email "ci-ipa-bot@users.noreply.github.com"
git remote add origin "$ORIGIN_URL"

# 把 checkout 注入的鉴权头搬进临时仓库（坑 2）
if [ -n "$HTTP_CFG" ]; then
  while IFS= read -r kv; do
    [ -z "$kv" ] && continue
    k="${kv%%=*}"
    v="${kv#*=}"
    git config "$k" "$v"
  done <<< "$HTTP_CFG"
fi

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
git push --force origin HEAD:ipa
echo "ipa 已推到 ipa 分支：${NAME}（$(( $(wc -c < "./$NAME") / 1048576 )) MB）"
