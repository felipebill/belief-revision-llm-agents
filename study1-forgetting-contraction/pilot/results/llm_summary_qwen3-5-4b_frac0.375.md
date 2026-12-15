## LLM stage: qwen3.5:4b, frac0.375 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 98.2 [95.5, 100.0] | 44.4 | 25350 |
| Random | 78.4 [69.8, 85.6] | 42.1 | 8538 |
| Drop oldest (C2) | 82.1 [75.8, 87.3] | 58.6 | 8274 |
| Supersession filter + drop oldest | 84.1 [76.6, 90.3] | 69.2 | 8504 |
| Time decay | 80.5 [75.0, 85.6] | 57.9 | 8746 |
| Forgetting, uniform (C4a) | 85.8 [78.8, 91.8] | 49.6 | 7908 |
| Forgetting, weighted (C4b) | 91.3 [82.9, 98.3] | 51.1 | 8161 |
| DBR: forgetting + contraction (C5) | 95.8 [91.1, 99.4] | 87.2 | 6750 |

Agreement between LLM correctness and the no-LLM proxy: 66.2% of questions.
