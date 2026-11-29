#!/bin/sh
# Full reproduction. Several hours on 2 cores; the two calibration grids dominate.
# Every stage skips work whose output already exists, so this can be restarted.
set -e
cd "$(dirname "$0")"

python3 -I test_guard.py                                          # safety rules (no SUMO needed)
python3 build_network.py                                          # network + signal programs b1/b2
python3 -I run_batch.py B2 S1,S2,S3,S4,S5 201-245 results/train   # forecaster history
python3 -I train_forecast.py                                      # LSTM vs GRU -> models/forecaster.pt
python3 -I calibrate.py B3                                        # 27-candidate grid, seeds 101-110
python3 -I calibrate.py P

# Evaluation runs with the frozen winners from results/calib_B3.json and results/calib_P.json
# Thresholds are read from the calibration files, never hard-coded here, so the evaluation runs
# cannot drift away from the frozen winners.
W3=$(python3 -c "import json;w=json.load(open('results/calib_B3.json'))['winner'];print(w['vc'],w['ratio'],w['persist'])")
WP=$(python3 -c "import json;w=json.load(open('results/calib_P.json'))['winner'];print(w['vc'],w['ratio'],w['persist'])")
echo "frozen winners -- B3: $W3 | Proposed: $WP"
python3 -I run_batch.py B1,B2 S1,S2,S3,S4,S5 1-10 results/eval
python3 -I run_batch.py B3    S1,S2,S3,S4,S5 1-10 results/eval $W3 naive
python3 -I run_batch.py P     S1,S2,S3,S4,S5 1-10 results/eval $WP model

python3 -I aggregate.py results/eval
python3 -I analyze.py
