Pilot: 31 of 78 runs solved (39.7%); 17 of 26 tasks solved at least once.
95% interval of the resolve rate, bootstrap over tasks: 25.6% to 55.1%.
Within-task variance w = 0.141.

Assumed rates use w = rate * (1 - rate) * 0.5 (half of the variance between tasks by default). tau = 0.

Tasks needed for 80% power to show non-inferiority with margin 0.05 when the true difference is zero:

| resolve rate | runs per task and condition | alpha = 0.05 (single test) | alpha = 0.05/6 (first Holm step) |
|---|---|---|---|
| 40% (pilot) | 3 | 233 | 394 |
| 40% (pilot) | 10 | 70 | 119 |
| 30% (assumed) | 3 | 174 | 294 |
| 30% (assumed) | 10 | 52 | 88 |
| 40% (assumed) | 3 | 198 | 336 |
| 40% (assumed) | 10 | 60 | 101 |

What the available tasks can decide. The detectable difference is the smallest true gain, in percentage points, found with 80% power by a superiority test; the power is that of the non-inferiority test (paired bootstrap, simulated).

| resolve rate | tasks | runs | detectable difference, alpha = 0.05 | alpha = 0.05/6 | power, margin 0.05, alpha 0.05 |
|---|---|---|---|---|---|
| 40% (pilot) | 45 (tier A) | 3 | 11.4 | 14.8 | 28% |
| 40% (pilot) | 45 (tier A) | 10 | 6.2 | 8.1 | 66% |
| 40% (pilot) | 103 (tiers A+B) | 3 | 7.5 | 9.8 | 52% |
| 40% (pilot) | 103 (tiers A+B) | 10 | 4.1 | 5.4 | 90% |
| 40% (pilot) | 300 (SWE-bench Lite) | 3 | 4.4 | 5.7 | 88% |
| 40% (pilot) | 300 (SWE-bench Lite) | 10 | 2.4 | 3.1 | 100% |
| 30% (assumed) | 45 (tier A) | 3 | 9.8 | 12.8 | 37% |
| 30% (assumed) | 45 (tier A) | 10 | 5.4 | 7.0 | 78% |
| 30% (assumed) | 103 (tiers A+B) | 3 | 6.5 | 8.4 | 62% |
| 30% (assumed) | 103 (tiers A+B) | 10 | 3.6 | 4.6 | 97% |
| 30% (assumed) | 300 (SWE-bench Lite) | 3 | 3.8 | 4.9 | 94% |
| 30% (assumed) | 300 (SWE-bench Lite) | 10 | 2.1 | 2.7 | 100% |
| 40% (assumed) | 45 (tier A) | 3 | 10.5 | 13.6 | 33% |
| 40% (assumed) | 45 (tier A) | 10 | 5.7 | 7.5 | 72% |
| 40% (assumed) | 103 (tiers A+B) | 3 | 6.9 | 9.0 | 61% |
| 40% (assumed) | 103 (tiers A+B) | 10 | 3.8 | 4.9 | 95% |
| 40% (assumed) | 300 (SWE-bench Lite) | 3 | 4.1 | 5.3 | 90% |
| 40% (assumed) | 300 (SWE-bench Lite) | 10 | 2.2 | 2.9 | 100% |
