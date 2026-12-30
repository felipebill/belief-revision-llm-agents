## LLM stage: granite4.2:8b, frac0.375 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 83.8 [74.8, 91.3] | 44.4 | 25350 |
| Random | 63.6 [52.0, 74.4] | 42.1 | 8538 |
| Drop oldest (C2) | 66.9 [57.7, 76.3] | 58.6 | 8274 |
| Supersession filter + drop oldest | 68.5 [56.9, 79.2] | 69.2 | 8504 |
| Time decay | 68.6 [57.4, 78.0] | 57.9 | 8746 |
| Forgetting, uniform (C4a) | 75.9 [67.9, 83.5] | 49.6 | 7908 |
| Forgetting, weighted (C4b) | 80.4 [70.9, 89.0] | 51.1 | 8161 |
| DBR: forgetting + contraction (C5) | 89.4 [81.8, 95.9] | 87.2 | 6750 |

Agreement between LLM correctness and the no-LLM proxy: 67.8% of questions.
