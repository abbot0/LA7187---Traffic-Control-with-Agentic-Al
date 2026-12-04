# Forecast-Driven Reversible Lane Allocation with Adaptive Signal Control: A Controlled SUMO Study

**Ayush Mehta, Manthan Mehra**
Capstone LA7187 — Traffic Control with Agentic AI
Draft v1, 24 November 2026

> Drafting note for the team and the guide. Sections 1 to 3 are written and use only reviews that
> have been checked. Sections 4 to 6 are marked PENDING and carry the measured results that are
> already in the Step 8 evidence folder; they are written up but not yet polished. Every citation
> below is to a paper in our approved review list. Where a specific numeric claim is attributed to
> another author's paper, it is one we verified directly from that paper during review; all other
> references are cited at the level of their topic and contribution. Before submission each
> citation should be checked once more against its own review record.

---

## Abstract

Urban arterials with tidal demand carry a fixed lane split, so one direction queues while the
opposite direction holds spare capacity. Reversible lanes can move that capacity, but reassignment
requires clearing the lane, so a policy that reacts to present conditions delivers the lane after the
imbalance has formed. We evaluate whether driving a reversible median lane from a 15-minute
directional demand forecast improves on reactive allocation and on adaptive signals alone. A GRU
forecaster, selected over an LSTM by a validation rule fixed before training, feeds a lane policy with
explicit persistence, hysteresis, hold and switching-cap rules and a clearance sequence that aborts
if the lane does not empty. The policy is compared against fixed-time signals, actuated signals, and
an otherwise identical reactive policy driven by measured flow, across five demand scenarios and ten
shared random seeds in SUMO, with thresholds calibrated on disjoint seeds and frozen before
evaluation and all comparisons paired by seed. Against actuated signals the lane policy is worth a
great deal: delay falls by 25.8% to 51.0% in the four directional scenarios, peak-direction queues by
28.9% to 44.3%, and congestion duration to zero, with throughput unchanged and balanced demand
correctly left alone. Against the reactive policy, which is calibrated separately and so differs in its thresholds as well
as its input, the margin is narrow. Only where the heavy direction reverses mid-run does forecasting win clearly, by
5.7% (p < 0.001), acting eight minutes earlier; elsewhere the gap is at most 1.2% and mostly not
significant, and under balanced demand the forecast triggers switches the reactive policy correctly
declines to make. The forecaster does not appear to be the binding constraint: floored MAPE of 10.5% against 18.5% for
a last-interval baseline, and seven learned forecasters reproduce the static perfect-foresight lane
verdict within a 2.5-point band. No vehicle entered a closed lane across 200 runs. We
report in full an earlier complete run set, invalidated by a network-construction fault that the
lane-utilisation check exposed, and argue that a measure of treatment delivery belongs in any
protocol of this kind.

---

## 1. Introduction

Urban arterials frequently carry strongly directional, or tidal, demand. In a morning peak the
inbound direction may approach or exceed the capacity of its lanes while the outbound direction runs
well below capacity, and the pattern reverses in the evening. The lane allocation, however, is
usually fixed. The result is a structural inefficiency: physical capacity exists on the corridor but
sits on the wrong side of the centre line.

Two families of countermeasure are available. Adaptive signal control redistributes green time in
response to measured demand and is now standard practice; a substantial literature covers both
classical actuated control and, more recently, reinforcement-learning approaches [Miletic et al.,
2022; Yau et al., 2017; Noaeen et al., 2022; Xiao et al., 2026]. Signal control, however, cannot
move a lane. Reversible-lane schemes can, by assigning a median lane to whichever direction needs it
[Ampountolas et al., 2018; Li et al., 2023; Sun et al., 2024]. The two measures therefore address
different bottlenecks, and the interesting question is what a reversible lane adds once adaptive
signals are already in place.

A reversible lane also introduces a timing problem that a signal does not have. Reassigning a lane
requires clearing it, which takes on the order of two minutes on a one-kilometre corridor, during
which the lane carries no traffic in either direction. A policy that reacts to present conditions
therefore begins clearing only once the imbalance has already formed, and the lane becomes available
some minutes after it was needed. This suggests an anticipatory policy: forecast directional demand
over a horizon longer than the clearance time, and begin the switch before the imbalance arrives.
Short-term traffic forecasting is a mature field, and recurrent and graph-based models routinely
predict flows at 15-minute horizons with usable accuracy [Zhao et al., 2017; Li et al., 2018;
Yu et al., 2018; Wu et al., 2019; Qi et al., 2023; Hu et al., 2024].

Anticipation introduces a second risk. A policy driven by a noisy forecast near a decision threshold
can oscillate, and each spurious switch costs the corridor roughly two minutes of dead lane capacity.
An anticipatory reversible-lane policy is therefore only meaningful if it is coupled to explicit
stability machinery, and if the cost of switching is measured rather than assumed away.

This paper asks a deliberately narrow question. On a single signalised corridor with adaptive
signals already in place, does driving a reversible median lane from a 15-minute directional forecast
reduce delay compared with (i) fixed-time signals, (ii) adaptive signals alone, and (iii) an
otherwise identical policy driven by measured rather than forecast demand? The third comparison is
the central one: the reactive baseline shares every rule, threshold form, hold, cap and clearance procedure with the
proposed policy and differs in the source of the lane decision. It is not a pure manipulation of
that input alone: each policy is calibrated on its own grid, so the two also end up with different
thresholds (Section 3.7). The comparison is therefore between two separately tuned policies, one
anticipating and one reacting, and we read any difference as the combined effect of the input and of
the thresholds each input calls for. A clean isolation of anticipation would require both policies
to run at a common setting, which we have not done.

