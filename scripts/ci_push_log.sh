#!/usr/bin/env bash
# 把 CI 日志推到 `ci-logs` 分支 —— 本机读不到 Actions API，只能靠这条路看日志。
#
# 用法：bash scripts/ci_push_log.sh <job 名> <日志目录>
# 行为：把 <日志目录> 的内容放到 logs/<job>/<run_id>/ 下，追加到 ci-logs 分支再推。
#
# 两个坑（都踩过）：
#   1. 不能 `git add -A`：job 工作区里有 llama.xcframework（200MB+）和构建产物，
#      一起提交就超 GitHub 100MB 单文件上限，推送失败、日志全丢。这里只 `git add logs`。
#   2. 不能 `git checkout --orphan`：孤儿提交与 ci-logs 原历史没有关系，push 会被判
#      non-fast-forward 拒绝（第二次踩的坑，表现是 job 红了但分支上什么都没有）。
#      改成先 fetch 到 ci-logs 的那个提交、直接在上面加一层。
set -euo pipefail

JOB="${1:?用法: ci_push_log.sh <job> <src>}"
SRC="${2:?缺少日志目录}"
SHA="$(git rev-parse --short HEAD 2>/dev/null || echo nogit)"
RUN="${GITHUB_RUN_ID:-local}"
DIR="logs/${JOB}/${RUN}"

git config user.name "ci-log-bot"
git config user.email "ci-log-bot@users.noreply.github.com"

# 1. 在 ci-logs 的最新提交上开一个本地分支（历史连续，push 是快进）
if git fetch --depth=1 -q origin ci-logs 2>/dev/null; then
  git checkout -q -B ci-logs-build FETCH_HEAD --force
else
  # 分支还不存在：第一次创建
  git checkout -q --orphan ci-logs-build
  git rm -rfq --cached . 2>/dev/null || true
fi

# 2. 只写 logs/：其它未跟踪文件（框架、构建产物）保持未跟踪，不进索引
mkdir -p "$DIR"
cp -a "$SRC"/. "$DIR"/ 2>/dev/null || true
{
  echo "job=$JOB"
  echo "sha=$SHA"
  echo "run=$RUN"
  echo "ref=${GITHUB_REF:-local}"
  echo "time=$(date -u +%FT%TZ)"
} > "$DIR/meta.txt"

# 3. 只提交 logs/，快进推送
git add -f logs
git commit -qm "ci-log: ${JOB} ${SHA} run=${RUN}" || { echo "没有变化"; exit 0; }
git push -q origin HEAD:ci-logs
echo "日志已推到 ci-logs: ${DIR}"
