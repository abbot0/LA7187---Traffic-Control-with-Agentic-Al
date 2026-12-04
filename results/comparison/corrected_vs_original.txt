Corrected re-run vs original run set
Same corridor, same demand files, same seeds 1-10, same four methods.
Difference: junction-internal lanes now receive the same permission change as the
directional lane they continue. Thresholds re-calibrated on seeds 101-110:
  B3 v/c 0.85 ratio 1.5 persist 2   (was 0.95 / 1.3 / 2)
  P  v/c 0.85 ratio 1.3 persist 3   (was 0.95 / 1.3 / 2)

MEAN DELAY (s/veh), n=10 seeds per cell
scen method    original  corrected
S1   B1            25.5       25.5
S1   B2            17.2       17.2
S1   B3            17.2       17.2
S1   P             17.2       17.2
S2   B1           185.2      185.2
S2   B2            26.3       26.3
S2   B3            26.3       18.6
S2   P             25.4       18.4
S3   B1           195.1      195.1
S3   B2            27.2       27.2
S3   B3            27.6       18.4
S3   P             27.8       18.3
S4   B1           237.3      237.3
S4   B2            38.5       38.5
S4   B3            51.6       19.0
S4   P             51.2       18.9
S5   B1           116.4      116.4
S5   B2            25.2       25.2
S5   B3            25.1       19.8
S5   P             24.6       18.7

B1 and B2 are identical in both sets: neither touches the lane permission,
so this is a reproducibility check on demand generation and the simulator.

PAIRED COMPARISONS, CORRECTED SET (paired by seed within scenario, n=10)
scen contrast      delta%  p_ttest  p_wilcoxon
S1   P vs B1        -32.7    0.000       0.002
S1   P vs B2         -0.3    0.150       0.125
S1   P vs B3         -0.3    0.150       0.125
S2   P vs B1        -90.1    0.000       0.002
S2   P vs B2        -30.2    0.000       0.002
S2   P vs B3         -1.2    0.008       0.010
S3   P vs B1        -90.6    0.000       0.002
S3   P vs B2        -33.0    0.000       0.002
S3   P vs B3         -0.9    0.088       0.105
S4   P vs B1        -92.1    0.000       0.002
S4   P vs B2        -51.0    0.001       0.002
S4   P vs B3         -0.5    0.330       0.375
S5   P vs B1        -83.9    0.000       0.002
S5   P vs B2        -25.8    0.000       0.002
S5   P vs B3         -5.7    0.000       0.002

SWING-LANE USE, direction A->B (share of that direction discharged flow)
Original set: 0.0 % in all 200 runs, 0 vehicles discharged.
scen method   flow share %    veh
S1   B3                0.0      0
S1   P                 0.3      8
S2   B3               21.7    840
S2   P                21.3    826
S3   B3                0.0      0
S3   P                 0.1      2
S4   B3               22.5    902
S4   P                21.7    871
S5   B3               15.6    495
S5   P                16.0    506
S1 and S3 read near zero in this column because in S1 the lane is never allocated
and in S3 the heavy direction is B->A, so the lane is allocated the other way.

SAFETY AND COMPLETENESS, corrected set, all 200 runs
  swing-lane violations 0
  aborted clearances    0
  unfinished vehicles   0