Our contributions are: (1) a forecast-driven reversible-lane policy with explicit persistence,
hysteresis, hold and switching-cap rules and a modelled clearance sequence that can abort itself;
(2) a controlled evaluation against fixed-time, adaptive and reactive baselines over five demand
scenarios and ten shared random seeds, with thresholds calibrated on disjoint seeds and frozen before
evaluation, and with paired per-seed statistics; and (3) a worked account of a network-construction fault that silently removed the treatment from an
entire 200-run experiment while leaving every outcome measure correct, together with the check that
caught it. On the corrected network the lane policy improves substantially on our configured
actuated baseline, while anticipation adds little over reaction except where demand reverses mid-run; we report both the size of the first effect and the narrowness of the second, because the
conditions under which forecasting does not pay are as useful to practitioners as the conditions
under which it does.

---

## 2. Related work

### 2.1 Reversible and tidal-flow lane control

Reversible-lane research divides broadly into network design, optimisation-based control, and
reactive control. At the design end, Conceição et al. formulate the Reversible Lane Network Design
Problem for smart cities, treating lane direction as a planning variable over a network. Cai et al.
(2023) optimise reversible lanes across an urban road network while explicitly accounting for the
adjustment time a switch consumes, which is the same cost our clearance sequence models. Sun et al.
(2024) propose a two-stage robust optimal signal control with reversible lanes for an isolated
intersection, coupling lane assignment and signal timing under demand uncertainty.

At the control end, Ampountolas and colleagues study motorway tidal-flow lane control and its optimal
control formulation, establishing that lane reassignment can be posed as a feedback control problem
rather than a scheduling one. Li et al. (2023) develop a dynamic lane-reversal strategy for
intelligent transportation settings, and Mao et al. (2020) design a real-time dynamic reversible lane
within a cooperative vehicle–infrastructure environment, reporting a 27.4% reduction in delay and a
13.5% reduction in emissions against a timing-control comparator. Zhou et al. (2020) address the
collaborative control of reversible lanes at intersections, and Xie et al. (2023) couple reversible
lane clearance explicitly with signal coordination, which is among the closest work to ours in
treating clearance as a first-class part of the control problem rather than an implementation detail.

Closest to our own question, however, is Liu et al. (2022), whose PEARL scheme pairs an attribute-
augmented bidirectional LSTM with a bi-level optimisation that maximises section throughput above
and minimises travel cost below, evaluated in VISSIM on 16.8 km of the tolled Guangfo Expressway.
The pairing of prediction with reversible-lane assignment is therefore not new, and we do not claim
it. PEARL also carries a reactive comparator: the same bi-level optimisation driven by current
rather than predicted demand. Prediction raises total throughput by 4.47% against no control where
the reactive optimiser reaches 2.97%, and turns a 17.5 s increase in mean travel time into an 11.6 s
reduction. The increment from anticipation is real and modest, which is the same shape of result we
report, in a very different setting. Three things separate that setting from ours. PEARL operates
between toll gates with no signal control, so the question of how much of a gain belongs to the lane
and how much to the signal plan does not arise; its optimisation explicitly excludes lane-change
effects and assumes homogeneous lanes, where we model lane changing microscopically and measure what
the reassigned lane discharges; and it fixes clearance at 15 minutes and revises the plan three
times a day, where we decide every 60 seconds under a switching cap with an abortable clearance and
report switching stability as an outcome.

Learning-based approaches have begun to appear. Dong et al. (2024) apply deep Q-learning to signal
transitions on urban arterial tidal lanes, aiming for fast and smooth transitions. Pérez-Méndez et
al. model adaptive reversible lanes with cellular automata, and Striewski et al. (2022) evaluate
adaptive approaches for tidal-flow lanes in urban road networks across a large simulation campaign in
Aimsun, reporting travel-time reductions of up to 81% for an occupancy-based rule under favourable
conditions. Lobonț and Pînzariu (2019) provide a case-study simulation of a reversible-lane
implementation in Synchro, and are notable for reporting a mixed outcome, with an improvement at one
intersection and a deterioration at another.

Two gaps motivate the present work. First, among the studies we reviewed the comparator is fixed-time control or an actuated plan whose
tuning is not described; none of them compares against an actuated controller whose calibration is
reported for the same corridor, so the marginal value of the lane over the signal is left unclear.
Second, switching stability is frequently handled implicitly or left to a tuned hysteresis constant,
and the frequency and cost of unnecessary switches are rarely reported as outcomes in their own right.

### 2.2 Short-term traffic forecasting

Short-term forecasting is the component that makes anticipation possible. Recurrent architectures are
well established for this task: Zhao et al. (2017) apply LSTM networks to short-term forecasting,
Zhang et al. use a genetic algorithm to optimise an LSTM, and Khan et al. (2023) survey LSTM-based
short-term prediction. Lee et al. (2021) classify
the field by input representation and technique, identify the RNN as the method of choice for
sequential traffic data with LSTM its most common variant, and report improvement over ARIMA and
historical-average baselines; notably, that survey names no error metrics anywhere, so it establishes
which methods are used rather than how much they gain. Broader reviews map the field from classical
to deep models [Zhang et al.; Gilani et al.; Ali and Mahmood, 2018].

Spatio-temporal graph models now dominate benchmark performance where network structure matters:
DCRNN [Li et al., 2018], STGCN [Yu et al., 2018] and Graph WaveNet [Wu et al., 2019] are the standard
reference points, with Jiang and Luo (2022) surveying the area. More recent work extends this with
attention and transformer components [Qi et al., 2023; Hu et al., 2024].

