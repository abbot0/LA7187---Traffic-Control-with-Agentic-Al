"""Check every quantitative claim in the rewritten paper against results/eval_fixed."""
import glob, json, os, re, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
from scipy import stats
R=[json.load(open(f)) for f in sorted(glob.glob(os.path.join(HERE,'results','eval_fixed','*_seed*.json')))]
def g(sc,m,k): return {r['seed']:r[k] for r in R if r['scenario']==sc and r['method']==m and r.get(k) is not None}
def pair(sc,a,b,k):
    x,y=g(sc,a,k),g(sc,b,k); s=sorted(set(x)&set(y))
    X=np.array([x[i] for i in s],float);Y=np.array([y[i] for i in s],float)
    return (X.mean()-Y.mean())/Y.mean()*100, stats.ttest_rel(X,Y).pvalue
tex=open(sys.argv[1] if len(sys.argv)>1 else os.path.join(HERE,'LA7187_paper_IEEE.tex')).read()
fails=[]
def chk(label, claimed, actual, tol):
    ok=abs(claimed-actual)<=tol
    print(f"{'OK ' if ok else 'BAD'} {label}: paper {claimed}  data {actual:.3f}")
    if not ok: fails.append(label)

# delay means in Table I
for sc,vals in [('S1',(25.5,17.2,17.2,17.2)),('S2',(185.2,26.3,18.6,18.4)),
                ('S3',(195.1,27.2,18.4,18.3)),('S4',(237.3,38.5,19.0,18.9)),
                ('S5',(116.4,25.2,19.8,18.7))]:
    for m,v in zip(['B1','B2','B3','P'],vals):
        chk(f'TableI {sc} {m}', v, np.mean(list(g(sc,m,'delay_all').values())), 0.05)
# Table II paired
for sc,b2,b3 in [('S1',-0.3,-0.3),('S2',-30.2,-1.2),('S3',-33.0,-0.9),('S4',-51.0,-0.5),('S5',-25.8,-5.7)]:
    chk(f'TableII {sc} vsB2', b2, pair(sc,'P','B2','delay_all')[0], 0.06)
    chk(f'TableII {sc} vsB3', b3, pair(sc,'P','B3','delay_all')[0], 0.06)
# prose claims
q=[pair(sc,'P','B2','queue_mean_heavy')[0] for sc in ['S2','S3','S4','S5']]
chk('queue vsB2 min', -44.3, min(q), 0.06); chk('queue vsB2 max', -28.9, max(q), 0.06)
q1=[pair(sc,'P','B1','queue_mean_heavy')[0] for sc in ['S2','S3','S4','S5']]
chk('queue vsB1 min', -82.8, min(q1), 0.06); chk('queue vsB1 max', -79.4, max(q1), 0.06)
chk('queue S5 vsB3', -5.6, pair('S5','P','B3','queue_mean_heavy')[0], 0.06)
d1=[pair(sc,'P','B1','delay_all')[0] for sc in ['S1','S2','S3','S4','S5']]
chk('delay vsB1 min', -92.1, min(d1), 0.06); chk('delay vsB1 max', -32.7, max(d1), 0.06)
for sc,m,v in [('S2','B1',277.2),('S2','B2',118.3),('S2','P',110.3),
               ('S4','B1',329.4),('S4','B2',130.6),('S4','P',111.0)]:
    chk(f'traveltime {sc} {m}', v, np.mean(list(g(sc,m,'travel_time_all').values())), 0.06)
cg=[np.mean(list(g(sc,'B2','congestion_s_any').values())) for sc in ['S2','S3','S4','S5']]
chk('congestion B2 min', 37, min(cg), 0.6); chk('congestion B2 max', 77, max(cg), 0.6)
# switching
for m,tot in [('P',121),('B3',89)]:
    chk(f'total switches {m}', tot, sum(round(r['switches_per_hour']*2) for r in R if r['method']==m), 0.5)
chk('unnecessary P', 5, sum(r.get('unnecessary_switches',0) or 0 for r in R if r['method']=='P'), 0.5)
chk('unnecessary B3', 0, sum(r.get('unnecessary_switches',0) or 0 for r in R if r['method']=='B3'), 0.5)
chk('guard blocked P', 17, sum(r.get('guard_blocked_decisions',0) or 0 for r in R if r['method']=='P'), 0.5)
chk('S5 switches P', 40, sum(round(r['switches_per_hour']*2) for r in R if r['method']=='P' and r['scenario']=='S5'), 0.5)
chk('S5 switches B3', 30, sum(round(r['switches_per_hour']*2) for r in R if r['method']=='B3' and r['scenario']=='S5'), 0.5)
chk('first switch P S5', 2100, min(r['first_switch_time_s'] for r in R if r['method']=='P' and r['scenario']=='S5' and r.get('first_switch_time_s')), 0.5)
chk('first switch B3 S5', 2580, min(r['first_switch_time_s'] for r in R if r['method']=='B3' and r['scenario']=='S5' and r.get('first_switch_time_s')), 0.5)
# lane flow share
for sc,v in [('S2',21.3),('S4',21.7),('S5',16.0)]:
    lu=[r['lane_utilisation_AB'] for r in R if r['scenario']==sc and r['method']=='P' and r.get('lane_utilisation_AB')]
    chk(f'flow share {sc}', v, np.mean([x['flow_share_pct_swing'] for x in lu]), 0.06)
# switching rate increases
for sc,v in [('S2',26.3),('S4',20.0),('S5',33.3)]:
    chk(f'switch rate {sc} P vs B3', v, pair(sc,'P','B3','switches_per_hour')[0], 0.06)

# --- claims added after the 3 December guide review ---------------------------
s1p=[r for r in R if r['scenario']=='S1' and r['method']=='P']
s1b=[r for r in R if r['scenario']=='S1' and r['method']=='B3']
chk('S1 proposed total switches', 11, sum(round(r['switches_per_hour']*2) for r in s1p), 0.5)
chk('S1 proposed runs that switch', 4, sum(1 for r in s1p if r['switches_per_hour']>0), 0.5)
chk('S1 reactive total switches', 0, sum(round(r['switches_per_hour']*2) for r in s1b), 0.5)
for sc,pt,pw in [('S2',0.015,0.062),('S3',0.168,0.500),('S4',0.037,0.125),('S5',0.000,0.002)]:
    a=pair(sc,'P','B3','switches_per_hour')
    chk(f'{sc} switch-rate p_t', pt, a[1], 0.002)
for sc,d,pt,pw in [('S1',-0.3,0.538,0.500),('S2',-0.1,0.940,0.922),('S3',-1.1,0.375,0.432),
                   ('S4',0.3,0.874,0.557),('S5',-5.6,0.004,0.010)]:
    x,y=g(sc,'P','queue_mean_heavy'),g(sc,'B3','queue_mean_heavy'); s=sorted(set(x)&set(y))
    X=np.array([x[i] for i in s],float); Y=np.array([y[i] for i in s],float)
    chk(f'{sc} queue vsB3 delta', d, (X.mean()-Y.mean())/Y.mean()*100, 0.06)
    chk(f'{sc} queue vsB3 p_t', pt, stats.ttest_rel(X,Y).pvalue, 0.002)
    chk(f'{sc} queue vsB3 p_w', pw, stats.wilcoxon(X,Y).pvalue, 0.002)
print('\nFAILURES:', fails if fails else 'none')
