Pilot: 7 of 33 runs solved (21.2%); 5 of 11 tasks solved at least once.
95% interval of the resolve rate, bootstrap over tasks: 6.1% to 36.4%.
Within-task variance w = 0.152.

Assumed rates use w = rate * (1 - rate) * 0.5 (half of the variance between tasks by default). tau = 0.

Tasks needed for 80% power to show non-inferiority with margin 0.03 when the true difference is zero:

| resolve rate | runs per task and condition | alpha = 0.05 (single test) | alpha = 0.05/6 (first Holm step) |
|---|---|---|---|
| 21% (pilot) | 3 | 694 | 1175 |
| 21% (pilot) | 10 | 209 | 353 |
| 10% (assumed) | 3 | 207 | 349 |
| 10% (assumed) | 10 | 62 | 105 |
| 30% (assumed) | 3 | 481 | 815 |
| 30% (assumed) | 10 | 145 | 245 |

What the available tasks can decide. The detectable difference is the smallest true gain, in percentage points, found with 80% power by a superiority test; the power is that of the non-inferiority test (paired bootstrap, simulated).

| resolve rate | tasks | runs | detectable difference, alpha = 0.05 | alpha = 0.05/6 | power, margin 0.03, alpha 0.05 |
|---|---|---|---|---|---|
| 21% (pilot) | 45 (tier A) | 3 | 11.8 | 15.3 | 19% |
| 21% (pilot) | 45 (tier A) | 10 | 6.5 | 8.4 | 32% |
| 21% (pilot) | 103 (tiers A+B) | 3 | 7.8 | 10.1 | 24% |
| 21% (pilot) | 103 (tiers A+B) | 10 | 4.3 | 5.5 | 50% |
| 21% (pilot) | 300 (SWE-bench Lite) | 3 | 4.6 | 5.9 | 50% |
| 21% (pilot) | 300 (SWE-bench Lite) | 10 | 2.5 | 3.3 | 92% |
| 10% (assumed) | 45 (tier A) | 3 | 6.4 | 8.4 | 42% |
| 10% (assumed) | 45 (tier A) | 10 | 3.5 | 4.6 | 69% |
| 10% (assumed) | 103 (tiers A+B) | 3 | 4.2 | 5.5 | 58% |
| 10% (assumed) | 103 (tiers A+B) | 10 | 2.3 | 3.0 | 92% |
| 10% (assumed) | 300 (SWE-bench Lite) | 3 | 2.5 | 3.2 | 89% |
| 10% (assumed) | 300 (SWE-bench Lite) | 10 | 1.4 | 1.8 | 100% |
| 30% (assumed) | 45 (tier A) | 3 | 9.8 | 12.8 | 21% |
| 30% (assumed) | 45 (tier A) | 10 | 5.4 | 7.0 | 41% |
| 30% (assumed) | 103 (tiers A+B) | 3 | 6.5 | 8.4 | 33% |
| 30% (assumed) | 103 (tiers A+B) | 10 | 3.6 | 4.6 | 67% |
| 30% (assumed) | 300 (SWE-bench Lite) | 3 | 3.8 | 4.9 | 61% |
| 30% (assumed) | 300 (SWE-bench Lite) | 10 | 2.1 | 2.7 | 96% |
