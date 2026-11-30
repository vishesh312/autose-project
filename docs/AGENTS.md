# AGENTS.md: docs

Read the root `AGENTS.md` first.

## Index

| File | What | Status |
|---|---|---|
| `Phase1_Proposal.md` | the submitted proposal: problem, scope, metrics | fixed (submitted) |
| `research/Task2_Models_Harnesses.md` | teammate's model + harness + hardware shortlist | **guidance only**; some claims corrected in `serving_models.md` |
| `research/Task4_Metrics.md` | metric definitions, k values, repeats and statistics, what to log | guidance; `parbench` implements most of it |
| `research/Task5_Strategies.md` | prior work and the strategies S0 to S4 and prompt changes P0 to P3 | guidance; S3 (and S3 v3 variants) implemented, P2/P3 not |
| `cooperbench_guide.md` | how CooperBench's data and grader work, and how we use them for k>2 | verified by reading code at `63b9d44`, not by running it |
| `harnesses.md` | per-CLI install, headless command, JSON schema, resume, subagent switches, custom endpoints | each fact marked verified or UNVERIFIED |
| `findings.md` | live findings, measured timings and tokens, and sizing of the full benchmark | dated; update the tables when experiments finish |
| `core_subset_plan.md` | plan and readiness checklist for OpenCode on the CooperBench `core` subset, including running on another machine | updated as items are checked off |
| `agy_quota.md` | Antigravity (`agy`) quota, how to see it, and terms-of-service caveats for batch use | mostly from docs; the ToS reading is an inference, re-read the primary pages before relying on it |
| `agy_multi_account.md` | agy account cycling check on agy 1.5.20 (bugs fixed, login without a browser), Finch and agy auth in Linux containers | 2026-11-29; marks VERIFIED/UNVERIFIED |
| `readiness.md` | big-run readiness, decisions with rationale, user to-dos, known gaps, minimal review list | 2026-11-23 (historical; the final state is in the root AGENTS.md and the report) |
| `runbook_qwen_vllm.md` | GPU box: serve Qwen on vLLM, check endpoint, probe, trial, full run | 27B runs done (FP8 and pi-LoRA) |
| `metrics_tokens.md` | token definitions, per-harness mapping, token meter | verified with a proxy on Ollama and with agy logs |
| `sandboxing.md` | sandbox modes (Docker egress, Landlock, seatbelt, agy native), `hide_gold`, self-test | Mac verified; Linux UNVERIFIED |
| `hardware_nvidia_box.md` | GPU server: 3x RTX 5000 Ada (one used), vLLM 0.33.0 for the 27B runs, OpenCode 1.19.5 | the report's hardware facts come from here |
| `serving_models.md` | serving open models on a Mac, NVIDIA GPUs and SLURM; which engine speaks which API | checked against local Ollama only |

## Rules for editing docs

- Keep the **verified / UNVERIFIED** marks honest. When you confirm something with a live run, change the mark and say how (command, date).
- Use our vocabulary (task, pool, bundle) and say which CooperBench word it maps to when it matters.
- Put dates on anything that goes stale (prices, leaderboard numbers, model availability).
- Link to files with relative paths. If you move a doc, fix the links (`grep -rn "<old name>" .`).
- Don't paste secrets, tokens or long raw logs. Summarise and point to `results/...`.
- New research notes go in `docs/research/`; things that describe *our* code or setup go directly in `docs/`.
