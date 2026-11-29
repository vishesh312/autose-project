| strategy | harness | model | k | n | task pass (95% CI) | bundle succ | retention | conflict | $/solved | tokens (med) | wall s (med) | parallelism | nudges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S3@assisted | opencode | qwen3.8-27b-pi-vllm | 2 | 6 | 0.67 (0.39-0.86) | 0.50 |  |  | 0.101 | 574,934 | 800 | 1.00 | 0 |
| S3@force | opencode | qwen3.8-27b-pi-vllm | 2 | 6 | 0.67 (0.39-0.86) | 0.33 |  |  | 0.054 | 669,907 | 905 | 1.00 | 0 |
| S3@lead | opencode | qwen3.8-27b-pi-vllm | 2 | 6 | 0.75 (0.47-0.91) | 0.50 |  |  | 0.017 | 196,744 | 250 | 1.00 | 0 |
| S3@split | opencode | qwen3.8-27b-pi-vllm | 2 | 6 | 0.75 (0.47-0.91) | 0.50 |  |  | 0.021 | 247,303 | 233 | 1.00 | 0 |
| S3@workflow | opencode | qwen3.8-27b-pi-vllm | 2 | 5 | 0.50 (0.24-0.76) | 0.20 |  | 0.20 | 0.062 | 656,885 | 905 | 1.16 | 0 |

S3 planning (planner runs; recall/precision of predicted vs gold files; clash found = the planner saw that tasks share a file):

| strategy | model | n | valid plan | JSON nudge needed | file recall | file precision | clash found | split plans (>1 group) | executed |
|---|---|---|---|---|---|---|---|---|---|
| S3@split | qwen3.8-27b-pi-vllm | 6 | 6/6 | 0 |  |  |  | 0 | 6 |
| S3@workflow | qwen3.8-27b-pi-vllm | 5 | 5/5 | 0 |  |  |  | 5 | 5 |

Token source (docs/metrics_tokens.md): proxy 29 runs
