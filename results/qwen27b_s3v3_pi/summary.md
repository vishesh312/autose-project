| strategy | harness | model | k | n | task pass (95% CI) | bundle succ | retention | conflict | $/solved | tokens (med) | wall s (med) | parallelism | nudges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S3@assisted | opencode | qwen3.8-27b-pi-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 |  |  | 0.137 | 1,366,042 | 670 | 1.00 | 0 |
| S3@force | opencode | qwen3.8-27b-pi-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 |  |  | 0.020 | 231,758 | 416 | 1.00 | 0 |
| S3@lead | opencode | qwen3.8-27b-pi-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 |  |  | 0.014 | 153,404 | 179 | 1.00 | 0 |
| S3@split | opencode | qwen3.8-27b-pi-vllm | 2 | 1 | 1.00 (0.34-1.00) | 1.00 |  |  | 0.004 | 78,072 | 117 | 1.00 | 0 |
| S3@workflow | opencode | qwen3.8-27b-pi-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 |  | 0.00 | 0.120 | 1,221,176 | 869 | 1.24 | 0 |

S3 planning (planner runs; recall/precision of predicted vs gold files; clash found = the planner saw that tasks share a file):

| strategy | model | n | valid plan | JSON nudge needed | file recall | file precision | clash found | split plans (>1 group) | executed |
|---|---|---|---|---|---|---|---|---|---|
| S3@split | qwen3.8-27b-pi-vllm | 1 | 1/1 | 0 |  |  |  | 0 | 1 |
| S3@workflow | qwen3.8-27b-pi-vllm | 2 | 2/2 | 0 |  |  |  | 2 | 2 |

Token source (docs/metrics_tokens.md): proxy 9 runs