Our setting is a two-channel sequence task. The corridor does contain linked roads and two signalised
junctions, so spatial dependency is present, but we forecast each direction's entry flow separately
and the corridor carries only two directional streams, so we judged a graph representation
unnecessary rather than impossible. Section 4.4 supports that judgement empirically: a plain MLP
matches the recurrent models, which indicates little exploitable structure beyond the recent history
of each channel. We therefore use a single-layer recurrent model and treat the choice between LSTM
and GRU as a selection rule fixed before training rather than a tuning opportunity. The forecasting literature is
relevant to us less for architecture than for a methodological point: forecast accuracy is almost
always evaluated in isolation, against error metrics, and rarely against the downstream control
decision it is meant to inform. One of our findings is that the two can diverge sharply.

### 2.3 Adaptive signal control

Classical actuated control extends a green phase while vehicle gaps remain below a threshold and is
the practical baseline on most instrumented corridors. Reinforcement learning has been applied
extensively to signal control, and three systematic reviews cover the area from complementary angles
[Miletic et al., 2022; Noaeen et al., 2022; Xiao et al., 2026], with Yau et al. (2017) surveying the
earlier model and algorithm landscape and Zhang et al. providing a large-scale multi-agent
environment for city-scale experiments. We do not propose a new signal controller. We hold the signal
controller fixed across our three adaptive conditions precisely so that the lane policy is the only
variable, and we use SUMO's actuated controller as that fixed component.

### 2.4 Simulation and calibration

SUMO is the simulation platform [Krajzewicz et al., 2012; Lopez et al., 2018]. Calibration of
microscopic simulation to local conditions is itself an active topic, with Yavuz and Özen (2024) and
Chowdhury and Chakraborty (2024) addressing urban-network and heterogeneous-traffic calibration
respectively. We note explicitly that our study is not calibrated to a real corridor: demand is
synthetic and driver parameters are SUMO defaults. This is a deliberate scope limit, discussed in
Section 6, and it means our results speak to the relative ordering of control strategies under
controlled conditions rather than to absolute delay values at any real site.

---

## 3. Method

### 3.1 Scope and simulation environment

The study is simulation only, conducted in SUMO 1.28.0 driven through the TraCI Python interface at a
one-second step. The test bed is a single 1.0 km signalised corridor with a 50 km/h speed limit,
bounded by two signalised junctions, J1 and J2, each crossed by a single-lane side street carrying
through traffic only. Each direction has two through lanes plus one reversible median lane, referred
to below as the swing lane. Free-flow traversal of the corridor is approximately 72 s, a figure that
enters the clearance rule directly.

Reassigning a lane is modelled as a change of lane permissions, which stands in for bollard or
road-stud actuation. No hardware is modelled and no deployment is claimed. Out of scope: city-wide
networks, physical deployment, legal approval, driver-behaviour studies, pedestrians and cyclists,
and accidents.

**Implementation of the swing lane.** TraCI cannot reverse the direction of a lane at runtime. The
swing lane is therefore implemented as a third lane on each of the two directional edges, with
exactly one of the two copies open at any instant. A closed copy permits only the vehicle class
`authority`, which no vehicle in the study uses; an open copy permits `passenger`. Because each copy
belongs to its own directional edge and is reachable only by that direction's routes, no vehicle can
enter a copy against the flow. A standalone test confirms that the mechanism behaves as intended, and
a corridor-wide monitor described in Section 3.6 verifies it in every production run.

### 3.2 Demand scenarios

Demand is synthetic. Rates are specified in vehicles per hour per direction and interpolated linearly
between knots given in minutes from the start of a run. Five scenarios are used:

| Scenario | Description | Profile (A / B) |
|---|---|---|
| S1 | Balanced control condition | 1,200 / 1,200 throughout |
| S2 | Morning tidal peak | 1,200/1,200 to t=30; ramp to 2,400/800 by t=50; hold to t=100; return to 1,200/1,200 by t=120 |
| S3 | Evening tidal peak | S2 with directions exchanged |
| S4 | Tidal peak with surges | S2 plus three 5-minute +20% surges on the heavy direction (peak 2,880), start times drawn per seed between t=50 and t=95, at least 10 minutes apart |
| S5 | Mid-run reversal | Peak on A, crossing over to a peak on B between t=75 and t=95, then returning to balance |

Peak demand on the heavy direction is set so that it exceeds the capacity of two lanes but not of
three, which is the regime in which a reversible lane can in principle help. Arrivals are Poisson at
the instantaneous rate, generated by thinning. A burst rule multiplies the rate by 1.2 in any given
five-minute bin and direction with probability 0.10, drawn from the run's seed. Side streets carry a
constant 250 veh/h per approach in every scenario. Vehicles are passenger cars with SUMO default
car-following and driver parameters, unchanged between methods.

Each run is 130 minutes. The first 10 minutes are a warm-up excluded from all metrics, leaving a
120-minute measurement window. Demand files are generated once per scenario and seed and then frozen,
so all four methods experience identical arrival sequences and every comparison is paired.

### 3.3 Methods compared

**B1 — fixed-time signals, static lanes.** A 90-second cycle with zero offset: 50 s main green, 3 s
yellow, 2 s all-red; 30 s side green, 3 s yellow, 2 s all-red. The swing lane remains closed, giving
two lanes per direction.

