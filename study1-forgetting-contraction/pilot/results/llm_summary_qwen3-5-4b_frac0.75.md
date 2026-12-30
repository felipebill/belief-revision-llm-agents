## LLM stage: qwen3.5:4b, frac0.75 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 98.2 [95.5, 100.0] | 44.4 | 25350 |
| Random | 89.3 [83.2, 94.7] | 39.8 | 16620 |
| Drop oldest (C2) | 92.0 [85.2, 97.5] | 55.6 | 16566 |
| Supersession filter + drop oldest | 97.8 [95.2, 100.0] | 66.9 | 17506 |
| Time decay | 93.0 [88.3, 97.3] | 52.6 | 16754 |
| Forgetting, uniform (C4a) | 95.3 [91.9, 98.4] | 44.4 | 11964 |
| Forgetting, weighted (C4b) | 95.3 [91.9, 98.4] | 44.4 | 11964 |
| DBR: forgetting + contraction (C5) | 98.5 [96.5, 100.0] | 86.5 | 7445 |

Agreement between LLM correctness and the no-LLM proxy: 57.0% of questions.
