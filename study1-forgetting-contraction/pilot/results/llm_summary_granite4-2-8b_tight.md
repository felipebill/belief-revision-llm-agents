## LLM stage: granite4.2:8b, tight budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 83.8 [74.8, 91.3] | 44.4 | 25350 |
| Random | 53.4 [43.7, 62.7] | 40.6 | 5851 |
| Drop oldest (C2) | 61.9 [53.7, 69.4] | 46.6 | 5727 |
| Supersession filter + drop oldest | 65.1 [56.5, 73.3] | 56.4 | 5785 |
| Time decay | 56.8 [46.7, 66.8] | 43.6 | 5809 |
| Forgetting, uniform (C4a) | 72.5 [64.2, 80.6] | 49.6 | 5442 |
| Forgetting, weighted (C4b) | 65.7 [54.4, 75.7] | 50.4 | 5469 |
| DBR: forgetting + contraction (C5) | 86.1 [77.5, 93.2] | 81.2 | 5320 |

Agreement between LLM correctness and the no-LLM proxy: 72.3% of questions.