**B2 — actuated signals, static lanes.** SUMO's actuated controller with main-road green between 15
and 60 s, side-street green between 8 and 30 s, 3 s yellow and 2 s all-red. Detectors sit
approximately 42 m upstream of each stop line, three seconds of travel at the speed limit. A green is
extended while the vehicle gap remains below 3.0 s, and the controller rests on main green in the
absence of a side-street call. The swing lane remains closed.

**B3 — actuated signals plus reactive lane allocation.** Identical to B2 in signal operation, with
the swing-lane policy of Section 3.4 driven by the *measured* flow of the preceding 15 minutes.

**Proposed — actuated signals plus forecast-driven lane allocation.** Identical to B3 in every
respect except that the lane decision uses the forecast of Section 3.5 in place of the measured flow.

B3 is the critical comparator. It shares the trigger form, the revert rule, the persistence
requirement, the hold, the switching cap and the clearance sequence with the proposed method.
Because each policy is calibrated separately, the two also differ in their frozen thresholds — v/c
0.85, ratio 1.5, persistence 2 for B3 against v/c 0.85, ratio 1.3, persistence 3 for the proposed
method — so the B3-versus-Proposed contrast separates anticipation from reallocation but does not
isolate the forecast input by itself.

### 3.4 Lane allocation policy

A decision is taken every 60 s. Demand pressure in each direction is expressed as a lane-pressure
ratio

> v/c = flow ÷ (lanes × 1,000 veh/h)

where the 1,000 veh/h per lane is a fixed nominal reference, derived as a saturation flow of
1,800 veh/h scaled by the 50/90 green ratio of the fixed-time plan. This is a heuristic, not a
measured capacity. It is held constant across all methods and never varies with the signal plan, so
that the pressure measure cannot drift with the controller being evaluated.

**Trigger.** The swing lane is assigned to a direction when, for a specified number of consecutive
60-second decisions, three conditions hold simultaneously: that direction's v/c on its current lanes
is at or above the v/c threshold; the demand ratio between the two directions is at or above the
ratio threshold; and the opposing direction's v/c on its own two lanes is at or below 0.80. The rule
is symmetric between directions.

**Revert.** The lane is returned to the neutral two-plus-two configuration when the demand ratio
falls to 1.2 or below, or the favoured direction's v/c computed on two lanes falls to 0.75 or below,
sustained for the same number of decisions. The gap between the trigger and revert thresholds
provides hysteresis.

**Stability.** After any completed switch a minimum hold of 10 minutes applies, during which no
change of any kind is permitted; the hold doubles as the cooldown. A hard cap of four switches per
hour is enforced on a rolling 3,600-second window.

**Clearance.** A switch is not instantaneous. The sequence is: close the lane to new entries and
display a 20-second warning; wait until the lane is observed empty *and* at least one free-flow
traversal time (~72 s) has elapsed; allow a 5-second buffer; then open the lane in the new direction.
If the lane has not cleared within 180 s the switch is abandoned, the previous direction is reopened,
and the cancellation is logged. The policy can therefore abort its own committed action.

### 3.5 Forecasting component

The forecaster consumes the last 30 one-minute entry counts for each direction and predicts the total
count per direction over the following 15 minutes, converted to veh/h for use in the pressure
calculation. Forecasts refresh every 60 s.

The model selection rule was specified before testing rather than tuned. An LSTM and a GRU of identical size — one layer,
64 units, dropout 0.1, Adam at 1e-3, batch size 64, up to 100 epochs with early stopping at patience
10 — are each trained over three seeds, and the architecture with the lower mean validation MAE is
selected; if the two fall within 1% of each other the GRU is selected. No other selection is
permitted. Training history comes from simulated runs under B2 with static lanes, on seeds disjoint
from both calibration and evaluation.

**Behaviour before sufficient history exists.** Counting begins at t=0, but a full 30-minute input
window is unavailable before t=30 min, and the window is zero-padded until then. We make no
assumption about what a recurrent network returns for a padded window: such a window lies outside the
training distribution, and a recurrent network is not monotonic in its inputs, so the resulting
forecast may be higher, lower or comparable to the truth. The safeguard is therefore a hard rule
rather than an appeal to model behaviour: no lane change of any kind is permitted before t=30 min.
The rule is enforced in the controller, every decision it refuses is counted and logged, and it is
covered by a unit test. For the reactive baseline the padding effect can be stated exactly, since its
estimate is a sum of counts and zero-padding strictly reduces a sum; we do not extend that claim to
the neural forecaster.

### 3.6 Experimental protocol

**Seed discipline.** Three disjoint seed sets are used: evaluation seeds 1–10, calibration seeds
101–110, and forecaster history seeds 201–245, the last split into 201–230 for training, 231–235 for
validation and 236–245 for testing. No evaluation run contributes to model fitting or to threshold
selection.

**Calibration.** The v/c threshold, ratio threshold and persistence count are not fixed by the
method. B3 and the proposed policy each run an identical 27-candidate grid — v/c ∈ {0.85, 0.90, 0.95}
× ratio ∈ {1.3, 1.5, 1.7} × persistence ∈ {2, 3, 4} — over scenarios S2–S5 on the calibration seeds,
1,080 runs per method. The winner is the candidate with the lowest mean delay that remains within the
four-switches-per-hour cap. Winners are recorded separately per method and frozen before any evaluation run is executed. On the
corrected network the winners were v/c 0.85, ratio 1.5, persistence 2 for B3 and v/c 0.85, ratio
1.3, persistence 3 for the proposed method; the two therefore differ in ratio and persistence as
well as in input, which is a deliberate consequence of calibrating each on its own terms, since the
threshold a forecast calls for is not the threshold a measurement calls for.

