## LLM stage: llama3.2:3b, tight budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 87.6 [82.1, 92.3] | 44.4 | 25350 |
| Random | 53.3 [42.7, 63.1] | 40.6 | 5851 |
| Drop oldest (C2) | 62.2 [55.8, 68.6] | 46.6 | 5727 |
| Supersession filter + drop oldest | 68.4 [61.1, 75.4] | 56.4 | 5785 |
| Time decay | 56.1 [49.2, 63.5] | 43.6 | 5809 |
| Forgetting, uniform (C4a) | 67.8 [61.2, 74.2] | 49.6 | 5442 |
| Forgetting, weighted (C4b) | 57.2 [49.9, 64.8] | 50.4 | 5469 |
| DBR: forgetting + contraction (C5) | 79.8 [72.5, 87.0] | 81.2 | 5320 |

Agreement between LLM correctness and the no-LLM proxy: 68.4% of questions.
