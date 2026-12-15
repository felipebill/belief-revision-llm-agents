## LLM stage: qwen3.5:2b, frac0.15 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 81.7 [74.2, 88.9] | 44.4 | 25350 |
| Random | 52.3 [41.4, 63.1] | 34.6 | 3677 |
| Drop oldest (C2) | 47.0 [34.9, 59.1] | 31.6 | 3684 |
| Supersession filter + drop oldest | 43.4 [32.4, 55.3] | 34.6 | 3590 |
| Time decay | 42.9 [31.9, 54.4] | 31.6 | 3728 |
| Forgetting, uniform (C4a) | 50.4 [37.1, 62.9] | 35.3 | 3422 |
| Forgetting, weighted (C4b) | 44.9 [31.8, 58.1] | 38.3 | 3313 |
| DBR: forgetting + contraction (C5) | 52.9 [40.1, 65.6] | 48.9 | 3303 |

Agreement between LLM correctness and the no-LLM proxy: 72.9% of questions.
