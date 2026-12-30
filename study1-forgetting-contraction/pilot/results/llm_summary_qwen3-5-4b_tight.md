## LLM stage: qwen3.5:4b, tight budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 98.2 [95.5, 100.0] | 44.4 | 25350 |
| Random | 61.5 [53.1, 69.6] | 40.6 | 5851 |
| Drop oldest (C2) | 67.5 [59.9, 74.8] | 46.6 | 5727 |
| Supersession filter + drop oldest | 73.8 [65.0, 81.6] | 56.4 | 5785 |
| Time decay | 66.4 [58.3, 74.1] | 43.6 | 5809 |
| Forgetting, uniform (C4a) | 75.4 [68.1, 82.6] | 49.6 | 5442 |
| Forgetting, weighted (C4b) | 79.9 [70.6, 88.3] | 50.4 | 5469 |
| DBR: forgetting + contraction (C5) | 90.6 [84.7, 95.7] | 81.2 | 5320 |

Agreement between LLM correctness and the no-LLM proxy: 70.1% of questions.
