#!/bin/sh
cd /home/claude/sumo_study
for P in 2400 2800 3000 3200 3400 3600; do
  python3 -I run_batch.py B2 S2x$P 301-305 results/sweep >> sweep.log 2>&1
  python3 -I run_batch.py B3 S2x$P 301-305 results/sweep 0.85 1.5 3 naive >> sweep.log 2>&1
  python3 -I run_batch.py P  S2x$P 301-305 results/sweep 0.85 1.7 3 model >> sweep.log 2>&1
  echo "done $P $(date -u +%H:%M)"
done
