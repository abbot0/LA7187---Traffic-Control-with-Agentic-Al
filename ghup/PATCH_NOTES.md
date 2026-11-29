# Safety-rule patch — 22 Nov 2026

Adds the two items the guide asked for. Both were described in the methodology record before they
existed in the code; they now exist.

## 1. Hard guard: no lane change before t = 30 min

`run_sim.py`, `LaneController`. New constant `NO_SWITCH_BEFORE_S = 1800` and constructor argument
`no_switch_before_s`. `decide()` returns before any switch can be initiated while `t < 1800`.

Because the input window is zero-padded before 30 min and a recurrent network is not monotonic in its
inputs, the padded region is out of distribution and no assumption is made about the forecast it
produces. The guard is therefore a hard rule, not a model property.

Every refused decision that would otherwise have fired is counted in `guard_blocked_decisions` and
written to the event log as `guard blocked switch (t < 1800 s)`. Each run also records
`first_switch_time_s`, so the rule can be checked from the run output alone.

## 2. Closed-swing-lane violation counter

`run_sim.py`, new class `SwingLaneMonitor`, stepped every simulation second for every method.

A vehicle already on the lane when it closes is draining legally and is grandfathered. Any vehicle id
seen on a closed swing lane that was not present at closure is a violation, counted once. Results:
`swing_lane_violations` (count) and `swing_lane_violation_log` (time, direction, vehicle id).

This runs on the full corridor, for all four methods, unlike `smoke_test/`, which only shows that the
permission mechanism works in isolation.

## Unit test

    python3 -I test_guard.py

Runs without SUMO and without the trained forecaster — TraCI is stubbed. Exit status 0 means all passed.

    T1  no switch before t = 1800 s under a sustained 2,700 veh/h on A against 480 veh/h on B
    T2  the same demand does produce a switch once t >= 1800 s, so the guard is not blocking everything
    T3  every refused decision is counted and logged
    T4  B3's measured-flow estimate is strictly reduced by zero padding (a property of a sum)

Output of the run on 22 Nov 2026:

    T1 pass: no switch in the first 1800 s under 2,700 veh/h on A
    T2 pass: first switch initiated at t = 1800 s (guard expires at 1800 s)
    T3 pass: 27 trigger-satisfying decisions refused and logged
    T4 pass: B3 estimate 1200 veh/h unpadded vs 400 veh/h padded

    All tests passed.

## Verification runs

One run per method on S2 seed 1, with the patched code (`results/verify/`):

| Method | swing_lane_violations | guard_blocked_decisions | first_switch_time_s |
|---|---|---|---|
| B1 | 0 | n/a | n/a |
| B2 | 0 | n/a | n/a |
| B3 | 0 | 0 | 2940 |

These three runs demonstrate the new instrumentation. They are not a result set.

## Still pending

The evaluation runs in the current record were produced before this patch, so they carry no
`swing_lane_violations`, `guard_blocked_decisions` or `first_switch_time_s` fields. The full set
(5 scenarios x 4 methods x 10 seeds, plus the two calibration grids) must be repeated with this code
before any corridor-wide safety figure is reported as measured. The forecaster weights also need
regenerating, since `models/forecaster.pt` was lost with the previous working environment.
