| strategy | harness | model | k | n | task pass (95% CI) | bundle succ | retention | conflict | $/solved | tokens (med) | wall s (med) | parallelism | nudges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S3@assisted | opencode | qwen3.8-27b-fp8-vllm | 2 | 1 | 0.50 (0.09-0.91) | 0.00 |  |  | 0.249 | 2,421,741 | 1640 | 1.00 | 0 |
| S3@force | opencode | qwen3.8-27b-fp8-vllm | 2 | 2 | 0.75 (0.30-0.95) | 0.50 |  |  | 0.273 | 3,143,829 | 3814 | 1.00 | 0 |
| S3@lead | opencode | qwen3.8-27b-fp8-vllm | 2 | 1 | 0.50 (0.09-0.91) | 0.00 |  |  | 0.523 | 5,109,773 | 2865 | 1.00 | 0 |
| S3@split | opencode | qwen3.8-27b-fp8-vllm | 2 | 1 | 0.50 (0.09-0.91) | 0.00 |  |  | 0.485 | 4,737,526 | 3078 | 1.00 | 0 |
| S3@workflow | opencode | qwen3.8-27b-fp8-vllm | 2 | 1 | 0.50 (0.09-0.91) | 0.00 |  | 0.00 | 1.230 | 12,042,206 | 5343 | 1.28 | 0 |

S3 planning (planner runs; recall/precision of predicted vs gold files; clash found = the planner saw that tasks share a file):

| strategy | model | n | valid plan | JSON nudge needed | file recall | file precision | clash found | split plans (>1 group) | executed |
|---|---|---|---|---|---|---|---|---|---|
| S3@split | qwen3.8-27b-fp8-vllm | 1 | 1/1 | 0 |  |  |  | 0 | 1 |
| S3@workflow | qwen3.8-27b-fp8-vllm | 1 | 1/1 | 0 |  |  |  | 1 | 1 |

Token source (docs/metrics_tokens.md): proxy 6 runs
