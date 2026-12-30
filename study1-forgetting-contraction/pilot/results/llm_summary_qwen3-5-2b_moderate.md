## LLM stage: qwen3.5:2b, moderate budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 81.7 [74.2, 88.9] | 44.4 | 25350 |
| Random | 72.7 [66.6, 79.1] | 44.4 | 11543 |
| Drop oldest (C2) | 82.1 [76.4, 87.6] | 56.4 | 11894 |
| Supersession filter + drop oldest | 85.9 [81.0, 90.6] | 72.9 | 11814 |
| Time decay | 83.4 [75.0, 90.3] | 58.6 | 11508 |
| Forgetting, uniform (C4a) | 77.9 [71.0, 84.8] | 44.4 | 10601 |
| Forgetting, weighted (C4b) | 75.4 [66.3, 84.3] | 44.4 | 10315 |
| DBR: forgetting + contraction (C5) | 93.8 [88.7, 98.1] | 86.5 | 7445 |

Agreement between LLM correctness and the no-LLM proxy: 62.8% of questions.
