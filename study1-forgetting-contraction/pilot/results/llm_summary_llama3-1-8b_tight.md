## LLM stage: llama3.1:8b, tight budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 92.0 [88.5, 95.7] | 44.4 | 25350 |
| Random | 59.5 [50.4, 68.6] | 40.6 | 5851 |
| Drop oldest (C2) | 69.2 [63.4, 75.4] | 46.6 | 5727 |
| Supersession filter + drop oldest | 74.1 [67.7, 80.2] | 56.4 | 5785 |
| Time decay | 67.7 [59.9, 75.2] | 43.6 | 5809 |
| Forgetting, uniform (C4a) | 78.0 [71.8, 84.7] | 49.6 | 5442 |
| Forgetting, weighted (C4b) | 76.7 [68.3, 85.7] | 50.4 | 5469 |
| DBR: forgetting + contraction (C5) | 88.6 [82.9, 94.5] | 81.2 | 5320 |

Agreement between LLM correctness and the no-LLM proxy: 73.6% of questions.
