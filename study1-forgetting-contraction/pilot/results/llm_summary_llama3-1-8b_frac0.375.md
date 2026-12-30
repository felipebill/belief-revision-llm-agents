## LLM stage: llama3.1:8b, frac0.375 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 92.0 [88.5, 95.7] | 44.4 | 25350 |
| Random | 76.2 [65.8, 84.8] | 42.1 | 8538 |
| Drop oldest (C2) | 79.6 [74.3, 85.0] | 58.6 | 8274 |
| Supersession filter + drop oldest | 84.9 [79.7, 89.7] | 69.2 | 8504 |
| Time decay | 79.9 [74.3, 85.2] | 57.9 | 8746 |
| Forgetting, uniform (C4a) | 82.9 [76.1, 89.3] | 49.6 | 7908 |
| Forgetting, weighted (C4b) | 90.3 [84.2, 95.8] | 51.1 | 8161 |
| DBR: forgetting + contraction (C5) | 96.7 [93.7, 99.4] | 87.2 | 6750 |

Agreement between LLM correctness and the no-LLM proxy: 68.5% of questions.
