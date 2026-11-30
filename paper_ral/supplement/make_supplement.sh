#!/usr/bin/env bash
# Builds the RA-L multimedia attachment (one zip of data and code, no text or figures beyond ReadMe.txt and
# Summary.txt) from the files committed in this repository. Usage: bash paper_ral/supplement/make_supplement.sh OUT.zip
set -euo pipefail
out=$(realpath -m "${1:?usage: make_supplement.sh OUT.zip}")
repo=$(cd "$(dirname "$0")/../.." && pwd)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
dst="$tmp/supplement"; mkdir -p "$dst/scripts"
cp "$repo/paper_ral/supplement/"{ReadMe.txt,Summary.txt,recount.py} "$dst/"
cp "$repo/scripts/"{paired_stats.py,exact_bootstrap.py} "$dst/scripts/"
cd "$repo"
{ ls results/*/episodes.jsonl results/oft_spatial_reference/states_*/EVAL-*.txt \
     results/controls/*/episodes.jsonl results/controls/summary.json \
     results/second_suite/*/episodes.jsonl results/second_suite/summary.json; } | while read -r f; do
  mkdir -p "$dst/$(dirname "$f")"; cp "$f" "$dst/$f"
done
if grep -rIil "trong\b\|lhtrongai\|tronghle\|hoang\|gmail\|github.com/lh" "$dst"; then
  echo "identifying string found, zip not written" >&2; exit 1
fi
rm -f "$out"; (cd "$tmp" && TZ=UTC find supplement -exec touch -d '2026-11-30 00:00:00' {} + && zip -qrX "$out" supplement)
ls -l "$out"
