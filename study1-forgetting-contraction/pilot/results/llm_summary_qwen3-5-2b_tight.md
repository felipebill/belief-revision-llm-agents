## LLM stage: qwen3.5:2b, tight budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 81.7 [74.2, 88.9] | 44.4 | 25350 |
| Random | 56.5 [47.5, 65.5] | 40.6 | 5851 |
| Drop oldest (C2) | 64.9 [54.8, 73.5] | 46.6 | 5727 |
| Supersession filter + drop oldest | 71.1 [63.4, 78.4] | 56.4 | 5785 |
| Time decay | 63.2 [53.7, 72.4] | 43.6 | 5809 |
| Forgetting, uniform (C4a) | 70.3 [60.8, 79.0] | 49.6 | 5442 |
| Forgetting, weighted (C4b) | 66.2 [56.7, 75.3] | 50.4 | 5469 |
| DBR: forgetting + contraction (C5) | 85.3 [73.7, 93.7] | 81.2 | 5320 |

Agreement between LLM correctness and the no-LLM proxy: 70.9% of questions.
