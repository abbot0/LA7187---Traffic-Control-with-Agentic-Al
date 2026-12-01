"""Trigger agreement of the SELECTED GRU checkpoint (not the 5-seed ensemble),
under the corrected frozen thresholds."""
import sys, os, json, numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import forecast_model as fm
from forecast_model import windows, SCALE, HOR, LOOK
HERE = os.path.dirname(os.path.abspath(__file__)); SCEN = ["S1","S2","S3","S4","S5"]
U = SCALE*HOR*4
VC_TH, RATIO_TH, LANE_CAP = 0.85, 1.3, 1000.0

def load(lo, hi):
    X, y = [], []
    for sd in range(lo, hi+1):
        for s in SCEN:
            r = json.load(open(f"{HERE}/results/train/{s}_B2_seed{sd}.json"))["entry_counts_per_min"]
            a, b = windows(r["A"][:130], r["B"][:130]); X.append(a); y.append(b)
    return np.concatenate(X), np.concatenate(y)

Xte, yte = load(236, 245)

def fire(v):
    f = v*U; vc = f/(2*LANE_CAP)
    rA = f[:,0]/np.maximum(f[:,1],1); rB = f[:,1]/np.maximum(f[:,0],1)
    A = (vc[:,0]>=VC_TH)&(rA>=RATIO_TH)&(vc[:,1]<=0.80)
    B = (vc[:,1]>=VC_TH)&(rB>=RATIO_TH)&(vc[:,0]<=0.80)
    return np.where(A,1,np.where(B,-1,0))

net = fm.load_model(f"{HERE}/models/forecaster.pt").net
with torch.no_grad():
    p = net(torch.tensor(Xte, dtype=torch.float32)).numpy()
a, b = fire(p), fire(yte)
print(json.dumps(dict(windows=int(len(yte)),
    agreement_pct=round(float((a==b).mean()*100),1),
    false_trigger_pct=round(float(((a!=0)&(a!=b)).mean()*100),1),
    MAE=round(float(abs((p-yte)*U).mean()),1)), indent=1))
