#!/bin/sh
# Demand-capacity sweep. Diagnostic only; not part of the reported results.
#
# Runs from the repository root regardless of where it is checked out: this script
# lives in diagnostics/, so step up one level.
cd "$(dirname "$0")/.." || exit 1

# Corrected-network thresholds, matching results/eval_fixed. An earlier version of this
# script used 0.85/1.5/3 and 0.85/1.7/3, which were calibrated against the faulty
# network; results produced with those settings are withdrawn.
OUT=results/sweep_fixed
for P in 2400 2800 3000 3200 3400 3600; do
  python3 -I run_batch.py B2 S2x$P 301-305 $OUT                 >> sweep_fixed.log 2>&1
  python3 -I run_batch.py B3 S2x$P 301-305 $OUT 0.85 1.5 2 naive >> sweep_fixed.log 2>&1
  python3 -I run_batch.py P  S2x$P 301-305 $OUT 0.85 1.3 3 model >> sweep_fixed.log 2>&1
  echo "done $P $(date -u +%H:%M)"
done
