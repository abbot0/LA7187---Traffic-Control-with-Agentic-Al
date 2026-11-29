"""Train LSTM and GRU on simulated history, select by mean validation MAE, save the winner.

Split (non-overlapping with calibration seeds 101-110 and evaluation seeds 1-10):
    train 201-230, validation 231-235, test 236-245, each simulated on S1-S5 under B2.
Selection rule: lower mean validation MAE wins; within 1%, the GRU wins. No other selection.
"""
import json, os, sys, numpy as np, torch, torch.nn as nn
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from forecast_model import Net, windows, SCALE, HOR, LOOK

HERE = os.path.dirname(os.path.abspath(__file__))
SCEN = ["S1", "S2", "S3", "S4", "S5"]


def load(lo, hi):
    Xs, ys, runs = [], [], []
    for sd in range(lo, hi + 1):
        for sc in SCEN:
            r = json.load(open(f"{HERE}/results/train/{sc}_B2_seed{sd}.json"))["entry_counts_per_min"]
            X, y = windows(r["A"][:130], r["B"][:130])
            Xs.append(X); ys.append(y); runs.append((sc, sd, r))
    return np.concatenate(Xs), np.concatenate(ys), runs


def metrics(p, y):
    """MAE, RMSE and floored MAPE in veh/h. The denominator is floored at 1 veh/h; the number of
    windows that actually use the floor is reported so the label can be checked."""
    d = (p - y) * SCALE * HOR * 4
    t = y * SCALE * HOR * 4
    floored = int((t < 1.0).sum())
    return {"MAE": float(np.abs(d).mean()), "RMSE": float(np.sqrt((d ** 2).mean())),
            "floored_MAPE_pct": float((np.abs(d) / np.maximum(t, 1.0)).mean() * 100),
            "windows_scored": int(t.size), "windows_using_floor": floored,
            "min_actual_veh_per_h": float(t.min())}


def train(kind, seed, Xtr, ytr, Xva, yva):
    torch.manual_seed(seed); np.random.seed(seed); torch.set_num_threads(2)
    net = Net(kind); opt = torch.optim.Adam(net.parameters(), 1e-3); lf = nn.L1Loss()
    Xt, yt, Xv, yv = map(torch.tensor, (Xtr, ytr, Xva, yva))
    best, bs, bad, ep_used = 1e9, None, 0, 0
    for ep in range(100):
        net.train()
        perm = torch.randperm(len(Xt))
        for i in range(0, len(Xt), 64):
            idx = perm[i:i + 64]
            opt.zero_grad(); lf(net(Xt[idx]), yt[idx]).backward(); opt.step()
        net.eval()
        with torch.no_grad():
            v = lf(net(Xv), yv).item() * SCALE * HOR * 4
        ep_used = ep + 1
        if v < best - 1e-9:
            best, bs, bad = v, {k: x.clone() for k, x in net.state_dict().items()}, 0
        else:
            bad += 1
            if bad >= 10:
                break
    net.load_state_dict(bs)
    return net, best, ep_used


def main():
    Xtr, ytr, rtr = load(201, 230)
    Xva, yva, _ = load(231, 235)
    Xte, yte, rte = load(236, 245)
    res = {"split": {"train_seeds": "201-230", "val_seeds": "231-235", "test_seeds": "236-245"},
           "models": {}}
    nets = {}
    for kind in ("lstm", "gru"):
        runs = []
        for s in (1, 2, 3):
            net, v, ep = train(kind, s, Xtr, ytr, Xva, yva)
            with torch.no_grad():
                pt = net.eval()(torch.tensor(Xte)).numpy()
            runs.append({"seed": s, "val_MAE": v, "epochs": ep, "test": metrics(pt, yte)})
            nets[(kind, s)] = (net, v)
            print(kind, s, round(v, 2), ep, flush=True)
        res["models"][kind] = {"runs": runs,
                               "mean_val_MAE": float(np.mean([r["val_MAE"] for r in runs]))}
    l, g = res["models"]["lstm"]["mean_val_MAE"], res["models"]["gru"]["mean_val_MAE"]
    winner = "lstm" if l < g * 0.99 else "gru"       # within 1% -> GRU
    res["winner"] = winner
    res["selection_rule"] = "lower mean validation MAE; within 1% choose GRU"
    s_best = min((1, 2, 3), key=lambda s: nets[(winner, s)][1])
    net = nets[(winner, s_best)][0]
    os.makedirs(f"{HERE}/models", exist_ok=True)
    torch.save({"kind": winner, "state": net.state_dict()}, f"{HERE}/models/forecaster.pt")

    # baselines on the same scored windows
    last = (Xte[:, -HOR:, :].sum(1) / (SCALE * HOR) * SCALE).astype(np.float32)
    H = np.mean([[[np.sum(r[d][m:m + HOR]) for d in "AB"] for m in range(LOOK, 130 - HOR + 1)]
                 for _, _, r in rtr], 0)
    yh = np.concatenate([H / (SCALE * HOR) for _ in rte]).astype(np.float32)
    res["baselines"] = {"last_interval": metrics(last, yte),
                        "historical_average": metrics(yh, yte)}
    res["selected"] = {"kind": winner, "train_seed": s_best,
                       "test": next(r for r in res["models"][winner]["runs"]
                                    if r["seed"] == s_best)["test"]}
    json.dump(res, open(f"{HERE}/results/forecast_results.json", "w"), indent=1)
    print(json.dumps({k: res[k] for k in ("winner", "baselines", "selected")}, indent=1))


if __name__ == "__main__":
    main()
