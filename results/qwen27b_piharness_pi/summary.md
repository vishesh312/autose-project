| strategy | harness | model | k | n | task pass (95% CI) | bundle succ | retention | conflict | $/solved | tokens (med) | wall s (med) | parallelism | nudges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S0 | pi | qwen3.8-27b-pi-vllm | 2 | 7 | 0.71 (0.45-0.88) | 0.57 | 1.00 |  | 0.013 | 104,879 | 392 | 1.00 | 0 |
| S1 | pi | qwen3.8-27b-pi-vllm | 2 | 7 | 0.79 (0.52-0.92) | 0.57 | 1.10 |  | 0.006 | 61,512 | 217 | 1.00 | 0 |
| S2 | pi | qwen3.8-27b-pi-vllm | 2 | 7 | 0.71 (0.45-0.88) | 0.43 | 1.00 | 0.43 | 0.013 | 251,170 | 436 | 1.42 | 0 |
| S3@planonly | pi | qwen3.8-27b-pi-vllm | 2 | 1 | 0.50 (0.09-0.91) | 0.00 | 1.00 | 0.00 | 0.021 | 200,616 | 199 | 1.63 | 0 |

S3 planning (planner runs; recall/precision of predicted vs gold files; clash found = the planner saw that tasks share a file):

| strategy | model | n | valid plan | JSON nudge needed | file recall | file precision | clash found | split plans (>1 group) | executed |
|---|---|---|---|---|---|---|---|---|---|
| S3@planonly | qwen3.8-27b-pi-vllm | 7 | 7/7 | 0 | 0.93 | 0.96 | 0.86 | 1 | 1 |

Token source (docs/metrics_tokens.md): proxy 28 runs
