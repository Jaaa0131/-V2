#!/usr/bin/env bash
# 把 CI 日志推到 `ci-logs` 分支 —— 本机读不到 Actions API，只能靠这条路看日志。
#
# 用法：bash scripts/ci_push_log.sh <job 名> <日志目录>
# 行为：把 <日志目录> 的内容放到 logs/<job>/<run_id>/ 下，追加到 ci-logs 分支再推。
#       失败分支保留历史（不 force），方便对比「这次和上次是不是同一个错」。
set -euo pipefail

JOB="${1:?用法: ci_push_log.sh <job> <src>}"
SRC="${2:?缺少日志目录}"
SHA="$(git rev-parse --short HEAD 2>/dev/null || echo nogit)"
RUN="${GITHUB_RUN_ID:-local}"
DIR="logs/${JOB}/${RUN}"

git config user.name "ci-log-bot"
git config user.email "ci-log-bot@users.noreply.github.com"

# 拿旧的 ci-logs 分支当底座，没有就开个孤儿分支
if git fetch --depth=1 -q origin ci-logs 2>/dev/null; then
  git checkout -q -B ci-logs FETCH_HEAD
else
  git checkout -q --orphan ci-logs
  git rm -rfq . 2>/dev/null || true
fi

mkdir -p "$DIR"
cp -a "$SRC"/. "$DIR"/ 2>/dev/null || true
{
  echo "job=$JOB"
  echo "sha=$SHA"
  echo "run=$RUN"
  echo "ref=${GITHUB_REF:-local}"
  echo "time=$(date -u +%FT%TZ)"
} > "$DIR/meta.txt"

git add -f -A
git commit -qm "ci-log: ${JOB} ${SHA} run=${RUN} [skip ci]" || { echo "没有变化"; exit 0; }
git push -q origin HEAD:ci-logs
echo "日志已推到 ci-logs: ${DIR}"
