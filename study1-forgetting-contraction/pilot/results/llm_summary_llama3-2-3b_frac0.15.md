## LLM stage: llama3.2:3b, frac0.15 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 87.8 [82.1, 92.6] | 44.4 | 25350 |
| Random | 48.9 [39.3, 58.3] | 34.6 | 3677 |
| Drop oldest (C2) | 47.6 [36.5, 58.7] | 31.6 | 3684 |
| Supersession filter + drop oldest | 46.9 [36.6, 57.4] | 34.6 | 3590 |
| Time decay | 43.0 [33.3, 53.4] | 31.6 | 3728 |
| Forgetting, uniform (C4a) | 44.6 [34.5, 54.4] | 35.3 | 3422 |
| Forgetting, weighted (C4b) | 47.0 [36.8, 57.4] | 38.3 | 3313 |
| DBR: forgetting + contraction (C5) | 55.3 [45.4, 63.9] | 48.9 | 3303 |

Agreement between LLM correctness and the no-LLM proxy: 73.7% of questions.
