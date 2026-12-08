# AI-Based Predictive Dynamic Lane Allocation

Forecast-driven reversible-lane allocation with adaptive traffic signals, evaluated in SUMO.

Capstone project LA7187 — Traffic Control with Agentic AI.

## Project aim

On urban corridors with strongly directional (tidal) peak demand the lane split is fixed, so one
direction queues while the opposite direction has spare capacity. Adaptive signals redistribute green
time but cannot add a lane to the busy direction, and reactive reversible-lane schemes change the lane
only after the imbalance has appeared.

This project asks whether forecasting 15-minute directional demand and driving a reversible-lane policy
from that forecast reduces average delay per vehicle compared with (1) fixed-time signals, (2) adaptive
signals alone, and (3) reactive lane allocation, when all four are tested on identical traffic scenarios
and random seeds.

The study is **simulation only**. It covers one 1.0 km signalised corridor (speed limit 50 km/h) with two
lanes per direction and one reversible median lane. Opening and closing the swing lane is modelled as a
lane-permission change in SUMO, standing in for bollard or road-stud actuation. No hardware is built and
no deployment is claimed. Out of scope: city-wide networks, physical deployment, legal approval,
driver-behaviour studies, pedestrians and cyclists, accidents.

**Figures here are measured outcomes, not targets.** Everything reported comes from the corrected run
set in `results/eval_fixed/`, with every scenario included whether or not the proposed method wins, and
`verify_paper.py` re-checks each number against the saved run records. An earlier revision of this file
said no figure here was a demonstrated improvement; that was written while the results were invalid, and
it is superseded.

## Team

- Ayush Mehta
- Manthan Mehra

Both members follow the single agreed Final Team Methodology, so the corridor, forecast horizon,
lane-clearance safety rule, scenarios, baselines and metrics are identical across the team's work.

## Data source, licence and permissions

All data is simulated. No personal data is collected or processed, so no consent is required.

- Demand is a **synthetic** profile defined in `gen_demand.py`. No public count data is used, so no data
  licence applies to the demand.
- SUMO is open source under EPL-2.0.
- Vehicles are passenger cars with SUMO default car-following and driver parameters, unchanged between
  methods.
- Route files are generated once per scenario and seed and then frozen, so every method sees identical
  arrivals and comparisons are paired.

## Scenarios

Rates are vehicles per hour per direction (A / B), linearly interpolated between the listed minutes.
Each run is 130 minutes; the first 10 minutes are warm-up and are excluded from the metrics.

| Scenario | Pattern |
|---|---|
| S1 | Balanced: 1,200 / 1,200 throughout |
| S2 | Morning tidal: 1,200/1,200 to t=30; ramp to 2,400/800 by t=50; hold to t=100; back to 1,200/1,200 by t=120 |
| S3 | Evening tidal: S2 with directions swapped |
| S4 | S2 plus three 5-minute +20% surges on the heavy direction, drawn per seed between t=50 and t=95, at least 10 min apart |
| S5 | Reversal: peak on A, then crossing over to a peak on B mid-run |

Side streets carry a constant 250 veh/h per approach, through traffic only. Arrivals are Poisson, with a
burst rule applying a x1.2 multiplier to a 5-minute bin with probability 0.10, drawn from the seed.

Seed sets do not overlap: evaluation 1–10, calibration 101–110, forecaster history 201–245
(train 201–230, validation 231–235, test 236–245).

## Methods compared

| Key | Method |
|---|---|
| `B1` | Fixed-time signals, static lanes (90 s cycle; main 50 s green, side 30 s green; swing lane closed) |
| `B2` | SUMO actuated signals, static lanes (main 15–60 s, side 8–30 s, gap 3.0 s) |
| `B3` | Actuated signals + reactive lane allocation from the measured last-15-minute flow |
| `P`  | Actuated signals + forecast-driven lane policy (the proposed method) |

B3 and the proposed method share the same trigger and revert rules, the same 10-minute hold, the same cap
of 4 switches per hour and the same clearance sequence. They differ in whether the lane decision uses a
measured flow or a forecast **and** in their calibrated thresholds, because each policy is calibrated
separately on the same grid: B3 runs ratio 1.5 with persistence 2, the proposed method ratio 1.3 with
persistence 3. The contrast between them therefore separates anticipation from reallocation, but it does
not isolate the forecast input by itself.

