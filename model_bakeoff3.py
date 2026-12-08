"""Forecaster benchmark, v3. Supplementary to the LSTM-vs-GRU rule fixed before training.
This is the version reported in the paper. It differs from v2 in three ways: the flow-ratio
threshold is the corrected calibration winner (1.3, not 1.7), each architecture's result is
cached under results/bakeoff_cache/ so an interrupted run resumes, and it writes
results/model_bakeoff3.json.

Carried over from v2, and v2's improvements over v1:
  - 5 training seeds per architecture; mean +/- SD reported, not the single best run
  - paired bootstrap against the selected GRU, so "better" is tested rather than asserted
  - error broken down per scenario, and separately inside the peak window
  - bias reported, because the controller reacts asymmetrically to over- and under-prediction
  - DECISION ACCURACY: how often the forecast produces the same lane-trigger verdict as
    perfect foresight, using the frozen thresholds. This is what the controller actually needs.
"""
import sys, os, json, time, numpy as np, torch, torch.nn as nn
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from forecast_model import windows, SCALE, HOR, LOOK
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
HERE=os.path.dirname(os.path.abspath(__file__)); SCEN=["S1","S2","S3","S4","S5"]
torch.set_num_threads(2); U=SCALE*HOR*4
VC_TH, RATIO_TH, LANE_CAP = 0.85, 1.3, 1000.0      # frozen proposed-method thresholds, corrected re-run
SEEDS=(1,2,3,4,5)

def load(lo,hi):
    X,y,sc,mn=[],[],[],[]
    for sd in range(lo,hi+1):
        for s in SCEN:
            r=json.load(open(f"{HERE}/results/train/{s}_B2_seed{sd}.json"))["entry_counts_per_min"]
            a,b=windows(r["A"][:130],r["B"][:130]); X.append(a); y.append(b)
            sc += [s]*len(a); mn += list(range(LOOK, LOOK+len(a)))
    return np.concatenate(X),np.concatenate(y),np.array(sc),np.array(mn)

Xtr,ytr,_,_=load(201,230); Xva,yva,_,_=load(231,235); Xte,yte,ste,mte=load(236,245)

def err(p,y=yte,mask=None):
    m=slice(None) if mask is None else mask
    d=(p[m]-y[m])*U; t=y[m]*U
    return dict(MAE=float(abs(d).mean()),RMSE=float(np.sqrt((d**2).mean())),
                MAPE=float((abs(d)/np.maximum(t,1)).mean()*100),bias=float(d.mean()))

def decision(p,y=yte):
    """Would this forecast fire the lane trigger when perfect foresight would, and vice versa?"""
    def fire(v):
        f=v*U; vc=f/(2*LANE_CAP)
        rA=f[:,0]/np.maximum(f[:,1],1); rB=f[:,1]/np.maximum(f[:,0],1)
        A=(vc[:,0]>=VC_TH)&(rA>=RATIO_TH)&(vc[:,1]<=0.80)
        B=(vc[:,1]>=VC_TH)&(rB>=RATIO_TH)&(vc[:,0]<=0.80)
        return np.where(A,1,np.where(B,2,0))
    a,b=fire(p),fire(y)
    return dict(agreement=float((a==b).mean()*100),
                false_trigger=float(((a!=0)&(a!=b)).mean()*100),
                missed_trigger=float(((b!=0)&(a!=b)).mean()*100))

class Net(nn.Module):
    def __init__(s,kind,u=64):
        super().__init__(); s.kind=kind
        if kind in("lstm","gru","bilstm"):
            R=nn.LSTM if "lstm" in kind else nn.GRU
            s.rnn=R(2,u,1,batch_first=True,bidirectional=(kind=="bilstm"))
            s.out=nn.Linear(u*(2 if kind=="bilstm" else 1),2)
        elif kind=="cnnlstm":
            s.conv=nn.Sequential(nn.Conv1d(2,32,3,padding=1),nn.ReLU(),nn.Conv1d(32,32,3,padding=1),nn.ReLU())
            s.rnn=nn.LSTM(32,u,1,batch_first=True); s.out=nn.Linear(u,2)
        elif kind=="mlp":
            s.net=nn.Sequential(nn.Flatten(),nn.Linear(LOOK*2,128),nn.ReLU(),nn.Linear(128,64),nn.ReLU(),nn.Linear(64,2))
        s.drop=nn.Dropout(0.1)
    def forward(s,x):
        if s.kind=="mlp": return s.net(x)
        if s.kind=="cnnlstm": x=s.conv(x.transpose(1,2)).transpose(1,2)
        h,_=s.rnn(x); return s.out(s.drop(h[:,-1]))

