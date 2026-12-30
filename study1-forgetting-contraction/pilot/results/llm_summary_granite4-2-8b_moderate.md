## LLM stage: granite4.2:8b, moderate budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 83.8 [74.8, 91.3] | 44.4 | 25350 |
| Random | 65.3 [54.0, 75.0] | 44.4 | 11543 |
| Drop oldest (C2) | 73.1 [63.2, 82.7] | 56.4 | 11894 |
| Supersession filter + drop oldest | 80.0 [70.7, 88.7] | 72.9 | 11814 |
| Time decay | 70.5 [60.2, 79.4] | 58.6 | 11508 |
| Forgetting, uniform (C4a) | 84.9 [79.8, 90.0] | 44.4 | 10601 |
| Forgetting, weighted (C4b) | 83.8 [77.7, 89.6] | 44.4 | 10315 |
| DBR: forgetting + contraction (C5) | 90.4 [83.9, 95.9] | 86.5 | 7445 |

Agreement between LLM correctness and the no-LLM proxy: 62.9% of questions.