**Clearance sequence.** Close the lane entry and show a 20 s warning; wait until the lane is observed empty
and about 72 s of free-flow traversal has passed; allow a 5 s buffer; open the lane in the new direction.
If the lane is not empty after 180 s the switch is cancelled, the previous direction is reopened, and the
cancellation is logged.

## Forecaster

An LSTM and a GRU of the same size (1 layer, 64 units, dropout 0.1, Adam 1e-3, batch 64, up to 100 epochs,
early stopping patience 10) are each trained over 3 seeds. The model with the lower mean validation MAE is
selected; if the two are within 1%, the GRU is selected. No other selection is permitted.

Input: the last 30 one-minute counts per direction. Output: the total count per direction over the next
15 minutes, converted to veh/h by multiplying by 4. Forecasts refresh every 60 s.

On the run set recorded in `results/forecast_results.json`, the two models fell within 1% on mean
validation MAE, so the **GRU** was selected by the pre-set rule. The selected weights are in
`models/forecaster.pt`.

### Start of run

Counting starts at t=0, so the 10-minute warm-up is excluded from the metrics only, not from the history.
Before t=30 min the input window is left-padded with zeros. No assumption is made about what a recurrent
network outputs for a padded window — it is outside the training distribution and the result is not
necessarily lower than the true value. The safeguard is therefore a hard rule, not a model property: the
policy may not change the lane before t=30 min. For B3 the start-up effect can be stated exactly, because
its estimate is a sum of counts, and zero-padding strictly reduces a sum.

## Calibration

Thresholds are not fixed by the method. B3 and the proposed method each run the same 27-candidate grid on
seeds 101–110 over S2–S5: v/c trigger {0.85, 0.90, 0.95} x ratio {1.3, 1.5, 1.7} x persistence {2, 3, 4}.
The winner is the candidate with the lowest mean delay that stays within 4 switches per hour, and it is
frozen before any evaluation run.

Settings frozen on the corrected network (full candidate tables in `results/calib_fixed_B3.json` and
`results/calib_fixed_P.json`):

| Method | v/c trigger | Ratio | Persistence |
|---|---|---|---|
| B3 | 0.85 | 1.5 | 2 |
| Proposed | 0.85 | 1.3 | 3 |

The two differ in ratio and persistence as well as in input. That is a deliberate consequence of
calibrating each policy on its own terms, since the threshold a forecast calls for need not be the one a
measurement calls for, and it is why the B3 contrast does not isolate the forecast input by itself.

Both winners sit inside the 4-switches-per-hour cap. Superseded calibrations, kept here as history: a
grid run before the 30-minute guard existed gave the proposed method 0.95 / 1.3 / 2; a grid run on the
faulty network gave 0.85 / 1.5 / 3 for B3 and 0.85 / 1.7 / 3 for the proposed method, with tables in
`results/calib_B3.json` and `results/calib_P.json`. Neither set appears in any reported result.

The values 0.90 / 1.5 / 3 that appear in earlier methodology drafts were pre-calibration defaults and are
examples only.

## Install

Environment captured from the machine that produced the runs, raw output in `environment.txt`:
Linux 6.18 x86-64, Python 3.13.18, eclipse-sumo 1.28.0, libsumo 1.28.0, traci 1.28.0, sumolib 1.28.0,
PyTorch 2.15.0, numpy 2.5.3, scipy 1.18.1, matplotlib 3.11.2. All pinned in `requirements.txt`.
(History: an earlier revision of this file recorded Python 3.13.16 and PyTorch 2.14.1; those came
from a previous environment whose runs were discarded and are not the versions behind any reported
result.)

### Setting up on a new computer

From a clean checkout, in order. Nothing outside `requirements.txt` is needed; SUMO comes from
PyPI, so there is no separate SUMO install and no `SUMO_HOME` to set.

```sh
# 1. Python 3.13 (3.11 or later works; the pinned versions were captured on 3.13.18)
python3 --version

# 2. Isolated environment, so the pinned versions cannot collide with anything else
python3 -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Dependencies, all of them, pinned
pip install -r requirements.txt

# 4. Confirm the toolchain before running anything long
python3 -I -c "import libsumo, torch, numpy, scipy, matplotlib, sklearn; print('imports ok')"

# 5. Tests that need no SUMO and no prior run set (seconds)
python3 -I test_guard.py      # the 30-minute switching guard
python3 -I test_skip.py       # batch-runner reuse rules

# 6. Build the network, then one simulation run end to end (about a minute)
python3 build_network.py
python3 -I run_sim.py --scenario S2 --method B2 --seed 1 --out results/smoke
```

