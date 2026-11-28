#!/usr/bin/env bash
# BM-2: write the ALDI script through the app's own router, one forced creative route per run.
# Sequential on purpose: the billed cost of a run is the OpenRouter credit delta around it.
# Usage: bash benchmarks/model_selection/run_script_bench.sh <tag> <provider:model> [<tag> <route> ...]
set -u
cd "$(dirname "$0")/../.."
OUT=benchmarks/model_selection/results/script
mkdir -p "$OUT"
set -a; . <(grep -E '^MEDIA_HOUSE_SECRET_' .env | tr -d '\r'); set +a
# BM-2 forced a reasoning value from outside; since roadmap R1 the app sends its own per route,
# so BENCH_REASONING=null leaves the app's setting untouched.
export BENCH_REASONING=${BENCH_REASONING:-'{"effort": "low"}'}
# BM_SRC: run a frozen copy of src/ (later edits in the tree cannot change a running series).
if [ -n "${BM_SRC:-}" ]; then export PYTHONPATH=$(wslpath -w "$BM_SRC"); fi
export WSLENV="MEDIA_HOUSE_SECRET_GEMINI_API_KEY:MEDIA_HOUSE_SECRET_GROQ_API_KEY:MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY:BENCH_REASONING:PYTHONPATH"
credits() { curl -s https://openrouter.ai/api/v1/credits -H "Authorization: Bearer $MEDIA_HOUSE_SECRET_OPENROUTER_API_KEY" | python3 -c "import json,sys;print(json.load(sys.stdin)['data']['total_usage'])"; }
while [ $# -ge 2 ]; do
  tag=$1; route=$2; shift 2
  dir="$OUT/$tag"; mkdir -p "$dir"
  before=$(credits); t0=$(date +%s)
  uv.exe run --no-sync --extra documents python -u benchmarks/model_selection/script_bench_entry.py \
    --brief scratch/aldi-brief-extracted.txt --client ALDI --year 2026 --preset free_only \
    --route "$route" --output "$dir" --allow-remote-ai > "$dir/run.log" 2>&1
  rc=$?; t1=$(date +%s); sleep 25; after=$(credits)
  python3 -c "import json;print(json.dumps({'tag':'$tag','route':'$route','rc':$rc,'wall_s':$t1-$t0,'billed_usd':round($after-$before,5),'reasoning':__import__('os').environ['BENCH_REASONING']}))" | tee "$dir/meta.json"
done
