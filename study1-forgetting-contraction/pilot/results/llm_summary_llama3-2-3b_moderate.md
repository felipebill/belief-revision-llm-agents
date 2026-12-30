## LLM stage: llama3.2:3b, moderate budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 87.6 [82.1, 92.3] | 44.4 | 25350 |
| Random | 78.0 [71.0, 84.7] | 44.4 | 11543 |
| Drop oldest (C2) | 86.3 [79.8, 92.2] | 56.4 | 11894 |
| Supersession filter + drop oldest | 84.2 [77.8, 90.3] | 72.9 | 11814 |
| Time decay | 81.5 [76.2, 87.1] | 58.6 | 11508 |
| Forgetting, uniform (C4a) | 76.8 [68.7, 84.1] | 44.4 | 10601 |
| Forgetting, weighted (C4b) | 77.1 [70.4, 84.2] | 44.4 | 10315 |
| DBR: forgetting + contraction (C5) | 85.2 [78.1, 91.7] | 86.5 | 7445 |

Agreement between LLM correctness and the no-LLM proxy: 60.9% of questions.
