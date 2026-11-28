| strategy | harness | model | k | n | task pass (95% CI) | bundle succ | retention | conflict | $/solved | tokens (med) | wall s (med) | parallelism | nudges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S0 | opencode | qwen3.8-27b-pi-vllm | 3 | 3 | 0.78 (0.45-0.94) | 0.33 | 1.00 |  | 0.017 | 334,631 | 865 | 1.00 | 0 |
| S1 | opencode | qwen3.8-27b-pi-vllm | 3 | 3 | 0.67 (0.35-0.88) | 0.33 | 0.86 |  | 0.014 | 264,363 | 384 | 1.00 | 0 |
| S2 | opencode | qwen3.8-27b-pi-vllm | 3 | 2 | 0.83 (0.44-0.97) | 0.50 | 1.00 | 0.17 | 0.076 | 1,477,539 | 988 | 1.99 | 0 |

S3 planning (planner runs; recall/precision of predicted vs gold files; clash found = the planner saw that tasks share a file):

| strategy | model | n | valid plan | JSON nudge needed | file recall | file precision | clash found | split plans (>1 group) | executed |
|---|---|---|---|---|---|---|---|---|---|
| S3@planonly | qwen3.8-27b-pi-vllm | 3 | 3/3 | 0 | 1.00 | 0.92 | 1.00 | 0 | 0 |

Token source (docs/metrics_tokens.md): proxy 11 runs
