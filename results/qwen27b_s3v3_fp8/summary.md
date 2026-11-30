| strategy | harness | model | k | n | task pass (95% CI) | bundle succ | retention | conflict | $/solved | tokens (med) | wall s (med) | parallelism | nudges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S3@assisted | opencode | qwen3.8-27b-fp8-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 |  |  | 0.176 | 2,204,276 | 1830 | 1.00 | 0 |
| S3@force | opencode | qwen3.8-27b-fp8-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 |  |  | 0.273 | 3,143,829 | 3814 | 1.00 | 0 |
| S3@lead | opencode | qwen3.8-27b-fp8-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 |  |  | 0.297 | 3,235,916 | 2322 | 1.00 | 0 |
| S3@split | opencode | qwen3.8-27b-fp8-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 |  |  | 0.360 | 4,641,422 | 3306 | 1.00 | 0 |
| S3@workflow | opencode | qwen3.8-27b-fp8-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 |  | 0.50 | 0.933 | 12,215,958 | 5861 | 1.25 | 0 |

S3 planning (planner runs; recall/precision of predicted vs gold files; clash found = the planner saw that tasks share a file):

| strategy | model | n | valid plan | JSON nudge needed | file recall | file precision | clash found | split plans (>1 group) | executed |
|---|---|---|---|---|---|---|---|---|---|
| S3@split | qwen3.8-27b-fp8-vllm | 2 | 2/2 | 0 |  |  |  | 0 | 2 |
| S3@workflow | qwen3.8-27b-fp8-vllm | 2 | 2/2 | 0 |  |  |  | 2 | 2 |

Token source (docs/metrics_tokens.md): proxy 10 runs