Step 6 should print a run record and write `results/smoke/S2_B2_seed1.json`. On the machine that
produced the published results that run gives delay 23.3845 s, throughput 7675 and 7788 vehicles;
the same three numbers on a new machine mean the toolchain is correct. A transcript of this
sequence executed in an empty directory is in `evidence/clean_install.log`.

Disk: a clean clone is about 4 MB. A full reproduction writes about 2.6 GB, of which the two calibration
grids are 2.3 GB and the forecaster history 234 MB; the 200 evaluation runs add 92 MB, of which 52 MB is
compressed tripinfo output and 40 MB the frozen demand files. Time: a single run is a few
seconds, and the calibration grids dominate the total.

## How to run

Full sequence, in order. **`./rerun.sh` performs all of it on the corrected network and is the command
to use.**

> **History, not instructions.** `run_all.sh` and `pipeline.sh` reproduce the *original, invalidated*
> run set: they use the pre-fix thresholds (0.85/1.5/3 for B3 and 0.85/1.7/3 for the proposed method)
> and write to `results/eval`. They are kept so the discarded experiment stays reproducible and are
> not to be used for new work. Every command below uses the corrected network, the corrected
> calibration files and `results/eval_fixed`.

**The two lane policies do not differ only in their input.** B3 runs v/c 0.85, ratio 1.5, persistence 2;
the proposed method runs v/c 0.85, ratio 1.3, persistence 3. Each was calibrated separately on the same
27-candidate grid, so they differ in thresholds as well as in forecast versus measured flow, and the
comparison between them does not isolate the forecast input by itself.

```sh
# 0. Dependencies
pip install -r requirements.txt

# 1. Safety rules and batch-skip logic (both run without SUMO)
python3 -I test_guard.py
python3 -I test_skip.py

# 2. Network and signal programs (B1 static, B2 actuated)
python3 build_network.py

# 3. Simulated history for the forecaster (B2, static lanes, seeds 201-245)
python3 -I run_batch.py B2 S1,S2,S3,S4,S5 201-245 results/train

# 4. Train LSTM and GRU, select by validation MAE -> models/forecaster.pt
python3 -I train_forecast.py

# 5. Calibration grids on the corrected network, seeds 101-110, S2-S5
python3 -I calibrate2.py B3      # -> results/calib_fixed_B3.json
python3 -I calibrate2.py P       # -> results/calib_fixed_P.json

# 6. Evaluation runs on seeds 1-10 with the frozen winners
python3 -I run_batch.py B1,B2 S1,S2,S3,S4,S5 1-10 results/eval_fixed
python3 -I run_batch.py B3    S1,S2,S3,S4,S5 1-10 results/eval_fixed 0.85 1.5 2 naive
python3 -I run_batch.py P     S1,S2,S3,S4,S5 1-10 results/eval_fixed 0.85 1.3 3 model

# 7. Tables, confidence intervals and paired tests
python3 -I aggregate.py results/eval_fixed
python3 -I analyze_fixed.py      # -> results/final_summary_fixed.json, final_means_fixed.csv

# 8. Figures, forecaster benchmark, and a check of every number quoted in the paper
python3 -I make_figures_fixed.py
python3 -I model_bakeoff3.py
python3 -I verify_paper.py            # parses paper/LA7187_paper_IEEE.tex and checks its numbers
```

`rerun.sh` reads the frozen winners out of the calibration JSON rather than hard-coding them, so steps 5
and 6 cannot drift apart. It checks dependencies, the forecaster and the network before starting anything
long, and it does not accept a file count as evidence that the run set is complete: it validates all 200
expected scenario/method/seed combinations individually through the same validator the batch runner uses,
reports any that are missing, stale or unprovenanced, flags unexpected files in the folder, and stops with
a named error rather than retrying for ever.

Single run, for inspection or debugging:

```sh
python3 -I run_sim.py --scenario S2 --method P --seed 1 --vc 0.85 --ratio 1.3 --persist 3 --out results/test
```

**Restartability.** A run whose output JSON already exists is skipped, so an interrupted batch restarts with
the same command. Before skipping, the runner validates the file. It must parse, carry every metric the
analysis reads, and match the scenario, seed and method requested — a file named `S2_P_seed1.json` whose
body holds S3 seed 9 is refused, not counted. Lane runs must record the thresholds requested. Every run
must record the SHA-256 of the network it came from, and proposed-method runs the SHA-256 of the
forecaster checkpoint; a **missing** hash is refused exactly like a differing one, because a result that
cannot show which model and network produced it must not enter a run set. A truncated or incomplete file
is reported and re-run; anything that fails provenance aborts the batch rather than mixing run sets. Results are
written atomically, so a run killed mid-write leaves no partial file behind. `test_skip.py` covers all of
this and needs no SUMO.

