## LLM stage: llama3.1:8b, moderate budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 92.0 [88.5, 95.7] | 44.4 | 25350 |
| Random | 82.3 [76.6, 87.5] | 44.4 | 11543 |
| Drop oldest (C2) | 88.0 [83.2, 92.6] | 56.4 | 11894 |
| Supersession filter + drop oldest | 90.9 [86.5, 94.8] | 72.9 | 11814 |
| Time decay | 89.3 [83.9, 94.2] | 58.6 | 11508 |
| Forgetting, uniform (C4a) | 92.6 [87.3, 97.1] | 44.4 | 10601 |
| Forgetting, weighted (C4b) | 92.4 [87.0, 97.1] | 44.4 | 10315 |
| DBR: forgetting + contraction (C5) | 97.0 [94.1, 99.4] | 86.5 | 7445 |

Agreement between LLM correctness and the no-LLM proxy: 63.5% of questions.