def train(kind,seed):
    torch.manual_seed(seed); np.random.seed(seed)
    n=Net(kind); opt=torch.optim.Adam(n.parameters(),1e-3); lf=nn.L1Loss()
    Xt,yt,Xv,yv=map(torch.tensor,(Xtr,ytr,Xva,yva)); best,bs,bad=1e9,None,0
    for ep in range(100):
        n.train(); perm=torch.randperm(len(Xt))
        for i in range(0,len(Xt),64):
            k=perm[i:i+64]; opt.zero_grad(); lf(n(Xt[k]),yt[k]).backward(); opt.step()
        n.eval()
        with torch.no_grad(): v=lf(n(Xv),yv).item()*U
        if v<best-1e-9: best,bs,bad=v,{k:x.clone() for k,x in n.state_dict().items()},0
        else:
            bad+=1
            if bad>=10: break
    n.load_state_dict(bs); n.eval()
    with torch.no_grad(): return best, n(torch.tensor(Xte)).numpy()

res={}
res["last interval"]=dict(preds=[Xte[:,-HOR:,:].sum(1)/(SCALE*HOR)*SCALE],val=None)
res["historical average"]=dict(preds=[np.tile(ytr.mean(0),(len(yte),1))],val=None)
f=lambda X:X.reshape(len(X),-1)
res["ridge"]=dict(preds=[Ridge(alpha=1.0).fit(f(Xtr),ytr).predict(f(Xte))],val=None)
gb=[HistGradientBoostingRegressor(max_iter=300,random_state=0).fit(f(Xtr),ytr[:,i]) for i in (0,1)]
res["gradient boosting"]=dict(preds=[np.stack([g.predict(f(Xte)) for g in gb],1)],val=None)
CACHE=f"{HERE}/results/bakeoff_cache"; os.makedirs(CACHE,exist_ok=True)
for kind in ("mlp","cnnlstm","bilstm","lstm","gru"):
    cf=f"{CACHE}/{kind}.npz"
    if os.path.exists(cf):
        z=np.load(cf); ps=list(z["preds"]); vs=list(z["val"])
        res[kind.upper()]=dict(preds=ps,val=vs)
        print(f"  {kind}: loaded from cache  val MAE {np.mean(vs):.1f}+-{np.std(vs,ddof=1):.1f}",flush=True)
        continue
    t0=time.time(); vs=[];ps=[]
    for s in SEEDS:
        v,p=train(kind,s); vs.append(v); ps.append(p)
    res[kind.upper()]=dict(preds=ps,val=vs)
    np.savez(cf,preds=np.array(ps),val=np.array(vs))
    print(f"  {kind}: {len(SEEDS)} seeds in {time.time()-t0:.0f}s  val MAE {np.mean(vs):.1f}+-{np.std(vs,ddof=1):.1f}",flush=True)

gru=np.mean([err(p)["MAE"] for p in res["GRU"]["preds"]])
rng=np.random.default_rng(0); n=len(yte)
out=[]
for name,d in res.items():
    maes=[err(p)["MAE"] for p in d["preds"]]
    e=err(np.mean(d["preds"],0)); dec=decision(np.mean(d["preds"],0))
    # paired bootstrap of the MAE difference against the selected GRU (ensemble vs ensemble)
    pg=np.mean(res["GRU"]["preds"],0); pm=np.mean(d["preds"],0)
    diffs=[]
    for _ in range(400):
        idx=rng.integers(0,n,n)
        diffs.append(abs((pm[idx]-yte[idx])*U).mean()-abs((pg[idx]-yte[idx])*U).mean())
    lo,hi=np.percentile(diffs,[2.5,97.5])
    peak=(mte>=50)&(mte<=100)
    out.append(dict(model=name,val_MAE=(float(np.mean(d["val"])) if d["val"] else None),
        val_SD=(float(np.std(d["val"],ddof=1)) if d["val"] and len(d["val"])>1 else None),
        test_MAE_mean=float(np.mean(maes)),test_MAE_SD=(float(np.std(maes,ddof=1)) if len(maes)>1 else None),
        **e, peak_MAE=err(pm,mask=peak)["MAE"],
        per_scenario={s:round(err(pm,mask=(ste==s))["MAE"],1) for s in SCEN},
        vs_GRU_MAE=float(np.mean(maes)-gru), ci95=[float(lo),float(hi)], **dec))
out.sort(key=lambda r:r["test_MAE_mean"])
json.dump(out,open(f"{HERE}/results/model_bakeoff3.json","w"),indent=1)
print(f"\n{'model':20}{'test MAE':>14}{'MAPE':>7}{'bias':>8}{'peak MAE':>10}{'vs GRU (95% CI)':>22}{'decision':>10}{'false':>7}")
for r in out:
    sd=f"+-{r['test_MAE_SD']:.1f}" if r['test_MAE_SD'] else "      "
    print(f"{r['model']:20}{r['test_MAE_mean']:>8.1f}{sd:>6}{r['MAPE']:>6.1f}%{r['bias']:>+8.1f}{r['peak_MAE']:>10.1f}"
          f"{r['vs_GRU_MAE']:>+9.1f} [{r['ci95'][0]:+.0f},{r['ci95'][1]:+.0f}]{r['agreement']:>9.1f}%{r['false_trigger']:>6.1f}%")
print("\nper-scenario test MAE (veh/h)")
print(f"{'model':20}"+"".join(f"{s:>9}" for s in SCEN))
for r in out: print(f"{r['model']:20}"+"".join(f"{r['per_scenario'][s]:>9.1f}" for s in SCEN))
