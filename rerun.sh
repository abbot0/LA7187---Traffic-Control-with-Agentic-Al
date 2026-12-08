#!/bin/sh
# Full reproduction on the corrected network. The invalidated first run set in
# results/eval is never touched.
#
# Runs from the folder holding this script, wherever the repository is checked out.
cd "$(dirname "$0")" || exit 1
set -u

fail() { echo "ERROR: $*" >&2; exit 1; }

# --- preconditions, checked before anything long starts ----------------------
python3 -I -c "import libsumo, torch, numpy, scipy" 2>/dev/null \
  || fail "dependencies missing. Run: pip install -r requirements.txt"
[ -f models/forecaster.pt ] || fail "models/forecaster.pt not found. Run train_forecast.py first."
[ -f network/corridor.net.xml ] || python3 build_network.py || fail "network build failed"

# --- calibration -------------------------------------------------------------
# Each stage is attempted a bounded number of times. A stage that keeps failing
# stops the script with its log, rather than looping for ever.
run_until() {           # run_until <file-test-command> <max-attempts> <description> <command...>
  _test=$1; _max=$2; _what=$3; shift 3
  _n=0
  while ! eval "$_test"; do
    _n=$((_n + 1))
    [ "$_n" -gt "$_max" ] && fail "$_what did not complete after $_max attempts. See the log."
    echo "    attempt $_n of $_max: $_what"
    "$@" || echo "    (command exited non-zero; retrying)"
  done
}

echo "=== $(date -u +%H:%M) calibration B3 (corrected network)"
run_until '[ -f results/calib_fixed_B3.json ]' 3 "B3 calibration" \
  sh -c 'python3 -I calibrate2.py B3 >> calib_fx.log 2>&1'

echo "=== $(date -u +%H:%M) calibration P (corrected network)"
run_until '[ -f results/calib_fixed_P.json ]' 3 "proposed-method calibration" \
  sh -c 'python3 -I calibrate2.py P >> calib_fx.log 2>&1'

V3=$(python3 -c "import json;w=json.load(open('results/calib_fixed_B3.json'))['winner'];print(w['vc'],w['ratio'],w['persist'])") \
  || fail "could not read the B3 winner from results/calib_fixed_B3.json"
VP=$(python3 -c "import json;w=json.load(open('results/calib_fixed_P.json'))['winner'];print(w['vc'],w['ratio'],w['persist'])") \
  || fail "could not read the proposed-method winner from results/calib_fixed_P.json"
echo "=== $(date -u +%H:%M) frozen: B3 $V3 | P $VP"

# --- evaluation --------------------------------------------------------------
# A file count cannot show that the right runs are present: 200 files could be the
# wrong 200. Every expected scenario/method/seed is checked individually, through the
# same validator the batch runner uses, so a wrong, stale or unprovenanced record is
# caught rather than counted.
echo "=== $(date -u +%H:%M) 200 evaluation runs"
check_all() {
  python3 - "$V3" "$VP" <<'PY'
import sys, os, glob
sys.path.insert(0, os.getcwd())
from run_batch import inspect, MODEL, NET
v3 = tuple(float(x) for x in sys.argv[1].split()); v3 = (v3[0], v3[1], int(v3[2]))
vp = tuple(float(x) for x in sys.argv[2].split()); vp = (vp[0], vp[1], int(vp[2]))
SET = {"B1": (None, None), "B2": (None, None), "B3": (v3, "naive"), "P": (vp, "model")}
bad = []
for sc in ("S1", "S2", "S3", "S4", "S5"):
    for m in ("B1", "B2", "B3", "P"):
        thr, fc = SET[m]
        vc, ra, pe = thr if thr else (0.0, 0.0, 0)
        for sd in range(1, 11):
            f = os.path.join("results", "eval_fixed", f"{sc}_{m}_seed{sd}.json")
            if not os.path.exists(f):
                bad.append(f"{sc}/{m}/seed{sd}: missing"); continue
            verdict, why = inspect(f, m, vc, ra, pe, fc, MODEL, NET, sc, sd)
            if verdict != "ok":
                bad.append(f"{sc}/{m}/seed{sd}: {verdict} -- {why.splitlines()[0]}")
stray = [os.path.basename(x) for x in glob.glob("results/eval_fixed/*_seed*.json")]
expected = {f"{sc}_{m}_seed{sd}.json" for sc in ("S1","S2","S3","S4","S5")
            for m in ("B1","B2","B3","P") for sd in range(1, 11)}
for s in sorted(set(stray) - expected):
    bad.append(f"{s}: unexpected file in the run set")
if bad:
    print(f"{len(bad)} of 200 expected runs not usable:")
    for b in bad[:15]:
        print("   ", b)
    if len(bad) > 15:
        print(f"    ... and {len(bad)-15} more")
    sys.exit(1)
print("all 200 expected runs present, valid and from this network and forecaster")
PY
}

attempt=0
while ! check_all; do
  attempt=$((attempt + 1))
  [ "$attempt" -gt 3 ] && fail "evaluation runs did not complete after 3 attempts. See eval_fx.log."
  echo "    attempt $attempt of 3"
  python3 -I run_batch.py B1,B2 S1,S2,S3,S4,S5 1-10 results/eval_fixed >> eval_fx.log 2>&1
  python3 -I run_batch.py B3    S1,S2,S3,S4,S5 1-10 results/eval_fixed $V3 naive >> eval_fx.log 2>&1
  python3 -I run_batch.py P     S1,S2,S3,S4,S5 1-10 results/eval_fixed $VP model >> eval_fx.log 2>&1
done
echo "=== $(date -u +%H:%M) DONE"
