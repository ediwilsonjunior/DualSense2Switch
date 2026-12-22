#!/usr/bin/env bash
# Publica logs do CI na branch `ci-logs` (pasta = nome do job), para leitura via git.
# Uso: ci_publish_logs.sh <pasta> <arquivo>...   Requer GITHUB_TOKEN, GITHUB_REPOSITORY e permissão contents: write.
set -uo pipefail
dir="$1"; shift
url="https://x-access-token:${GITHUB_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
work="$(mktemp -d)"
if ! git clone -q --depth 1 --branch ci-logs "$url" "$work" 2>/dev/null; then
  git init -q -b ci-logs "$work"
  git -C "$work" remote add origin "$url"
fi
git -C "$work" config user.name "github-actions"
git -C "$work" config user.email "github-actions@users.noreply.github.com"
rm -rf "${work:?}/$dir"; mkdir -p "$work/$dir"
for f in "$@"; do [ -f "$f" ] && cp "$f" "$work/$dir/"; done
{ echo "commit=${GITHUB_SHA}"; echo "run=${GITHUB_RUN_ID}"; echo "result=${CI_RESULT:-unknown}"; date -u +%FT%TZ; } > "$work/$dir/INFO.txt"
git -C "$work" add -A
git -C "$work" commit -q -m "logs ${dir} ${GITHUB_SHA::7}" || exit 0
for i in 1 2 3; do
  git -C "$work" push -q origin ci-logs && exit 0
  git -C "$work" pull -q --rebase origin ci-logs
done
exit 0
