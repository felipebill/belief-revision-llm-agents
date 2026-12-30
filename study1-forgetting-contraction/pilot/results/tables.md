### Budget: moderate, exact extraction (noise 0)

| Policy | Useful retained (%) | Obsolete removed (%) | Answerable probes (%) | Current evidence present (%) | Useful share of context (%) | Tokens processed (x C1) | Removal events |
|---|---|---|---|---|---|---|---|
| Full history (C1) | 100.0 [100.0, 100.0] | 0.0 [0.0, 0.0] | 52.6 [50.3, 55.0] | 100.0 [100.0, 100.0] | 26.1 [24.6, 27.6] | 1.00 [1.00, 1.00] | 0.0 |
| Random | 65.5 [63.4, 67.8] | 67.8 [65.3, 70.2] | 48.5 [46.4, 50.6] | 81.6 [79.9, 83.3] | 35.5 [33.4, 37.7] | 0.66 [0.65, 0.68] | 4.7 |
| Drop oldest (C2) | 73.3 [71.1, 75.3] | 75.0 [72.4, 77.6] | 56.7 [54.5, 59.0] | 89.2 [87.7, 90.8] | 41.0 [38.6, 43.5] | 0.67 [0.65, 0.68] | 4.7 |
| Supersession filter + drop oldest | 76.4 [74.0, 78.8] | 91.2 [89.7, 92.6] | 72.8 [70.9, 74.9] | 92.2 [90.8, 93.8] | 43.8 [41.5, 46.4] | 0.62 [0.61, 0.63] | 15.3 |
| Time decay | 72.9 [70.7, 75.1] | 74.4 [71.9, 76.8] | 57.7 [55.4, 60.0] | 92.0 [90.5, 93.5] | 41.5 [39.3, 44.0] | 0.67 [0.65, 0.68] | 4.7 |
| Forgetting, uniform (C4a) | 89.2 [86.7, 91.5] | 41.0 [37.0, 45.0] | 52.7 [50.3, 55.0] | 98.2 [97.5, 98.8] | 54.9 [52.2, 57.6] | 0.55 [0.54, 0.56] | 30.9 |
| Forgetting, weighted (C4b) | 89.9 [87.4, 92.1] | 34.9 [31.6, 38.3] | 51.6 [49.3, 53.9] | 97.2 [96.5, 98.0] | 53.2 [50.7, 55.7] | 0.55 [0.54, 0.56] | 31.0 |
| DBR: forgetting + contraction (C5) | 99.3 [98.5, 100.0] | 95.8 [95.0, 96.6] | 90.7 [89.3, 92.0] | 99.9 [99.8, 100.0] | 90.0 [88.5, 91.6] | 0.39 [0.37, 0.40] | 39.8 |

### Budget: tight, exact extraction (noise 0)

| Policy | Useful retained (%) | Obsolete removed (%) | Answerable probes (%) | Current evidence present (%) | Useful share of context (%) | Tokens processed (x C1) | Removal events |
|---|---|---|---|---|---|---|---|
| Full history (C1) | 100.0 [100.0, 100.0] | 0.0 [0.0, 0.0] | 52.6 [50.3, 55.0] | 100.0 [100.0, 100.0] | 26.1 [24.6, 27.6] | 1.00 [1.00, 1.00] | 0.0 |
| Random | 48.0 [45.9, 49.9] | 89.7 [88.1, 91.2] | 43.6 [41.8, 45.4] | 59.0 [57.2, 60.8] | 47.8 [44.9, 51.0] | 0.37 [0.36, 0.38] | 10.9 |
| Drop oldest (C2) | 52.1 [49.9, 54.4] | 92.5 [91.0, 93.9] | 49.9 [48.2, 51.7] | 65.4 [63.5, 67.2] | 52.8 [50.0, 55.7] | 0.37 [0.36, 0.38] | 10.9 |
| Supersession filter + drop oldest | 54.1 [51.7, 56.6] | 97.3 [96.5, 98.1] | 58.7 [56.8, 60.7] | 67.8 [65.7, 69.7] | 56.7 [53.8, 59.5] | 0.36 [0.35, 0.36] | 18.6 |
| Time decay | 51.8 [49.5, 54.0] | 91.0 [89.4, 92.6] | 49.5 [47.7, 51.3] | 68.1 [66.2, 70.0] | 53.2 [50.1, 56.3] | 0.37 [0.36, 0.38] | 10.8 |
| Forgetting, uniform (C4a) | 59.2 [56.6, 61.9] | 82.7 [80.6, 84.8] | 47.9 [45.7, 50.1] | 74.7 [72.5, 76.9] | 65.1 [62.2, 68.0] | 0.34 [0.33, 0.35] | 34.1 |
| Forgetting, weighted (C4b) | 58.7 [56.2, 61.2] | 81.1 [78.8, 83.3] | 48.0 [45.7, 50.2] | 75.0 [72.8, 77.0] | 63.8 [60.9, 67.0] | 0.34 [0.33, 0.35] | 34.3 |
| DBR: forgetting + contraction (C5) | 71.9 [68.8, 75.1] | 98.1 [97.5, 98.7] | 79.8 [77.8, 81.7] | 85.9 [83.8, 87.9] | 86.9 [84.7, 88.9] | 0.30 [0.29, 0.31] | 40.8 |