**Evaluation.** All four methods are then run on S1–S5 with evaluation seeds 1–10, 200 runs in total.

**Metrics.** Average delay per vehicle (SUMO time loss plus insertion delay) and travel time; mean
and maximum queue length per direction, measured from the stop line to the last vehicle moving below
5 km/h and sampled every 10 s; congestion duration, defined as time with a downstream queue above
150 m; throughput; switches per hour, cancelled clearances, and unnecessary switches, defined as a
switch reversed within 20 minutes of completion and applied identically to B3 and the proposed
method; swing-lane safety violations; and forecast MAE, RMSE and percentage error.

**Reported rates and the measurement window.** Every reported rate is divided by the 120-minute
measurement window, never by the 130-minute run length, and the same denominator applies to every
method. No switch occurs during warm-up in any run, since the 30-minute guard precludes it, so no
event is discarded by this choice. No vehicle is inserted after t=130 min, but the simulation
continues stepping until every vehicle on the network completes its trip, so that a vehicle still
queuing at the nominal end is counted with its full delay rather than discarded — which would
otherwise flatter the more congested methods. Across all 200 evaluation runs no vehicle was left
unfinished.

**Percentage error.** Forecast percentage error is reported as floored MAPE, with the denominator
replaced by 1 veh/h whenever an actual value falls below that. The number of windows using the floor
is reported alongside, so the label can be checked rather than assumed. Error is scored only on
windows possessing both a complete 30-minute input and a complete 15-minute target, so neither padded
nor truncated windows enter the figures.

**Statistics.** The independent unit is one run, that is one seed within one scenario, giving n = 10.
Confidence intervals at 95% are computed across those ten seeds within a scenario. Methods are compared pairwise by seed using both a paired t-test and a Wilcoxon signed-rank test,
both of which we report in every case. Results are never pooled across scenarios, and individual
vehicles are never treated as independent observations. We run three contrasts in each of five
scenarios on each outcome and apply no correction for multiplicity, so individual p-values near 0.05
should be read as exploratory rather than confirmatory; the differences we rest any claim on are
those where both tests agree at p <= 0.01.

---

### 3.7 Metrics

Delay per vehicle is SUMO's `timeLoss` plus insertion delay, the time a vehicle spends waiting to be
placed on the network, so demand that cannot enter is counted rather than discarded. Queue length is
measured at each downstream stop line as the length in metres of the contiguous run of vehicles
travelling below 5 km/h whose first member lies within 20 m of the line, taken as the maximum across
the three lanes of a direction and sampled every 10 s throughout the measurement window. Congestion
duration is the total time either direction's sampled queue exceeds 150 m, credited at 10 s per
sample. Throughput is vehicles completing their route inside the window. A completed lane switch is
counted as unnecessary when the next switch is initiated within 20 minutes of its completion and
either returns the lane to its previous state or flips the direction; the rule was fixed before the
evaluation runs.

Forecasts are scored only on complete windows: each supplies a full 30-minute input and a full
15-minute target, and partial windows are dropped. The 8,600 scored values are two directional
predictions on each of 4,300 windows, not 8,600 independent observations. Percentage error is a
floored MAPE with the denominator floored at 1 veh/h; the floor was never reached in this test set.

## 4. Results

All 200 evaluation runs completed with no vehicle left unfinished. Section 4.5 explains why these
are the second such set and what happened to the first.

### 4.1 Delay

Mean delay per vehicle, seconds, with 95% confidence interval half-widths across ten seeds:

| Scenario | B1 fixed-time | B2 actuated | B3 reactive | Proposed |
|---|---|---|---|---|
| S1 balanced | 25.5 ± 0.2 | 17.2 ± 0.2 | 17.2 ± 0.2 | 17.2 ± 0.2 |
| S2 morning tidal | 185.2 ± 19.6 | 26.3 ± 2.9 | 18.6 ± 0.3 | 18.4 ± 0.2 |
| S3 evening tidal | 195.1 ± 34.7 | 27.2 ± 3.6 | 18.4 ± 0.2 | 18.3 ± 0.2 |
| S4 surges | 237.3 ± 24.0 | 38.5 ± 9.1 | 19.0 ± 0.2 | 18.9 ± 0.2 |
| S5 mid-run reversal | 116.4 ± 13.5 | 25.2 ± 1.6 | 19.8 ± 0.3 | 18.7 ± 0.2 |

Against fixed-time control the proposed method removes between 32.7% and 92.1% of delay in every
scenario, at p_w = 0.002 throughout. That comparison confounds two changes at once, moving to
actuated signals and adding the lane policy on top, so it measures the pair and not the lane.

Set against actuated signals alone, which isolates the lane policy, the gains are large wherever
demand is directional. S1 does not move at all, which is the behaviour we want rather than a
failure: under symmetric demand there is nothing to reallocate, and the policy leaves the lane where
it is.

Against the reactive baseline, which separates anticipation from reallocation but, being separately
calibrated, does not isolate the forecast input alone, the picture is far narrower. S5 separates the two clearly. S2 reaches significance at −1.2%, but
that is 0.2 s per vehicle on a mean of 18.6 s, and we do not read it as practically meaningful. S3,
S4 and S1 show nothing. S5 is the one scenario in which the heavy direction reverses during the run,
and so the one in which the two policies are asked to do visibly different things.

Paired change in delay for the proposed method, by scenario (n = 10 seeds, negative is less delay):