Batches use all but one core. A single run takes a few seconds; the two calibration grids are 1,080 runs
each and dominate the total time.

## Repository layout

| Path | Contents |
|---|---|
| `build_network.py` | Corridor network, swing-lane copies, fixed-time and actuated signal programs |
| `gen_demand.py` | Demand generation per scenario and seed |
| `run_sim.py` | One run: simulation loop, lane controller, clearance, metrics |
| `run_batch.py` | Parallel batches of runs |
| `forecast_model.py`, `train_forecast.py` | LSTM/GRU definition, training, model selection |
| `calibrate.py` | 27-candidate grid and winner selection |
| `analyze.py`, `aggregate.py` | Means, 95% confidence intervals, paired t-test and Wilcoxon |
| `network/` | Generated network and signal program files |
| `models/forecaster.pt` | Selected forecaster weights |
| `test_guard.py` | Unit test for the 30-minute guard; needs no SUMO |
| `evidence/clean_install.log` | Transcript of install and one run in an empty directory |
| `model_bakeoff3.py` | Supplementary benchmark of 9 forecasters under the corrected thresholds |
| `calibrate2.py`, `rerun.sh` | Calibration and full reproduction on the corrected network |
| `analyze_fixed.py`, `make_figures_fixed.py` | Tables and figures from `results/eval_fixed` |
| `verify_paper.py` | Parses the paper's three tables and its prose claims, then recomputes each from `results/eval_fixed/` and compares. 108 numbers; no expected value is stored in the script, so editing the paper changes what is checked. Takes an optional path to another `.tex` |
| `paper/` | Paper source and built PDF, the target of `verify_paper.py` |
| `test_skip.py` | Unit tests for batch-skip validation; needs no SUMO |
| `diagnostics/` | Post-hoc validity checks: lane utilisation, lane-change model sweep, capacity sweep |
| `make_figures.py`, `figures/` | Figures from the original faulty-network run set, kept so the correction is auditable; superseded by `figures_fixed/` |
| `model_bakeoff.py`, `model_bakeoff2.py` | Earlier forecaster benchmarks, run before the network fix; superseded by `model_bakeoff3.py`, which is the one reported |
| `sel_agree.py` | Trigger agreement of the selected GRU checkpoint against perfect foresight under the frozen thresholds; needs `results/train/` from the evidence folder |
| `PATCH_NOTES.md` | Dated record of the safety-rule patch of 22 Nov and what in the code it changed |
| `environment.txt` | Interpreter, package and SUMO versions of the machine the runs were produced on |
| `requirements.txt` | Pinned dependency versions |
| `MANIFEST.sha256` | SHA-256 of every committed file; verify with `sha256sum -c MANIFEST.sha256` |

## Where evidence is stored

Per-run records are written as JSON, one file per scenario, method and seed. Each record holds the run's
settings, its seed, the demand metadata, the full lane-switch log with the time and duration of every
clearance, the count of cancelled switches, and all metrics.

**What is in this repository, and what is not.** The per-run JSON records for both evaluation sets *are*
committed: `results/eval_fixed/` holds the 200 corrected runs behind every reported figure and
`results/eval/` the 200 invalidated ones, about 1.2 MB each, so every number in the paper can be checked
against raw output from a clean clone with no extra downloads. What is not committed is the compressed
SUMO `tripinfo` output beside each run (52 MB per set) and the calibration and forecaster-history run
folders (`results/calib_fixed/` 2.3 GB, `results/train/` 234 MB); those are in the shared evidence folder,
and the calibration *winners* are committed as `results/calib_fixed_B3.json` and `results/calib_fixed_P.json`.
Rows below marked *(evidence folder)* are the ones not in the repository.

