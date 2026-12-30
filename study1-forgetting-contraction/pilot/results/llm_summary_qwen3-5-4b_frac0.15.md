## LLM stage: qwen3.5:4b, frac0.15 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 98.2 [95.5, 100.0] | 44.4 | 25350 |
| Random | 52.6 [40.9, 63.6] | 34.6 | 3677 |
| Drop oldest (C2) | 52.8 [42.5, 63.2] | 31.6 | 3684 |
| Supersession filter + drop oldest | 52.2 [42.8, 61.7] | 34.6 | 3590 |
| Time decay | 48.1 [37.4, 59.2] | 31.6 | 3728 |
| Forgetting, uniform (C4a) | 57.0 [46.3, 67.3] | 35.3 | 3422 |
| Forgetting, weighted (C4b) | 57.3 [46.2, 67.0] | 38.3 | 3313 |
| DBR: forgetting + contraction (C5) | 61.6 [51.6, 70.4] | 48.9 | 3303 |

Agreement between LLM correctness and the no-LLM proxy: 74.2% of questions.
