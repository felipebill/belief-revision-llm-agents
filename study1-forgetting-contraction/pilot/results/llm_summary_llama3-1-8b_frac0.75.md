## LLM stage: llama3.1:8b, frac0.75 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 92.0 [88.5, 95.7] | 44.4 | 25350 |
| Random | 80.1 [73.5, 86.7] | 39.8 | 16620 |
| Drop oldest (C2) | 90.1 [85.2, 94.3] | 55.6 | 16566 |
| Supersession filter + drop oldest | 96.1 [92.9, 98.6] | 66.9 | 17506 |
| Time decay | 88.3 [81.9, 93.0] | 52.6 | 16754 |
| Forgetting, uniform (C4a) | 95.9 [92.2, 98.7] | 44.4 | 11964 |
| Forgetting, weighted (C4b) | 95.9 [92.2, 98.7] | 44.4 | 11964 |
| DBR: forgetting + contraction (C5) | 97.0 [94.1, 99.4] | 86.5 | 7445 |

Agreement between LLM correctness and the no-LLM proxy: 59.8% of questions.
