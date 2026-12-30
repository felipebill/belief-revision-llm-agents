## LLM stage: qwen3.5:2b, frac0.75 budget, noise 0.0, 20 episodes

| Policy | Accuracy (%) [95% CI] | Proxy: answerable (%) | Mean prompt (chars) |
|---|---|---|---|
| Full history (C1) | 81.1 [73.3, 88.5] | 44.4 | 25350 |
| Random | 75.7 [68.0, 82.9] | 39.8 | 16620 |
| Drop oldest (C2) | 85.3 [78.8, 91.3] | 55.6 | 16566 |
| Supersession filter + drop oldest | 86.7 [80.8, 91.9] | 66.9 | 17506 |
| Time decay | 80.2 [72.4, 87.2] | 52.6 | 16754 |
| Forgetting, uniform (C4a) | 77.1 [68.5, 85.4] | 44.4 | 11964 |
| Forgetting, weighted (C4b) | 77.1 [68.5, 85.4] | 44.4 | 11964 |
| DBR: forgetting + contraction (C5) | 93.8 [88.7, 98.1] | 86.5 | 7445 |

Agreement between LLM correctness and the no-LLM proxy: 60.2% of questions.
