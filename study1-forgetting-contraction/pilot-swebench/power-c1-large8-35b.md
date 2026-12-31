Pilot: 5 of 24 runs solved (20.8%); 3 of 8 tasks solved at least once.
95% interval of the resolve rate, bootstrap over tasks: 4.2% to 45.8%.
Within-task variance w = 0.083.

Assumed rates use w = rate * (1 - rate) * 0.5 (half of the variance between tasks by default). tau = 0.

Tasks needed for 80% power to show non-inferiority with margin 0.05 when the true difference is zero:

| resolve rate | runs per task and condition | alpha = 0.05 (single test) | alpha = 0.05/6 (first Holm step) |
|---|---|---|---|
| 21% (pilot) | 3 | 138 | 233 |
| 21% (pilot) | 10 | 42 | 70 |
| 5% (assumed) | 3 | 40 | 67 |
| 5% (assumed) | 10 | 12 | 20 |
| 10% (assumed) | 3 | 75 | 126 |
| 10% (assumed) | 10 | 23 | 38 |
| 20% (assumed) | 3 | 132 | 224 |
| 20% (assumed) | 10 | 40 | 68 |
| 30% (assumed) | 3 | 174 | 294 |
| 30% (assumed) | 10 | 52 | 88 |
| 50% (assumed) | 3 | 207 | 349 |
| 50% (assumed) | 10 | 62 | 105 |

What the available tasks can decide. The detectable difference is the smallest true gain, in percentage points, found with 80% power by a superiority test; the power is that of the non-inferiority test (paired bootstrap, simulated).

| resolve rate | tasks | runs | detectable difference, alpha = 0.05 | alpha = 0.05/6 | power, margin 0.05, alpha 0.05 |
|---|---|---|---|---|---|
| 21% (pilot) | 45 (tier A) | 3 | 8.7 | 11.4 | 43% |
| 21% (pilot) | 45 (tier A) | 10 | 4.8 | 6.2 | 80% |
| 21% (pilot) | 103 (tiers A+B) | 3 | 5.8 | 7.5 | 72% |
| 21% (pilot) | 103 (tiers A+B) | 10 | 3.2 | 4.1 | 99% |
| 21% (pilot) | 300 (SWE-bench Lite) | 3 | 3.4 | 4.4 | 98% |
| 21% (pilot) | 300 (SWE-bench Lite) | 10 | 1.9 | 2.4 | 100% |
| 5% (assumed) | 45 (tier A) | 3 | 4.7 | 6.1 | 84% |
| 5% (assumed) | 45 (tier A) | 10 | 2.6 | 3.3 | 99% |
| 5% (assumed) | 103 (tiers A+B) | 3 | 3.1 | 4.0 | 98% |
| 5% (assumed) | 103 (tiers A+B) | 10 | 1.7 | 2.2 | 100% |
| 5% (assumed) | 300 (SWE-bench Lite) | 3 | 1.8 | 2.4 | 100% |
| 5% (assumed) | 300 (SWE-bench Lite) | 10 | 1.0 | 1.3 | 100% |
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
| 50% (assumed) | 45 (tier A) | 3 | 10.7 | 13.9 | 33% |
| 50% (assumed) | 45 (tier A) | 10 | 5.9 | 7.6 | 70% |
| 50% (assumed) | 103 (tiers A+B) | 3 | 7.1 | 9.2 | 53% |
| 50% (assumed) | 103 (tiers A+B) | 10 | 3.9 | 5.0 | 92% |
| 50% (assumed) | 300 (SWE-bench Lite) | 3 | 4.1 | 5.4 | 92% |
| 50% (assumed) | 300 (SWE-bench Lite) | 10 | 2.3 | 3.0 | 100% |
