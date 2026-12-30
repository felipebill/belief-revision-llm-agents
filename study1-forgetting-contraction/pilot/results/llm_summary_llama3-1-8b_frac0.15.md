## LLM stage: llama3.1:8b, frac0.15 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 92.0 [88.5, 95.7] | 44.4 | 25350 |
| Random | 52.2 [42.3, 61.7] | 34.6 | 3677 |
| Drop oldest (C2) | 51.8 [42.2, 61.8] | 31.6 | 3684 |
| Supersession filter + drop oldest | 50.3 [41.1, 59.8] | 34.6 | 3590 |
| Time decay | 48.6 [38.8, 58.7] | 31.6 | 3728 |
| Forgetting, uniform (C4a) | 55.9 [44.7, 66.5] | 35.3 | 3422 |
| Forgetting, weighted (C4b) | 55.5 [44.7, 65.4] | 38.3 | 3313 |
| DBR: forgetting + contraction (C5) | 60.7 [50.6, 69.7] | 48.9 | 3303 |

Agreement between LLM correctness and the no-LLM proxy: 77.2% of questions.
