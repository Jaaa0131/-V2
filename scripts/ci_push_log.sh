#!/usr/bin/env bash
# 把 CI 日志推到 `ci-logs` 分支 —— 本机读不到 Actions API，只能靠这条路看日志。
#
# 用法：bash scripts/ci_push_log.sh <job 名> <日志目录>
# 行为：把 <日志目录> 的内容放到 logs/<job>/<run_id>/ 下，追加到 ci-logs 分支再推。
#
# 关键约束：**只提交 logs/ 目录**。job 的工作区里有 llama.xcframework（200MB+）、
# 编译产物、模拟器 bundle，`git add -A` 会把它们一起塞进提交、超 GitHub 100MB 单文件上限，
# 结果是推送失败、日志丢光（第一版就踩了这个坑）。这里改成：先把旧日志导出到临时目录，
# 清空工作区，只写 logs/ 再提交。
set -euo pipefail

JOB="${1:?用法: ci_push_log.sh <job> <src>}"
SRC="${2:?缺少日志目录}"
SHA="$(git rev-parse --short HEAD 2>/dev/null || echo nogit)"
RUN="${GITHUB_RUN_ID:-local}"
DIR="logs/${JOB}/${RUN}"

git config user.name "ci-log-bot"
git config user.email "ci-log-bot@users.noreply.github.com"

# 1. 先把已有日志导出（放在仓库外，免得被 clean 掉）
OLD="$(mktemp -d)"
if git fetch --depth=1 -q origin ci-logs 2>/dev/null; then
  git archive FETCH_HEAD | tar -x -C "$OLD" 2>/dev/null || true
fi

# 2. 换到孤儿分支并清掉工作区（只留 .git）
git checkout -q --orphan ci-logs-new 2>/dev/null || git checkout -q -B ci-logs-new
git rm -rfq --cached . 2>/dev/null || true
find . -mindepth 1 -maxdepth 1 ! -name '.git' -exec rm -rf {} + 2>/dev/null || true

# 3. 旧日志 + 新日志
if [ -d "$OLD/logs" ]; then cp -a "$OLD/logs/." logs/ 2>/dev/null || true; fi
mkdir -p "$DIR"
cp -a "$SRC"/. "$DIR"/ 2>/dev/null || true
{
  echo "job=$JOB"
  echo "sha=$SHA"
  echo "run=$RUN"
  echo "ref=${GITHUB_REF:-local}"
  echo "time=$(date -u +%FT%TZ)"
} > "$DIR/meta.txt"

# 4. 只加 logs/，提交，推
git add -f logs
git commit -qm "ci-log: ${JOB} ${SHA} run=${RUN} [skip ci]" || { echo "没有变化"; exit 0; }
git push -q origin HEAD:ci-logs
echo "日志已推到 ci-logs: ${DIR}"
