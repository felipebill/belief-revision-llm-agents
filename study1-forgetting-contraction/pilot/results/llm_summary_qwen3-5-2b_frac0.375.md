## LLM stage: qwen3.5:2b, frac0.375 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 81.1 [73.3, 88.5] | 44.4 | 25350 |
| Random | 72.1 [61.7, 80.7] | 42.1 | 8538 |
| Drop oldest (C2) | 78.9 [74.1, 84.0] | 58.6 | 8274 |
| Supersession filter + drop oldest | 83.7 [77.9, 88.8] | 69.2 | 8504 |
| Time decay | 78.0 [73.0, 82.8] | 57.9 | 8746 |
| Forgetting, uniform (C4a) | 76.9 [70.3, 83.5] | 49.6 | 7908 |
| Forgetting, weighted (C4b) | 77.3 [69.0, 85.6] | 51.1 | 8161 |
| DBR: forgetting + contraction (C5) | 93.2 [86.0, 98.8] | 87.2 | 6750 |

Agreement between LLM correctness and the no-LLM proxy: 68.3% of questions.