### Extraction noise (answerable probes, %)

| Budget | Policy | noise 0 | noise 0.2 | noise 0.4 |
|---|---|---|---|---|
| moderate | Forgetting, uniform (C4a) | 52.7 [50.3, 55.0] | 48.8 [46.2, 51.2] | 43.0 [40.9, 45.1] |
| moderate | Forgetting, weighted (C4b) | 51.6 [49.3, 53.9] | 48.3 [45.9, 50.7] | 42.5 [40.4, 44.4] |
| moderate | DBR: forgetting + contraction (C5) | 90.7 [89.3, 92.0] | 78.2 [75.9, 80.5] | 64.5 [62.1, 66.8] |
| tight | Forgetting, uniform (C4a) | 47.9 [45.7, 50.1] | 46.8 [44.5, 49.0] | 43.5 [41.6, 45.3] |
| tight | Forgetting, weighted (C4b) | 48.0 [45.7, 50.2] | 45.4 [43.1, 47.5] | 43.3 [41.3, 45.1] |
| tight | DBR: forgetting + contraction (C5) | 79.8 [77.8, 81.7] | 69.0 [66.6, 71.4] | 58.7 [56.5, 60.9] |

### Paired difference, DBR (C5) minus baseline, answerable probes (pp)

| Budget | Noise | vs. | Difference [95% CI] |
|---|---|---|---|
| moderate | 0.0 | Random | +42.2 [+39.7, +44.6] |
| moderate | 0.0 | Drop oldest (C2) | +34.0 [+31.2, +36.6] |
| moderate | 0.0 | Supersession filter + drop oldest | +17.9 [+15.6, +20.1] |
| moderate | 0.0 | Time decay | +33.0 [+30.4, +35.7] |
| moderate | 0.0 | Forgetting, uniform (C4a) | +38.0 [+35.4, +40.6] |
| moderate | 0.0 | Forgetting, weighted (C4b) | +39.1 [+36.4, +41.6] |
| moderate | 0.2 | Random | +29.7 [+27.1, +32.4] |
| moderate | 0.2 | Drop oldest (C2) | +21.5 [+18.4, +24.4] |
| moderate | 0.2 | Supersession filter + drop oldest | +5.4 [+2.6, +8.1] |
| moderate | 0.2 | Time decay | +20.5 [+17.6, +23.4] |
| moderate | 0.2 | Forgetting, uniform (C4a) | +29.5 [+27.2, +31.8] |
| moderate | 0.2 | Forgetting, weighted (C4b) | +29.9 [+27.7, +32.1] |
| moderate | 0.4 | Random | +16.0 [+13.0, +18.7] |
| moderate | 0.4 | Drop oldest (C2) | +7.8 [+4.7, +10.6] |
| moderate | 0.4 | Supersession filter + drop oldest | -8.4 [-11.2, -5.4] |
| moderate | 0.4 | Time decay | +6.8 [+3.6, +9.8] |
| moderate | 0.4 | Forgetting, uniform (C4a) | +21.5 [+19.5, +23.4] |
| moderate | 0.4 | Forgetting, weighted (C4b) | +22.0 [+20.1, +24.0] |
| tight | 0.0 | Random | +36.3 [+33.7, +38.7] |
| tight | 0.0 | Drop oldest (C2) | +30.0 [+27.6, +32.1] |
| tight | 0.0 | Supersession filter + drop oldest | +21.1 [+18.9, +23.2] |
| tight | 0.0 | Time decay | +30.3 [+28.0, +32.5] |
| tight | 0.0 | Forgetting, uniform (C4a) | +31.9 [+29.2, +34.5] |
| tight | 0.0 | Forgetting, weighted (C4b) | +31.9 [+29.1, +34.5] |
| tight | 0.2 | Random | +25.4 [+22.5, +28.1] |
| tight | 0.2 | Drop oldest (C2) | +19.1 [+16.6, +21.6] |
| tight | 0.2 | Supersession filter + drop oldest | +10.2 [+7.7, +12.7] |
| tight | 0.2 | Time decay | +19.5 [+17.0, +21.8] |
| tight | 0.2 | Forgetting, uniform (C4a) | +22.2 [+19.7, +24.6] |
| tight | 0.2 | Forgetting, weighted (C4b) | +23.6 [+21.3, +25.9] |
| tight | 0.4 | Random | +15.2 [+12.4, +17.9] |
| tight | 0.4 | Drop oldest (C2) | +8.9 [+6.4, +11.3] |
| tight | 0.4 | Supersession filter + drop oldest | +0.0 [-2.4, +2.6] |
| tight | 0.4 | Time decay | +9.2 [+6.6, +11.7] |
| tight | 0.4 | Forgetting, uniform (C4a) | +15.3 [+13.0, +17.4] |
| tight | 0.4 | Forgetting, weighted (C4b) | +15.4 [+13.6, +17.4] |