| Path | Contents |
|---|---|
| `results/train/` *(evidence folder)* | Forecaster history runs (seeds 201–245) |
| `results/calib_fixed/` *(evidence folder)* | Calibration runs on the corrected network, one folder per grid candidate |
| `results/calib_fixed_B3.json`, `results/calib_fixed_P.json` | Full candidate tables and the selected winners |
| `results/forecast_results.json` | LSTM and GRU validation and test errors, baselines, selected model |
| `results/model_bakeoff3.json` | Nine-forecaster benchmark under the corrected thresholds |
| `results/eval_fixed/` | **Per-run records behind every reported result**, seeds 1–10, all four methods, committed |
| `results/eval/` | The original, invalidated run set, preserved unchanged for comparison, committed |
| `results/comparison/corrected_vs_original.txt` | The two run sets side by side |
| `results/final_means_fixed.csv` | Mean and 95% CI half-width per scenario, method and metric |
| `results/final_summary_fixed.json` | Means plus paired comparisons with percentage change and p-values |
| `figures_fixed/` | Figures regenerated from the corrected set |

Raw SUMO `tripinfo` output is compressed next to each run and is not committed, at 52 MB per run set.
Everything derived from it — all metrics and the full lane-switch log with the time and duration of every
clearance — is inside the committed per-run JSON.

The shared methodology evidence folder for the course portal is linked in the project record. It holds
everything in this repository plus the per-run records listed above, so the two together are the complete
evidence set.

## Metrics

Average delay per vehicle and travel time; mean and maximum queue length per direction; congestion
duration, meaning the time a downstream stop-line queue exceeds 150 m, sampled every 10 s; throughput;
switches per hour, cancelled switches, and unnecessary switches, defined as a switch reversed within
20 minutes of completion and applied equally to B3 and the proposed method; and forecast MAE, RMSE and
floored MAPE.

The percentage error measure is labelled **floored MAPE** wherever it appears: the denominator is replaced
by 1 veh/h whenever an actual value falls below 1 veh/h. The number of scored windows using the floor is
reported alongside the figure; if no window uses it, floored MAPE equals ordinary MAPE, and that is stated
rather than assumed.

Forecast error is scored only on complete windows — a full 30-minute input and a full 15 minutes of actual
counts afterwards — so no padded window and no partial end-of-run window is scored.

The independent unit for every statistical comparison is one run, that is one seed within one scenario,
giving n = 10 per scenario and method. Confidence intervals are taken across those 10 seeds within a
scenario, and paired tests compare two methods seed by seed. Results are never pooled across scenarios,
and individual vehicles are never treated as independent observations.

## Network fault found 30 November, and the corrected re-run

A first complete 200-run evaluation set showed no benefit from the lane policy in any scenario and a
+33% delay penalty under surge demand. Adding the lane-utilisation metric that the approved
methodology lacked revealed why.

**The fault.** When netconvert builds the network it assigns vehicle-class permissions to the short
junction-internal lanes, inheriting them from the directional lane each one continues. The swing lane
is built closed, so its internal continuation through J2 (`:J2_7_2`) was built closed with it, and
`traci.lane.setAllowed` on the directional lane at runtime did not change it. The lane could be
entered and had no exit through the junction. Across all 200 runs of that set it discharged zero
vehicles and carried 0.0% of its direction's flow. `traci.lane.getBestLanes` reports 0.0 m of usable
continuation for it, which is the direct confirmation. `diagnostics/lane_flow.py`.

**The fix.** `LaneController._set` now applies the same permission to every internal lane returned by
`traci.lane.getLinks(lane)[i][4]` for the lane being changed, resolved once per lane and cached.

**The re-run.** Both calibration grids were re-run from scratch on seeds 101-110, because the original
thresholds had been tuned against an unusable lane, and the full 200-run evaluation set was re-run.
Corrected results are in `results/eval_fixed/`; the original set is kept unchanged in `results/eval/`.
The side-by-side is `results/comparison/corrected_vs_original.txt`.

Frozen thresholds on the corrected network: **B3 0.85 / 1.5 / 2** and **proposed 0.85 / 1.3 / 3**.

**Corrected swing-lane use**, share of its direction's discharged flow while allocated: 21.3% in S2,
21.7% in S4, 16.0% in S5, against 0.0% everywhere in the original set. Occupancy share and flow share
are now recorded as separate fields in every run record; an earlier revision of this file reported
occupancy share as if it were share of traffic, which it is not.

**Withdrawn.** A revision of this file before 30 November attributed low swing-lane use to SUMO's
keep-right behaviour and `departLane="best"`, and reported a lane-change-parameter sweep as evidence
that the sign of the result depended on driver parameters. That diagnosis was wrong. The cause was the
internal-lane permission above. The lane-change sweep was run on the faulty network and its numbers
should not be used.

**Insertion ceiling.** Corridor throughput caps near 3,300 veh/h because vehicles enter at the start
of a 1 km edge. The test bed cannot be driven deep into oversaturation. This finding stands; it does
not involve the swing lane. `diagnostics/diag4.py`.

