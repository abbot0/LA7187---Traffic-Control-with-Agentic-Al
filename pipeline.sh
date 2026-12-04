#!/bin/sh
# Full re-run with the patched code. Every stage skips work already on disk, so this is restartable.
# Run from the folder holding this script, wherever the repository is checked out.
cd "$(dirname "$0")" || exit 1
echo "=== $(date -u) B3 calibration"
until [ -f results/calib_B3.json ]; do python3 -I calibrate.py B3 >> calib_B3.log 2>&1; done
echo "=== $(date -u) forecaster history"
until [ "$(ls results/train/*.json 2>/dev/null | wc -l)" -ge 225 ]; do
  python3 -I run_batch.py B2 S1,S2,S3,S4,S5 201-245 results/train >> train_gen.log 2>&1; done
echo "=== $(date -u) forecaster training"
[ -f models/forecaster.pt ] || python3 -I train_forecast.py > train_forecast.log 2>&1
echo "=== $(date -u) P calibration"
until [ -f results/calib_P.json ]; do python3 -I calibrate.py P >> calib_P.log 2>&1; done
echo "=== $(date -u) evaluation runs"
VC3=$(python3 -c "import json;w=json.load(open('results/calib_B3.json'))['winner'];print(w['vc'],w['ratio'],w['persist'])")
VCP=$(python3 -c "import json;w=json.load(open('results/calib_P.json'))['winner'];print(w['vc'],w['ratio'],w['persist'])")
echo "frozen B3: $VC3 | frozen P: $VCP"
until [ "$(ls results/eval/*.json 2>/dev/null | wc -l)" -ge 200 ]; do
  python3 -I run_batch.py B1,B2 S1,S2,S3,S4,S5 1-10 results/eval >> eval.log 2>&1
  python3 -I run_batch.py B3 S1,S2,S3,S4,S5 1-10 results/eval $VC3 naive >> eval.log 2>&1
  python3 -I run_batch.py P  S1,S2,S3,S4,S5 1-10 results/eval $VCP model >> eval.log 2>&1
done
echo "=== $(date -u) analysis"
python3 -I aggregate.py results/eval > aggregate_out.txt 2>&1
python3 -I analyze.py > analyze_out.txt 2>&1
echo "=== $(date -u) DONE"
