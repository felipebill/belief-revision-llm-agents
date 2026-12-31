Pilot: 7 of 33 runs solved (21.2%); 5 of 11 tasks solved at least once.
95% interval of the resolve rate, bootstrap over tasks: 6.1% to 36.4%.
Within-task variance w = 0.152.

Assumed rates use w = rate * (1 - rate) * 0.5 (half of the variance between tasks by default). tau = 0.

Tasks needed for 80% power to show non-inferiority with margin 0.05 when the true difference is zero:

| resolve rate | runs per task and condition | alpha = 0.05 (single test) | alpha = 0.05/6 (first Holm step) |
|---|---|---|---|
| 21% (pilot) | 3 | 250 | 423 |
| 21% (pilot) | 10 | 75 | 127 |

What the available tasks can decide. The detectable difference is the smallest true gain, in percentage points, found with 80% power by a superiority test; the power is that of the non-inferiority test (paired bootstrap, simulated).

| resolve rate | tasks | runs | detectable difference, alpha = 0.05 | alpha = 0.05/6 | power, margin 0.05, alpha 0.05 |
|---|---|---|---|---|---|
| 21% (pilot) | 45 (tier A) | 3 | 11.8 | 15.3 | 28% |
| 21% (pilot) | 45 (tier A) | 10 | 6.5 | 8.4 | 57% |
| 21% (pilot) | 103 (tiers A+B) | 3 | 7.8 | 10.1 | 46% |
| 21% (pilot) | 103 (tiers A+B) | 10 | 4.3 | 5.5 | 89% |
| 21% (pilot) | 300 (SWE-bench Lite) | 3 | 4.6 | 5.9 | 88% |
| 21% (pilot) | 300 (SWE-bench Lite) | 10 | 2.5 | 3.3 | 100% |
