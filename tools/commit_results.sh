#!/usr/bin/env bash
# Rebuild results index/README table and commit+push everything under results/ (used by standalone workflows).
set -euo pipefail
MSG="${1:?commit message}"
export PYTHONPATH=src
python -m apisim report
{ echo "## ${MSG}"; cat results/INDEX.md; } >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add results README.md
if git diff --cached --quiet; then echo "nothing to commit"; exit 0; fi
git commit -m "${MSG} [skip ci]"
for i in 1 2 3 4 5; do
  git pull --rebase --autostash origin "${GITHUB_REF_NAME}" && git push origin "HEAD:${GITHUB_REF_NAME}" && break
  sleep $((RANDOM % 10 + 5))
done