| Scenario | vs B2 Δ | p_t | p_w | vs B3 Δ | p_t | p_w |
|---|---|---|---|---|---|---|
| S1 | −0.3% | 0.150 | 0.125 | −0.3% | 0.150 | 0.125 |
| S2 | −30.2% | <0.001 | 0.002 | −1.2% | 0.008 | 0.010 |
| S3 | −33.0% | <0.001 | 0.002 | −0.9% | 0.088 | 0.105 |
| S4 | −51.0% | 0.001 | 0.002 | −0.5% | 0.330 | 0.375 |
| S5 | −25.8% | <0.001 | 0.002 | −5.7% | <0.001 | 0.002 |

### 4.2 Queues, travel time and throughput

Mean queue in the heavier direction falls by 79.4% to 82.8% against fixed-time control and, more to
the point, by 28.9% to 44.3% against actuated control in S2–S5, all at p_t < 0.001. S1 again shows
nothing. Against the reactive policy only S5 moves, by −5.6% (p_t = 0.004, p_w = 0.010), which
tracks the delay result.

Travel time behaves in the same way. In S2 it falls from 277.2 s under fixed-time control and 118.3 s
under actuated control to 110.3 s; in S4, from 329.4 s and 130.6 s to 111.0 s.

Congestion duration is the starkest of the three. Measured as the time any downstream queue exceeds
150 m, it runs to roughly 1,000 s per run under fixed-time control in S2–S5. Actuated control cuts it
to between 37 and 77 s. With the lane policy it is zero in every run of S2, S3 and S4, and zero in
every run of S5 for the proposed method, with the reactive policy leaving 10 s in three of its ten S5
runs. Spillback stops happening rather than becoming less frequent.

Throughput sits within 0.1% of actuated control in every scenario and differs significantly in none.
At the demands we test the corridor is not capacity-limited under actuated control, so the lane
policy buys delay and queue rather than vehicles served. This bounds the result in one direction and
strengthens it in another: the gains cannot be attributed to serving more traffic, and nothing is
traded away to obtain them.

### 4.3 Switching and safety

Across its 50 runs the proposed method switched 121 times and the reactive policy 89, between 0.0
and 2.5 per hour, comfortably inside the cap of four. Both are busiest in S5, where the mid-run
reversal forces the lane back again: 40 switches for the proposed method against 30 for the reactive
one.

The forecast buys its earlier action with extra switching. The proposed method switches 26.3% more
often than the reactive policy in S2 (p_t = 0.015), 20.0% more in S4 (p_t = 0.037) and 33.3% more in
S5 (p_t < 0.001). Only in S5 does that extra switching return anything measurable.

It also switches when it should not. By the 20-minute definition fixed in advance, five of the
proposed method's 121 switches were unnecessary, or 4.1%, against none at all for the reactive
policy. Four of the five fall in S1, the balanced scenario, where measured flow never crosses the
trigger and forecast noise occasionally does. This is a cost of forecasting with no offsetting
benefit, incurred in a scenario that makes up a fifth of our test set, and it is the clearest
argument in these results against anticipation as a default.

No vehicle appeared on a closed swing lane in any of the 200 runs, and no clearance was abandoned.
The earliest lane change anywhere happened at t = 1,800 s exactly, which is the guard boundary, and
17 decisions satisfied the trigger before t = 30 min and were refused.

### 4.4 Forecast accuracy

Scored over 4,300 windows from the ten test seeds, which is 8,600 directional predictions, the selected GRU returns MAE 154.9 veh/h, RMSE 235.6 and floored MAPE 10.5%. Each window supplies a
full 30-minute input and a full 15-minute target, and partial windows are dropped; the 8,600 scored
values are two directional predictions on each of 4,300 windows, not 8,600 independent observations.
The MAPE denominator is floored at 1 veh/h, but the floor was never reached in this test set. A same-as-last-interval
baseline gives 272.8 / 398.1 / 18.5%, and a historical average 556.4 / 633.1 / 42.1%. The smallest actual 15-minute total anywhere in the test set was 608 veh/h.

A supplementary nine-model benchmark, run after the main results and selecting on validation data
alone, scores each architecture over five training seeds and adds a trigger-agreement column: the proportion of test windows on which a model's five-seed
averaged forecast yields the same verdict as perfect foresight under a static two-lane application
of the frozen thresholds, recomputed against the thresholds of the corrected run set. It is a
property of the trigger rule, not of the sequential controller: persistence counting, the minimum
hold, the switching cap and clearance play no part in it, so it should not be read as the number of
real lane decisions that would change. The seven learned models span 86.1% to 88.6%, and the five neural architectures only 1.2 percentage points of that range, while the last-interval baseline reaches 74.1% and a historical average 29.6%. A paired bootstrap gives CNN-LSTM an advantage over the GRU of 7.2 veh/h in mean per-model test MAE, with a 95% interval of [-10, -7] excluding zero; what accompanies it is +1.2 percentage points of static trigger agreement. Two caveats attach to that interval. It resamples forecast windows as independent rows when consecutive windows overlap, so it understates uncertainty; resampling whole seed-and-scenario runs would be the stronger procedure. And the interval is computed on ensemble-averaged predictions while the 7.2 veh/h figure averages individual per-seed model scores, so the two quantities are not the same thing. The single saved GRU checkpoint that drives every simulation run here, as distinct from the five-seed ensemble in the table, agrees with perfect foresight on 87.3% of the 4,300 windows and raises a false trigger on 5.1%. The step worth having is the one from the naive baseline to any learned model at all.

