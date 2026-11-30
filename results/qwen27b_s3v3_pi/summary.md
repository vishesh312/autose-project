| strategy | harness | model | k | n | task pass (95% CI) | bundle succ | retention | conflict | $/solved | tokens (med) | wall s (med) | parallelism | nudges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S3@assisted | opencode | qwen3.8-27b-pi-vllm | 2 | 7 | 0.71 (0.45-0.88) | 0.57 |  |  | 0.067 | 603,451 | 840 | 1.00 | 0 |
| S3@force | opencode | qwen3.8-27b-pi-vllm | 2 | 7 | 0.71 (0.45-0.88) | 0.43 |  |  | 0.073 | 694,956 | 960 | 1.00 | 0 |
| S3@lead | opencode | qwen3.8-27b-pi-vllm | 2 | 7 | 0.79 (0.52-0.92) | 0.57 |  |  | 0.026 | 251,886 | 298 | 1.00 | 0 |
| S3@split | opencode | qwen3.8-27b-pi-vllm | 2 | 7 | 0.79 (0.52-0.92) | 0.57 |  |  | 0.013 | 234,652 | 270 | 1.00 | 0 |
| S3@workflow | opencode | qwen3.8-27b-pi-vllm | 2 | 6 | 0.58 (0.32-0.81) | 0.33 |  | 0.17 | 0.069 | 716,371 | 908 | 1.14 | 0 |

S3 planning (planner runs; recall/precision of predicted vs gold files; clash found = the planner saw that tasks share a file):

| strategy | model | n | valid plan | JSON nudge needed | file recall | file precision | clash found | split plans (>1 group) | executed |
|---|---|---|---|---|---|---|---|---|---|
| S3@split | qwen3.8-27b-pi-vllm | 7 | 7/7 | 0 |  |  |  | 0 | 7 |
| S3@workflow | qwen3.8-27b-pi-vllm | 6 | 6/6 | 0 |  |  |  | 6 | 6 |

Token source (docs/metrics_tokens.md): proxy 34 runs
