## LLM stage: granite4.2:8b, frac0.15 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 83.8 [74.8, 91.3] | 44.4 | 25350 |
| Random | 48.1 [39.6, 56.5] | 34.6 | 3677 |
| Drop oldest (C2) | 46.0 [36.8, 54.9] | 31.6 | 3684 |
| Supersession filter + drop oldest | 47.3 [39.1, 55.5] | 34.6 | 3590 |
| Time decay | 46.0 [37.0, 55.3] | 31.6 | 3728 |
| Forgetting, uniform (C4a) | 50.8 [41.5, 60.2] | 35.3 | 3422 |
| Forgetting, weighted (C4b) | 49.9 [39.4, 59.7] | 38.3 | 3313 |
| DBR: forgetting + contraction (C5) | 51.9 [42.2, 61.2] | 48.9 | 3303 |

Agreement between LLM correctness and the no-LLM proxy: 77.5% of questions.