| Model | MAE (veh/h) | MAPE | Trigger agreement |
|---|---|---|---|
| CNN-LSTM | 146.6 ± 4.2 | 9.7% | 88.6% |
| MLP | 149.2 ± 0.6 | 9.9% | 88.4% |
| LSTM | 149.9 ± 3.5 | 10.0% | 88.1% |
| BiLSTM | 151.5 ± 2.5 | 10.0% | 87.8% |
| GRU (selected) | 153.7 ± 2.5 | 10.2% | 87.5% |
| Gradient boosting | 161.3 | 11.2% | 87.7% |
| Ridge regression | 209.8 | 14.9% | 86.1% |
| Last interval | 272.8 | 18.5% | 74.1% |
| Historical average | 556.4 | 42.1% | 29.6% |

### 4.5 Validity check: is the lane being used?

Our approved methodology recorded no measure of how much traffic the swing lane actually carries.
Adding one turned out to be the most consequential step in the study, and we report what happened in
full.

A first complete run set, 200 runs under this same protocol, found no benefit from the lane policy in
any scenario and a 33% delay penalty under surge demand. Instrumenting lane use in order to explain
that result revealed its cause. When SUMO builds a network it assigns vehicle-class permissions to
the short internal lanes that carry traffic across a junction, inheriting them from the directional
lane each one continues. The swing lane was built closed, so its internal continuation through
junction J2 was built closed with it, and opening the directional lane at runtime left that internal
lane untouched. The lane could be entered and could not be left. Across all 200 runs of that set it
discharged zero vehicles and carried 0.0% of its direction's flow. The policy had been paying the
full price of clearance for a lane that was not, in the simulation, a lane.

The repair applies the same permission change to every internal lane continuing from a lane whose
permission changes, resolved once per lane through the simulator's link table. Thresholds were then
re-calibrated from scratch on the calibration seeds, since the originals had been tuned against an
unusable lane, and the full evaluation set was re-run. Every result in this paper comes from the
corrected set. The original set is retained rather than discarded; within it, fixed-time and actuated
control reproduce to the decimal, as they must, since neither touches lane permissions, which is
itself a check on the demand generator and the simulator.

In the corrected set the lane carries 21.3% of its direction's discharged flow in S2, 21.7% in S4 and
16.0% in S5 while it is allocated. That is below the third of the flow an evenly used third lane
would take, which is what SUMO's keep-right default and the lane's position against the median would
lead one to expect, but it is a long way from the zero we had been measuring. We report occupancy
share and flow share separately in every run record, because they are different quantities and we had
previously conflated them.

The methodological point is worth stating rather than burying. A controller can be instrumented,
logged, unit-tested and statistically well-behaved and still be operating on a simulated world that
does not contain the mechanism under study. Nothing in the delay, queue, switching or safety
instrumentation of the first run set was wrong; every number in it was correctly measured, and the
statistics over it were sound. What was missing was a single check that the treatment had been
delivered at all. We would now treat a measure of treatment delivery as a mandatory element of a
simulation protocol of this kind, specified before testing alongside the outcome measures and reported with
them.

Two bounds on the corrected result remain. Corridor throughput tops out near 3,300 veh/h because
vehicles enter at the start of a 1 km edge, so this test bed cannot be pushed deep into
oversaturation. And in S4 a surge landing on a burst bin should reach 3,456 veh/h, but the demand
generator's thinning ceiling clips it to 3,000, so S4 demand sits slightly below its stated profile.

## 5. Discussion

Two findings come out of this, and they are of very different sizes.

The large one is that reallocating a lane is worth a great deal on a corridor that already runs configured actuated signals. Delay falls by a quarter to a half, peak-direction queues by about a
third, and spillback stops entirely, none of it at the expense of throughput. S4 makes the case most
plainly: actuated control leaves 38.5 s of delay per vehicle and the lane policy takes it to 18.9.
This is the part of the hypothesis that survives, and it survives in both the reactive and the
forecast-driven form.

The small one is that forecasting adds little over reacting. Of the four scenarios with directional
demand, three show no reliable difference between a policy that predicts the next fifteen minutes and
one that simply reads the last fifteen. Only S5 does, and the mechanism there is legible. In S2, S3
and S4 the imbalance arrives once and then persists: the reactive policy is late by roughly one
trigger window at the start of the peak and correct for the remaining fifty minutes, so its lateness
amortises away. In S5 the heavy direction reverses mid-run, the lane must be taken back and given to
the other side, and lateness is paid twice. The proposed method opens at t = 2,100 s where the
reactive policy waits until t = 2,580 s, eight minutes earlier, and that is where its 5.7% comes
from.

That reading makes a falsifiable prediction, and we state it as one: the value of anticipation should
scale with the number of demand transitions per unit time, and not with forecast accuracy. A corridor
whose demand turns over twice in a peak period should repay forecasting roughly twice as well as one
that turns over once. We have not tested this, and it is the obvious next experiment.

Three candidate explanations for the small margin present themselves, and our evidence distinguishes
them.

**The extra checks suggest the forecaster is not the binding constraint.** Its error is 10.5% where
the naive baseline manages 18.5%, and seven learned forecasters spanning linear, tree-based,
convolutional, recurrent and bidirectional families reproduce the static perfect-foresight lane
verdict within a band 2.5 percentage points wide, the five neural architectures within 1.2. We are
careful about what this does and does not show. It is a static trigger applied to averaged
predictions, not our sequential controller with its persistence, hold and clearance machinery, so it
bounds the sensitivity of the trigger rule to forecast quality rather than the sensitivity of the
delay result to the deployed model. Replaying alternative forecasters through the full controller
would be needed for the stronger claim. What the check does indicate is that once predictions clear
a decision threshold reliably, further precision has little left to give a threshold-based
controller, and that the step worth paying for is the one from the naive baseline, at 74.1%
agreement, to any learned model at all. Among the papers we reviewed, forecast quality is reported
in error terms and not against any downstream control decision.

