| strategy | harness | model | k | n | task pass (95% CI) | bundle succ | retention | conflict | $/solved | tokens (med) | wall s (med) | parallelism | nudges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S0 | pi | qwen3.8-27b-pi-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 | 1.00 |  | 0.011 | 109,996 | 279 | 1.00 | 0 |
| S1 | pi | qwen3.8-27b-pi-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 | 1.00 |  | 0.004 | 56,930 | 144 | 1.00 | 0 |
| S2 | pi | qwen3.8-27b-pi-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 | 1.00 | 0.00 | 0.005 | 50,562 | 96 | 1.46 | 0 |
| S3@planonly | pi | qwen3.8-27b-pi-vllm | 2 | 1 | 0.50 (0.09-0.91) | 0.00 | 1.00 | 0.00 | 0.021 | 200,616 | 199 | 1.63 | 0 |

S3 planning (planner runs; recall/precision of predicted vs gold files; clash found = the planner saw that tasks share a file):

| strategy | model | n | valid plan | JSON nudge needed | file recall | file precision | clash found | split plans (>1 group) | executed |
|---|---|---|---|---|---|---|---|---|---|
| S3@planonly | qwen3.8-27b-pi-vllm | 2 | 2/2 | 0 | 0.75 | 1.00 | 0.50 | 1 | 1 |

Token source (docs/metrics_tokens.md): proxy 8 runs
