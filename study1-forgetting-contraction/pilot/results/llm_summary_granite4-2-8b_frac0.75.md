## LLM stage: granite4.2:8b, frac0.75 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 83.8 [74.8, 91.3] | 44.4 | 25350 |
| Random | 72.5 [63.4, 80.4] | 39.8 | 16620 |
| Drop oldest (C2) | 74.1 [63.6, 83.6] | 55.6 | 16566 |
| Supersession filter + drop oldest | 86.6 [77.3, 94.0] | 66.9 | 17506 |
| Time decay | 82.9 [73.7, 90.9] | 52.6 | 16754 |
| Forgetting, uniform (C4a) | 87.8 [82.5, 92.9] | 44.4 | 11964 |
| Forgetting, weighted (C4b) | 87.8 [82.5, 92.9] | 44.4 | 11964 |
| DBR: forgetting + contraction (C5) | 90.4 [83.9, 95.9] | 86.5 | 7445 |

Agreement between LLM correctness and the no-LLM proxy: 59.0% of questions.
