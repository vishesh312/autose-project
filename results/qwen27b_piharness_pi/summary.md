| strategy | harness | model | k | n | task pass (95% CI) | bundle succ | retention | conflict | $/solved | tokens (med) | wall s (med) | parallelism | nudges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S0 | pi | qwen3.8-27b-pi-vllm | 2 | 1 | 1.00 (0.34-1.00) | 1.00 | 1.00 |  | 0.002 | 30,007 | 91 | 1.00 | 0 |
| S1 | pi | qwen3.8-27b-pi-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 | 0.75 |  | 0.004 | 56,930 | 144 | 1.00 | 0 |
| S2 | pi | qwen3.8-27b-pi-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 | 0.75 | 0.00 | 0.005 | 50,562 | 96 | 1.46 | 0 |

S3 planning (planner runs; recall/precision of predicted vs gold files; clash found = the planner saw that tasks share a file):

| strategy | model | n | valid plan | JSON nudge needed | file recall | file precision | clash found | split plans (>1 group) | executed |
|---|---|---|---|---|---|---|---|---|---|
| S3@planonly | qwen3.8-27b-pi-vllm | 1 | 1/1 | 0 | 1.00 | 1.00 | 1.00 | 0 | 0 |

Token source (docs/metrics_tokens.md): proxy 6 runs
