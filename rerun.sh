#!/bin/sh
# Re-run with the internal-lane fix. Originals in results/eval are untouched.
# Run from the folder holding this script, wherever the repository is checked out.
cd "$(dirname "$0")" || exit 1
echo "=== $(date -u +%H:%M) calibration B3 (fixed)"
until [ -f results/calib_fixed_B3.json ]; do python3 -I calibrate2.py B3 >> calib_fx.log 2>&1; done
echo "=== $(date -u +%H:%M) calibration P (fixed)"
until [ -f results/calib_fixed_P.json ]; do python3 -I calibrate2.py P >> calib_fx.log 2>&1; done
V3=$(python3 -c "import json;w=json.load(open('results/calib_fixed_B3.json'))['winner'];print(w['vc'],w['ratio'],w['persist'])")
VP=$(python3 -c "import json;w=json.load(open('results/calib_fixed_P.json'))['winner'];print(w['vc'],w['ratio'],w['persist'])")
echo "=== $(date -u +%H:%M) frozen (fixed): B3 $V3 | P $VP"
until [ "$(ls results/eval_fixed/*.json 2>/dev/null | wc -l)" -ge 200 ]; do
  python3 -I run_batch.py B1,B2 S1,S2,S3,S4,S5 1-10 results/eval_fixed >> eval_fx.log 2>&1
  python3 -I run_batch.py B3 S1,S2,S3,S4,S5 1-10 results/eval_fixed $V3 naive >> eval_fx.log 2>&1
  python3 -I run_batch.py P  S1,S2,S3,S4,S5 1-10 results/eval_fixed $VP model >> eval_fx.log 2>&1
done
echo "=== $(date -u +%H:%M) DONE"
