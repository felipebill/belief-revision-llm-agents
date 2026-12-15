## LLM stage: llama3.2:3b, frac0.375 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 87.8 [82.1, 92.6] | 44.4 | 25350 |
| Random | 67.8 [60.5, 74.9] | 42.1 | 8538 |
| Drop oldest (C2) | 77.8 [73.5, 81.7] | 58.6 | 8274 |
| Supersession filter + drop oldest | 75.5 [69.9, 81.3] | 69.2 | 8504 |
| Time decay | 74.4 [67.9, 80.3] | 57.9 | 8746 |
| Forgetting, uniform (C4a) | 75.6 [69.1, 82.1] | 49.6 | 7908 |
| Forgetting, weighted (C4b) | 76.5 [69.8, 83.0] | 51.1 | 8161 |
| DBR: forgetting + contraction (C5) | 85.0 [78.4, 90.8] | 87.2 | 6750 |

Agreement between LLM correctness and the no-LLM proxy: 64.0% of questions.
