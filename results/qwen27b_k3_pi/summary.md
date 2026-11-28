| strategy | harness | model | k | n | task pass (95% CI) | bundle succ | retention | conflict | $/solved | tokens (med) | wall s (med) | parallelism | nudges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S0 | opencode | qwen3.8-27b-pi-vllm | 3 | 4 | 0.75 (0.47-0.91) | 0.25 | 1.00 |  | 0.018 | 346,542 | 741 | 1.00 | 0 |
| S1 | opencode | qwen3.8-27b-pi-vllm | 3 | 5 | 0.47 (0.25-0.70) | 0.20 | 0.62 |  | 0.059 | 264,363 | 384 | 1.00 | 0 |
| S2 | opencode | qwen3.8-27b-pi-vllm | 3 | 5 | 0.73 (0.48-0.89) | 0.40 | 0.98 | 0.53 | 0.033 | 967,193 | 832 | 1.75 | 0 |

S3 planning (planner runs; recall/precision of predicted vs gold files; clash found = the planner saw that tasks share a file):

| strategy | model | n | valid plan | JSON nudge needed | file recall | file precision | clash found | split plans (>1 group) | executed |
|---|---|---|---|---|---|---|---|---|---|
| S3@planonly | qwen3.8-27b-pi-vllm | 4 | 4/4 | 0 | 1.00 | 0.94 | 1.00 | 0 | 0 |

Token source (docs/metrics_tokens.md): proxy 18 runs
