| strategy | harness | model | k | n | task pass (95% CI) | bundle succ | retention | conflict | $/solved | tokens (med) | wall s (med) | parallelism | nudges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S0 | opencode | qwen3.8-27b-pi-vllm | 3 | 2 | 0.83 (0.44-0.97) | 0.50 | 1.00 |  | 0.037 | 752,460 | 766 | 1.00 | 0 |
| S1 | opencode | qwen3.8-27b-pi-vllm | 3 | 2 | 0.67 (0.30-0.90) | 0.50 | 0.80 |  | 0.067 | 654,204 | 876 | 1.00 | 0 |
| S2 | opencode | qwen3.8-27b-pi-vllm | 3 | 1 | 1.00 (0.44-1.00) | 1.00 | 1.00 | 0.00 | 0.003 | 98,701 | 64 | 2.14 | 0 |

S3 planning (planner runs; recall/precision of predicted vs gold files; clash found = the planner saw that tasks share a file):

| strategy | model | n | valid plan | JSON nudge needed | file recall | file precision | clash found | split plans (>1 group) | executed |
|---|---|---|---|---|---|---|---|---|---|
| S3@planonly | qwen3.8-27b-pi-vllm | 2 | 2/2 | 0 | 1.00 | 0.88 | 1.00 | 0 | 0 |

Token source (docs/metrics_tokens.md): proxy 7 runs
