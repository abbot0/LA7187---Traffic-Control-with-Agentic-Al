"""Tests for the batch runner's skip logic: a run already on disk may only be skipped if it
is complete and was produced under the thresholds now requested. Self-contained -- builds its
own fixtures, needs no SUMO and no prior run set."""
import json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from run_batch import inspect, REQUIRED

VC, RA, PE = 0.85, 1.3, 3

MODEL_SHA = "a" * 64
NET_SHA = "b" * 64


def result(method="P", **over):
    r = {k: 0.0 for k in REQUIRED}
    r.update(scenario="S2", method=method, seed=1)
    # Every run records the network it came from; lane runs also record thresholds,
    # the forecaster and its checkpoint hash.
    r["params"] = {"network_sha256": NET_SHA}
    if method in ("B3", "P"):
        r["params"].update(vc=VC, ratio=RA, persist=PE, forecaster="model",
                           model_sha256=MODEL_SHA)
        r["lane_utilisation_AB"] = {"flow_share_pct_swing": 21.3}
    r.update(over)
    return r

d = tempfile.mkdtemp()
def write(name, obj=None, raw=None):
    p = os.path.join(d, name)
    with open(p, "w") as f:
        f.write(raw) if raw is not None else json.dump(obj, f)
    return p

fails = []
def check(label, path, m, vc, ra, pe, want, **kw):
    got, why = inspect(path, m, vc, ra, pe, **kw)
    ok = got == want
    print(f"{'OK ' if ok else 'BAD'} {label}: {got}" + (f" ({why})" if why and ok else ""))
    if not ok:
        fails.append(f"{label}: got {got!r} want {want!r}")

check("T1 complete matching lane run is skipped", write("a.json", result()), "P", VC, RA, PE, "ok")
check("T2 truncated file is re-run", write("b.json", raw=json.dumps(result())[:40]), "P", VC, RA, PE, "incomplete")
check("T3 empty file is re-run", write("c.json", raw=""), "P", VC, RA, PE, "incomplete")
check("T4 non-object JSON is re-run", write("d.json", [1, 2, 3]), "P", VC, RA, PE, "incomplete")
check("T5 missing metric is re-run",
      write("e.json", {k: v for k, v in result().items() if k != "delay_all"}), "P", VC, RA, PE, "incomplete")
check("T6 different thresholds are refused", write("f.json", result()), "P", VC, RA + 0.2, PE, "refuse")
check("T7 different persistence is refused", write("g.json", result()), "P", VC, RA, PE + 1, "refuse")
check("T8 lane run with no params is refused",
      write("h.json", {k: v for k, v in result().items() if k != "params"}), "P", VC, RA, PE, "refuse")
check("T9 lane run missing utilisation is re-run",
      write("i.json", {k: v for k, v in result().items() if k != "lane_utilisation_AB"}), "P", VC, RA, PE, "incomplete")
check("T10 wrong method in file is refused", write("j.json", result()), "B3", VC, RA, PE, "refuse")
check("T11 baseline needs no thresholds but does need a network hash",
      write("k.json", result("B2")), "B2", VC, RA, PE, "ok")

# --- settings recorded but incomplete must refuse, never skip (guide, 1 December) ----
for key in ("vc", "ratio", "persist"):
    p = dict(result()["params"]); p.pop(key)
    check(f"T12 params missing {key} is refused, not skipped",
          write(f"m_{key}.json", result(params=p)), "P", VC, RA, PE, "refuse")
    p2 = dict(result()["params"]); p2[key] = None
    check(f"T13 params with {key}=None is refused",
          write(f"n_{key}.json", result(params=p2)), "P", VC, RA, PE, "refuse")

# --- a different forecaster checkpoint or network is a different experiment ---------
import run_batch as _rb
_real = _rb._sha256
_rb._sha256 = lambda path: MODEL_SHA if path == "MODEL" else (NET_SHA if path == "NET" else None)
got = _rb.inspect(write("o.json", result()), "P", VC, RA, PE, "model", "MODEL", "NET")[0]
print(f"{'OK ' if got=='ok' else 'BAD'} T14 same model and network is skipped: {got}")
if got != "ok": fails.append("T14")
_rb._sha256 = lambda path: ("c" * 64) if path == "MODEL" else (NET_SHA if path == "NET" else None)
got = _rb.inspect(write("p.json", result()), "P", VC, RA, PE, "model", "MODEL", "NET")[0]
print(f"{'OK ' if got=='refuse' else 'BAD'} T15 retrained forecaster is refused: {got}")
if got != "refuse": fails.append("T15")
_rb._sha256 = lambda path: MODEL_SHA if path == "MODEL" else (("d" * 64) if path == "NET" else None)
got = _rb.inspect(write("q.json", result()), "P", VC, RA, PE, "model", "MODEL", "NET")[0]
print(f"{'OK ' if got=='refuse' else 'BAD'} T16 changed network is refused: {got}")
if got != "refuse": fails.append("T16")
_rb._sha256 = _real

# --- identity: the body must match what was requested (guide, 4 December) -----------
check("T17 scenario in file differs from requested is refused",
      write("r1.json", result(scenario="S3")), "P", VC, RA, PE, "refuse", sc="S2", sd=1)
check("T18 seed in file differs from requested is refused",
      write("r2.json", result(seed=9)), "P", VC, RA, PE, "refuse", sc="S2", sd=1)
check("T19 S2/seed1 filename holding S3/seed9 data is refused",
      write("S2_P_seed1.json", result(scenario="S3", seed=9)), "P", VC, RA, PE, "refuse", sc="S2", sd=1)
check("T20 matching scenario and seed is accepted",
      write("r3.json", result()), "P", VC, RA, PE, "ok", sc="S2", sd=1)

# --- provenance: a missing hash is refused, not accepted (guide, 4 December) --------
import run_batch as _rb2
_real2 = _rb2._sha256
_rb2._sha256 = lambda path: MODEL_SHA if path == "MODEL" else (NET_SHA if path == "NET" else None)

def prov(label, obj, want, m="P", fc="model"):
    got = _rb2.inspect(write(label.split()[0] + ".json", obj), m, VC, RA, PE, fc, "MODEL", "NET")[0]
    ok = got == want
    print(f"{'OK ' if ok else 'BAD'} {label}: {got}")
    if not ok: fails.append(label)

nohash = dict(result()["params"]); nohash.pop("network_sha256")
prov("T21 missing network hash is refused", result(params=nohash), "refuse")
nomodel = dict(result()["params"]); nomodel.pop("model_sha256")
prov("T22 missing forecaster hash is refused", result(params=nomodel), "refuse")
nullnet = dict(result()["params"]); nullnet["network_sha256"] = None
prov("T23 null network hash is refused", result(params=nullnet), "refuse")
noparams = {k: v for k, v in result().items() if k != "params"}
prov("T24 baseline run with no params at all is refused", noparams, "refuse", m="B2", fc=None)
prov("T25 both hashes present and matching is accepted", result(), "ok")
_rb2._sha256 = _real2

shutil.rmtree(d)
print("\nFAILURES:", fails if fails else "none")
sys.exit(1 if fails else 0)