**Demand generator ceiling.** The thinning ceiling of 3,000 veh/h is part of the random stream, so it
is kept for S1-S5 to preserve reproducibility. One consequence: in S4 a +20% surge landing on a +20%
burst bin reaches 3,456 veh/h and is clipped to 3,000. S1, S2, S3 and S5 peak at 2,880 and are never
clipped. The clipping lowers S4 demand.

## Headline results (corrected set)

Mean delay per vehicle, seconds, 10 seeds per cell:

| Scenario | B1 fixed | B2 actuated | B3 reactive | Proposed |
|---|---|---|---|---|
| S1 balanced | 25.5 | 17.2 | 17.2 | 17.2 |
| S2 morning tidal | 185.2 | 26.3 | 18.6 | 18.4 |
| S3 evening tidal | 195.1 | 27.2 | 18.4 | 18.3 |
| S4 surges | 237.3 | 38.5 | 19.0 | 18.9 |
| S5 mid-run reversal | 116.4 | 25.2 | 19.8 | 18.7 |

Proposed vs B2: -30.2% S2, -33.0% S3, -51.0% S4, -25.8% S5, all p < 0.001 paired t and p = 0.002
Wilcoxon; S1 -0.3%, not significant.

Proposed vs B3, which separates anticipation from reallocation but, being separately calibrated, does
not isolate the forecast input alone: S5 -5.7% (p_t < 0.001, p_w = 0.002); S2 -1.2%
(p_t = 0.008, p_w = 0.010) which is 0.2 s per vehicle; S1, S3, S4 not significant on either test. Under
balanced demand the two policies reach the same delay by different behaviour: B3 never switches in S1,
while the proposed method switches 11 times across its ten S1 runs, in four of them, and all four are
unnecessary by the 20-minute rule.

## Status and known gaps

Current as of 4 December 2026. Earlier statements in this file about pending work are history and
are labelled as such.

- **Complete.** Both calibration grids and the full 200-run evaluation set were executed with the
  code in this repository, including the 30-minute guard and the swing-lane violation counter.
  Calibration finished and the thresholds were frozen before any evaluation run. Every per-run
  record carries the guard count, first-switch time and violation count.
- **Measured safety record**, all 200 runs: zero vehicles on a closed swing lane, zero cancelled
  clearances, earliest switch at t = 1,800 s exactly (the guard boundary), 17 decisions refused by
  the guard. These are saved run summaries, not a claim about real roads.
- **History.** A revision of this file before 24 November described the guard and the violation
  counter as not yet implemented, and a revision before 29 November gave the proposed method's
  thresholds as 0.95 / 1.3 / 2 from a calibration made before the guard existed. Both statements are
  superseded. A revision before 30 November gave the frozen settings as 0.85 / 1.5 / 3 for B3 and
  0.85 / 1.7 / 3 for the proposed method; those came from calibration on the faulty network. The
  settings behind every result reported here are 0.85 / 1.5 / 2 for B3 and 0.85 / 1.3 / 3 for the
  proposed method.

### Changing settings: use a new output folder

`run_batch.py` skips any run whose output JSON already exists, which makes an interrupted batch
cheap to restart. The hazard is that re-running with different thresholds into the same folder would
silently keep the old results. Two protections are in place. The runner now compares the thresholds
recorded inside an existing file against the ones requested and refuses to skip on a mismatch,
reporting the conflict instead; a result that records no threshold at all is refused rather than
skipped. The runner also compares the forecaster checkpoint and the network against the SHA-256 hashes
stored in each result, and refuses a folder whose runs came from a different model or a different
network. And `rerun.sh` reads the frozen winners from `results/calib_fixed_B3.json` and
`results/calib_fixed_P.json` rather than carrying hard-coded numbers that can drift from the
calibration. When you deliberately change settings, write to a new folder, for
example `results/eval_vc090`, and keep the old one.

### Known limits of the study

- Entry counts for the forecaster come from vehicle departures into the corridor, not from detectors.
- Delay is SUMO `timeLoss` plus insertion delay, so vehicles held at insertion are not ignored.
- The B2 actuated behaviour follows SUMO's actuated controller and has not been separately verified
  against the SUMO documentation.
- Synthetic demand, default driver parameters, one corridor, no field validation, and a clearance
  rule modelled as a permission change rather than a physical or legal design.

## Licence

Code in this repository is for coursework. SUMO is used under EPL-2.0.
