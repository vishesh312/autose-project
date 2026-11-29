| strategy | harness | model | k | n | task pass (95% CI) | bundle succ | retention | conflict | $/solved | tokens (med) | wall s (med) | parallelism | nudges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S3@assisted | opencode | qwen3.8-27b-pi-vllm | 2 | 5 | 0.60 (0.31-0.83) | 0.40 |  |  | 0.055 | 174,381 | 520 | 1.00 | 0 |
| S3@force | opencode | qwen3.8-27b-pi-vllm | 2 | 4 | 0.75 (0.41-0.93) | 0.50 |  |  | 0.032 | 464,694 | 699 | 1.00 | 0 |
| S3@lead | opencode | qwen3.8-27b-pi-vllm | 2 | 4 | 0.75 (0.41-0.93) | 0.50 |  |  | 0.007 | 101,468 | 135 | 1.00 | 0 |
| S3@split | opencode | qwen3.8-27b-pi-vllm | 2 | 4 | 0.75 (0.41-0.93) | 0.50 |  |  | 0.009 | 127,682 | 156 | 1.00 | 0 |
| S3@workflow | opencode | qwen3.8-27b-pi-vllm | 2 | 4 | 0.62 (0.31-0.86) | 0.25 |  | 0.00 | 0.062 | 588,998 | 752 | 1.14 | 0 |

S3 planning (planner runs; recall/precision of predicted vs gold files; clash found = the planner saw that tasks share a file):

| strategy | model | n | valid plan | JSON nudge needed | file recall | file precision | clash found | split plans (>1 group) | executed |
|---|---|---|---|---|---|---|---|---|---|
| S3@split | qwen3.8-27b-pi-vllm | 4 | 4/4 | 0 |  |  |  | 0 | 4 |
| S3@workflow | qwen3.8-27b-pi-vllm | 4 | 4/4 | 0 |  |  |  | 4 | 4 |

Token source (docs/metrics_tokens.md): proxy 21 runs
