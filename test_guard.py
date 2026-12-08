"""Unit tests for the two safety rules in the lane controller.

Runs without SUMO and without the trained forecaster: TraCI is stubbed, so the guide can run
this on any machine with `python3 -I test_guard.py`. Exit status 0 means all tests passed.

T1  no switch is initiated before t = 30 min, even under sustained extreme demand
T2  the same demand does produce a switch once t >= 30 min, so the guard is not blocking everything
T3  the guard records every decision it refused
T4  B3's measured-flow estimate is strictly reduced by zero padding (property of a sum)
"""
import sys, types, os

# ---- stub TraCI before importing run_sim -------------------------------------------------
_lane_state = {}


class _FakeLane:
    @staticmethod
    def setAllowed(lane, classes):
        _lane_state[lane] = list(classes)

    @staticmethod
    def getLastStepVehicleNumber(lane):
        return 0

    @staticmethod
    def getLastStepVehicleIDs(lane):
        return []

    @staticmethod
    def getLinks(lane):
        # The controller resolves each directional lane's junction-internal continuation
        # through this call and applies the same permission to it. The stub reports no
        # internal lanes, which is the correct no-op for a guard test with no network.
        return []


_stub = types.ModuleType("libsumo")
_stub.lane = _FakeLane
_stub.__file__ = "<stub>"
sys.modules.setdefault("libsumo", _stub)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from run_sim import LaneController, NO_SWITCH_BEFORE_S   # noqa: E402

HEAVY_A = [45] * 30      # 45 veh/min on A  = 2,700 veh/h
LIGHT_B = [8] * 30       # 8 veh/min on B   =   480 veh/h


def extreme_forecast(cA, cB):
    """Forecast that satisfies every trigger condition for direction A by a wide margin."""
    return 2700.0, 480.0


def drive(ctrl, t_from, t_to):
    """Run 60 s decisions over [t_from, t_to], stepping the clearance state machine each second."""
    for t in range(t_from, t_to + 1):
        ctrl.step(t)
        if t % 60 == 0 and t >= 60:
            ctrl.decide(t, HEAVY_A, LIGHT_B)


def t1_no_switch_before_guard():
    c = LaneController(extreme_forecast, vc=0.90, ratio=1.5, persist=3)
    drive(c, 0, NO_SWITCH_BEFORE_S - 1)
    assert c.initiated == [], f"a switch was initiated before the guard expired: {c.initiated}"
    assert c.completed == [], f"a switch completed before the guard expired: {c.completed}"
    assert c.state == "closed", f"lane state changed before the guard expired: {c.state}"
    print(f"T1 pass: no switch in the first {NO_SWITCH_BEFORE_S} s under 2,700 veh/h on A")


def t2_switch_allowed_after_guard():
    c = LaneController(extreme_forecast, vc=0.90, ratio=1.5, persist=3)
    drive(c, 0, NO_SWITCH_BEFORE_S + 600)
    assert c.initiated, "no switch was ever initiated, so the guard blocks everything"
    first = c.initiated[0]
    assert first >= NO_SWITCH_BEFORE_S, f"first switch at {first} s, before the guard expired"
    print(f"T2 pass: first switch initiated at t = {first} s (guard expires at {NO_SWITCH_BEFORE_S} s)")


def t3_guard_logs_refusals():
    c = LaneController(extreme_forecast, vc=0.90, ratio=1.5, persist=3)
    drive(c, 0, NO_SWITCH_BEFORE_S - 1)
    assert c.blocked_by_guard > 0, "the guard refused no decision, so the test demand was too weak"
    logged = [e for e in c.events if "guard blocked" in e["msg"]]
    assert len(logged) == c.blocked_by_guard, "refusal count and event log disagree"
    print(f"T3 pass: {c.blocked_by_guard} trigger-satisfying decisions refused and logged")


def t4_padding_lowers_a_sum():
    from run_sim import Forecaster
    f = Forecaster("naive")
    full = f([20] * 30, [20] * 30)
    padded = f([0] * 25 + [20] * 5, [20] * 30)
    assert padded[0] < full[0], "zero padding did not reduce the measured-flow sum"
    print(f"T4 pass: B3 estimate {full[0]:.0f} veh/h unpadded vs {padded[0]:.0f} veh/h padded")


if __name__ == "__main__":
    for fn in (t1_no_switch_before_guard, t2_switch_allowed_after_guard,
               t3_guard_logs_refusals, t4_padding_lowers_a_sum):
        fn()
    print("\nAll tests passed.")
