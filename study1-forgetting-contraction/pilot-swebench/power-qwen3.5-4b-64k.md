Pilot: 11 of 33 runs solved (33.3%); 6 of 11 tasks solved at least once.
95% interval of the resolve rate, bootstrap over tasks: 12.1% to 57.6%.
Within-task variance w = 0.121.

Assumed rates use w = rate * (1 - rate) * 0.5 (half of the variance between tasks by default). tau = 0.

Tasks needed for 80% power to show non-inferiority with margin 0.05 when the true difference is zero:

| resolve rate | runs per task and condition | alpha = 0.05 (single test) | alpha = 0.05/6 (first Holm step) |
|---|---|---|---|
| 33% (pilot) | 3 | 200 | 339 |
| 33% (pilot) | 10 | 60 | 102 |
| 10% (assumed) | 3 | 75 | 126 |
| 10% (assumed) | 10 | 23 | 38 |
| 20% (assumed) | 3 | 132 | 224 |
| 20% (assumed) | 10 | 40 | 68 |
| 30% (assumed) | 3 | 174 | 294 |
| 30% (assumed) | 10 | 52 | 88 |

What the available tasks can decide. The detectable difference is the smallest true gain, in percentage points, found with 80% power by a superiority test; the power is that of the non-inferiority test (paired bootstrap, simulated).

| resolve rate | tasks | runs | detectable difference, alpha = 0.05 | alpha = 0.05/6 | power, margin 0.05, alpha 0.05 |
|---|---|---|---|---|---|
| 33% (pilot) | 45 (tier A) | 3 | 10.5 | 13.7 | 33% |
| 33% (pilot) | 45 (tier A) | 10 | 5.8 | 7.5 | 68% |
| 33% (pilot) | 103 (tiers A+B) | 3 | 7.0 | 9.1 | 57% |
| 33% (pilot) | 103 (tiers A+B) | 10 | 3.8 | 5.0 | 93% |
| 33% (pilot) | 300 (SWE-bench Lite) | 3 | 4.1 | 5.3 | 91% |
| 33% (pilot) | 300 (SWE-bench Lite) | 10 | 2.2 | 2.9 | 100% |
| 10% (assumed) | 45 (tier A) | 3 | 6.4 | 8.4 | 62% |
| 10% (assumed) | 45 (tier A) | 10 | 3.5 | 4.6 | 92% |
| 10% (assumed) | 103 (tiers A+B) | 3 | 4.2 | 5.5 | 87% |
| 10% (assumed) | 103 (tiers A+B) | 10 | 2.3 | 3.0 | 100% |
| 10% (assumed) | 300 (SWE-bench Lite) | 3 | 2.5 | 3.2 | 100% |
| 10% (assumed) | 300 (SWE-bench Lite) | 10 | 1.4 | 1.8 | 100% |
| 20% (assumed) | 45 (tier A) | 3 | 8.6 | 11.1 | 43% |
| 20% (assumed) | 45 (tier A) | 10 | 4.7 | 6.1 | 82% |
| 20% (assumed) | 103 (tiers A+B) | 3 | 5.7 | 7.4 | 77% |
| 20% (assumed) | 103 (tiers A+B) | 10 | 3.1 | 4.0 | 99% |
| 20% (assumed) | 300 (SWE-bench Lite) | 3 | 3.3 | 4.3 | 96% |
| 20% (assumed) | 300 (SWE-bench Lite) | 10 | 1.8 | 2.4 | 100% |
| 30% (assumed) | 45 (tier A) | 3 | 9.8 | 12.8 | 37% |
| 30% (assumed) | 45 (tier A) | 10 | 5.4 | 7.0 | 78% |
| 30% (assumed) | 103 (tiers A+B) | 3 | 6.5 | 8.4 | 62% |
| 30% (assumed) | 103 (tiers A+B) | 10 | 3.6 | 4.6 | 97% |
| 30% (assumed) | 300 (SWE-bench Lite) | 3 | 3.8 | 4.9 | 94% |
| 30% (assumed) | 300 (SWE-bench Lite) | 10 | 2.1 | 2.7 | 100% |
