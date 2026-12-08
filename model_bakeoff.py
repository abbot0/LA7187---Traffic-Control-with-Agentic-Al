"""Supplementary forecaster comparison. Same data, same split, same target as the study.

NOT a change to the selection rule fixed before training (LSTM vs GRU, GRU on a tie) -- this is a
separate benchmark to test whether a better forecaster would change the control outcome.
Target: next-15-min total per direction, reported in veh/h.
"""
import sys, os, json, time, numpy as np, torch, torch.nn as nn
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from forecast_model import windows, SCALE, HOR, LOOK
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
HERE = os.path.dirname(os.path.abspath(__file__)); SCEN = ["S1","S2","S3","S4","S5"]
torch.set_num_threads(2)

def load(lo, hi):
    X, y = [], []
    for sd in range(lo, hi+1):
        for sc in SCEN:
            r = json.load(open(f"{HERE}/results/train/{sc}_B2_seed{sd}.json"))["entry_counts_per_min"]
            a, b = windows(r["A"][:130], r["B"][:130]); X.append(a); y.append(b)
    return np.concatenate(X), np.concatenate(y)

Xtr,ytr = load(201,230); Xva,yva = load(231,235); Xte,yte = load(236,245)
U = SCALE*HOR*4                                    # scale factor to veh/h
def report(p, y=yte):
    d=(p-y)*U; t=y*U
    return dict(MAE=float(abs(d).mean()), RMSE=float(np.sqrt((d**2).mean())),
                MAPE=float((abs(d)/np.maximum(t,1)).mean()*100))

class Net(nn.Module):
    def __init__(s, kind, units=64):
        super().__init__()
        s.kind=kind
        if kind in ("lstm","gru","bilstm"):
            R = nn.LSTM if "lstm" in kind else nn.GRU
            s.rnn=R(2,units,1,batch_first=True,bidirectional=(kind=="bilstm"))
            s.out=nn.Linear(units*(2 if kind=="bilstm" else 1),2)
        elif kind=="cnnlstm":
            s.conv=nn.Sequential(nn.Conv1d(2,32,3,padding=1),nn.ReLU(),nn.Conv1d(32,32,3,padding=1),nn.ReLU())
            s.rnn=nn.LSTM(32,units,1,batch_first=True); s.out=nn.Linear(units,2)
        elif kind=="mlp":
            s.net=nn.Sequential(nn.Flatten(),nn.Linear(LOOK*2,128),nn.ReLU(),nn.Linear(128,64),nn.ReLU(),nn.Linear(64,2))
        elif kind=="tcn":
            s.net=nn.Sequential(nn.Conv1d(2,48,5,padding=4,dilation=1),nn.ReLU(),
                                nn.Conv1d(48,48,5,padding=8,dilation=2),nn.ReLU(),
                                nn.AdaptiveAvgPool1d(1),nn.Flatten(),nn.Linear(48,2))
        s.drop=nn.Dropout(0.1)
    def forward(s,x):
        if s.kind=="mlp": return s.net(x)
        if s.kind=="tcn": return s.net(x.transpose(1,2))
        if s.kind=="cnnlstm": x=s.conv(x.transpose(1,2)).transpose(1,2)
        h,_=s.rnn(x); return s.out(s.drop(h[:,-1]))

def train_nn(kind, seed):
    torch.manual_seed(seed); np.random.seed(seed)
    n=Net(kind); opt=torch.optim.Adam(n.parameters(),1e-3); lf=nn.L1Loss()
    Xt,yt,Xv,yv=map(torch.tensor,(Xtr,ytr,Xva,yva))
    best,bs,bad=1e9,None,0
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
    with torch.no_grad(): p=n(torch.tensor(Xte)).numpy()
    return best, p

rows=[]
# naive baselines
rows.append(("last interval (naive)", None, report(Xte[:,-HOR:,:].sum(1)/(SCALE*HOR)*SCALE)))
H=ytr.reshape(-1, 86, 2).mean(0) if len(ytr)%86==0 else None
rows.append(("historical average", None, report(np.tile(ytr.mean(0),(len(yte),1)))))
# classical
f=lambda X: X.reshape(len(X),-1)
r=Ridge(alpha=1.0).fit(f(Xtr),ytr); rows.append(("ridge regression", None, report(r.predict(f(Xte)))))
gb=[HistGradientBoostingRegressor(max_iter=300).fit(f(Xtr),ytr[:,i]) for i in (0,1)]
rows.append(("gradient boosting", None, report(np.stack([g.predict(f(Xte)) for g in gb],1))))
# neural
for kind in ("mlp","tcn","cnnlstm","bilstm","lstm","gru"):
    t0=time.time(); vs=[]; ps=[]
    for s in (1,2,3):
        v,p=train_nn(kind,s); vs.append(v); ps.append(p)
    best=int(np.argmin(vs))
    rows.append((kind.upper(), float(np.mean(vs)), report(ps[best])))
    print(f"  {kind} done in {time.time()-t0:.0f}s", flush=True)

print(f"\n{'model':24}{'val MAE':>10}{'test MAE':>10}{'RMSE':>9}{'MAPE':>8}")
for n,v,m in sorted(rows,key=lambda x:x[2]['MAE']):
    print(f"{n:24}{(f'{v:.1f}' if v else '-'):>10}{m['MAE']:>10.1f}{m['RMSE']:>9.1f}{m['MAPE']:>7.1f}%")
json.dump([{"model":n,"val_MAE":v,**m} for n,v,m in rows], open(f"{HERE}/results/model_bakeoff.json","w"), indent=1)