**Switching cost appears real but local.** Unnecessary switches concentrate almost entirely in S1,
where there is no imbalance to act on, and the proposed method's higher switching rate in S2 and S4
returns nothing measurable. On this evidence forecasting costs stability and returns timing, though
we have not isolated switching cost from the threshold differences between the two policies.

**What remains is the arithmetic of the clearance penalty.** Clearance takes roughly two minutes
against peaks that last fifty. Anticipating the transition can recover at most that two minutes,
once, which is about 4% of the peak window. The observed margins are of that order, which is consistent with the effect being small because the
quantity it operates on is small. We offer this as the reading our evidence best supports rather
than as an established cause; we have not run the experiment that would separate it from the others.

For practice the reading is reasonably clear. On a corridor that already has adaptive signals and
genuinely directional demand, a reversible lane is worth having, and it can be driven adequately from
measured flow. Forecasting earns its complexity where demand turns over more than once within a peak
period, and costs stability where it does not.

## 6. Limitations

Demand is synthetic, driver parameters are SUMO defaults, and nothing is calibrated against a real
site, so the absolute delay figures carry no field meaning and only the ordering of methods should be
read. One corridor with two junctions means no network effects: we cannot say whether reallocating a
lane here would simply relocate the bottleneck elsewhere. Clearance is modelled as a change in lane
permissions, which leaves hardware, legal and human-factors questions entirely untouched, and our
clearance time is derived from free-flow traversal rather than observed driver compliance.

The policy decides greedily, one step at a time, rather than planning across the forecast horizon,
and its thresholds come from a grid search rather than being learned from outcomes. A controller that
optimised over the horizon might extract more from the same forecast than ours does, and our result
bounds the greedy threshold policy rather than anticipation as such.

Vehicle insertion caps corridor throughput near 3,300 veh/h, so the demand range our conclusions
cover is narrow and excludes heavy oversaturation, which is precisely the regime in which an extra
lane should matter most. The S4 profile is clipped as described in Section 4.5. Repeating the
architecture selection with five seeds instead of three put the LSTM 1.6% ahead of the GRU on
validation MAE, outside the tie band we registered, so that choice is not stable under reseeding,
though the benchmark indicates it makes little practical difference which is taken.

Finally, the S5 result rests on a single scenario shape with one reversal. It is the only evidence we
have that anticipation pays, and it should not be generalised to demand reversals in general without
further scenarios.

## 7. Conclusion

We asked whether driving a reversible median lane from a 15-minute directional forecast beats
conventional control on a signalised corridor, and separated that question into two parts by building a reactive policy with the same structure,
driven by measured flow and calibrated on its own grid.

Reallocating the lane is worth a great deal. Against our configured actuated baseline it removes between a
quarter and a half of delay in directional demand, cuts peak-direction queues by up to 44%,
eliminates spillback, costs nothing in throughput, and correctly does nothing at all when demand is
balanced.

Anticipating the need for the reallocation is worth much less. Across four directional scenarios the
forecast-driven policy beats the reactive one reliably in a single case, the mid-run reversal, by
5.7%, by acting eight minutes earlier; and under balanced demand it triggers switches that the
reactive policy correctly declines to make. The forecaster is not the limiting factor, since seven learned
forecasters agree on the lane decision within 2.5 percentage points. The limit is arithmetic:
a two-minute clearance set against a fifty-minute peak leaves little for anticipation to recover.

We also report an entire 200-run experiment invalidated by a junction-internal lane permission that
no outcome measure could have detected, and recovered only by measuring whether the lane carried any
traffic. We would specify that measurement in the protocol, before testing, in any study of this kind.

## Reproducibility

Code, the saved forecaster, the frozen seeds and every per-run record are in the project repository
and the evidence folder, with the invalidated first run set kept beside the corrected one. The
deployed checkpoint is the seed-1 GRU, 13,186 parameters, SHA-256
`02bde900a568acc70a701665255b8d22efd340aab17de48bfa43530fb895f6ec`. Results here were produced under
Python 3.13.18, PyTorch 2.15.0, SUMO 1.28.0 driven through `libsumo`, NumPy 2.5.3 and SciPy 1.18.1,
on Linux; `environment.txt` in the repository records the captured version output. The corrected run
set regenerates with `./rerun.sh`, which re-runs both calibration grids on seeds 101–110, freezes the
winners, and executes the 200 evaluation runs into `results/eval_fixed`; `analyze_fixed.py` produces
the tables, `make_figures_fixed.py` the figures, `model_bakeoff3.py` the forecaster benchmark, and
`verify_paper.py` re-checks every number quoted in this paper against the run records. The exact
commit and the evidence-folder link are given in the repository README.

## Writing allocation

| Section | Lead | Reviewer |
|---|---|---|
| 1. Introduction | Ayush Mehta | Manthan Mehra |
| 2. Related work | Manthan Mehra | Ayush Mehta |
| 3. Method | Ayush Mehta | Manthan Mehra |
| 4. Results | Manthan Mehra | Ayush Mehta |
| 5. Discussion | Both | Guide |
| 6. Limitations | Ayush Mehta | Manthan Mehra |
| 7. Conclusion and Abstract | Both | Guide |

Each lead drafts; each reviewer checks every factual claim in that section against the review records
and the evidence folder before the section is marked done.
