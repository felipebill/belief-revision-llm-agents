## LLM stage: qwen3.5:4b, moderate budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 98.2 [95.5, 100.0] | 44.4 | 25350 |
| Random | 84.0 [77.3, 90.1] | 44.4 | 11543 |
| Drop oldest (C2) | 88.8 [83.8, 93.5] | 56.4 | 11894 |
| Supersession filter + drop oldest | 90.1 [85.5, 94.5] | 72.9 | 11814 |
| Time decay | 90.1 [85.9, 94.6] | 58.6 | 11508 |
| Forgetting, uniform (C4a) | 90.9 [85.5, 96.0] | 44.4 | 10601 |
| Forgetting, weighted (C4b) | 94.5 [90.7, 98.3] | 44.4 | 10315 |
| DBR: forgetting + contraction (C5) | 98.5 [96.5, 100.0] | 86.5 | 7445 |

Agreement between LLM correctness and the no-LLM proxy: 61.2% of questions.
