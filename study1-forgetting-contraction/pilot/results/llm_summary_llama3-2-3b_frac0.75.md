## LLM stage: llama3.2:3b, frac0.75 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 87.8 [82.1, 92.6] | 44.4 | 25350 |
| Random | 76.2 [69.4, 83.3] | 39.8 | 16620 |
| Drop oldest (C2) | 81.9 [76.0, 87.1] | 55.6 | 16566 |
| Supersession filter + drop oldest | 92.0 [87.1, 96.5] | 66.9 | 17506 |
| Time decay | 81.2 [75.8, 86.0] | 52.6 | 16754 |
| Forgetting, uniform (C4a) | 82.5 [75.6, 88.6] | 44.4 | 11964 |
| Forgetting, weighted (C4b) | 82.8 [76.7, 88.3] | 44.4 | 11964 |
| DBR: forgetting + contraction (C5) | 85.3 [78.7, 91.7] | 86.5 | 7445 |

Agreement between LLM correctness and the no-LLM proxy: 55.9% of questions.
