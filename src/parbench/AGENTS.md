# AGENTS.md: src/parbench

Read the root `AGENTS.md` first. This file covers the code.

## Modules

| File | Role |
|---|---|
| `cli.py` | argparse entry point: `list-pools`, `bundles`, `build-toy`, `build-images`, `check-gold`, `run`, `report`, `probe`, `cleanup [--host-temp]`, `audit-web`, `audit-leak` |
| `config.py` | `Usage` (token accounting), `ModelSpec` (+ list-price cost), `ExperimentConfig`, `.env` loader |
| `dataset.py` | `Pool`, `Feature`, `Bundle`; loads the CooperBench layout (also used by the toy dataset); seeded k-subset sampling; `bundles_from_subset` (config `subset: core`, k>2 extends each curated pair from the same pool); gold conflict report |
| `sandbox.py` | `Container` over the `docker` CLI: exec with in-container timeout, `docker cp` for files (no argv size limits), history scrub, `diff_against`. `HostWorkspace` is the same interface on the host (temp clone of the repo from the pool image, or of a no-Docker host pool, which must contain `READY`; git isolated from your global config); used by `agy`, OpenCode and pi in host mode |
| `sandbox_policy.py`, `landlock.py` | opt-in agent sandbox (`sandbox: on`): Docker internal network + socat forwarder, Landlock (Linux host), seatbelt (Mac host); mode recorded in `run.sandbox`. See `docs/sandboxing.md` |
| `harnesses/base.py` | `Harness` interface, `ToolCall`, `ParsedRun`, question detection |
| `harnesses/cli_agents.py` | one adapter per CLI: config files + env, headless command, JSON parser |
| `agy_accounts.py` | Antigravity account profiles (one `HOME` each, with its own keychain), `pick` (first free, or round-robin with `PARBENCH_AGY_SPREAD=1`), `on_error` / mark-exhausted per quota pool (Gemini vs Claude/GPT), `any_free`, reset-time parsing; config in `configs/agy_accounts.yaml` |
| `agent_runner.py` | runs one agent: command, nudge loop, account switch, infra waits (`_sleep_wall`: wall clock, ends early once an agy account is free), timing, usage, tool-call logs, `record.json` |
| `prompts.py` | renders `prompts/*.md` (`string.Template`) |
| `strategies.py` | S0, S1, S2, S3, S4 and the `ID[@template][+extra]` spec syntax. S3 = file-planner + groups (`@oracle`, `@planonly`); S3 v3: `@lead`/`@assisted`/`@force` (one session with subagents, different prompts), `@split` (planner picks 1..k branches, `parse_groups`), `@workflow` (lead writes branches + contracts + instructions, `parse_contract_plan`; the merge agent sees the contracts). `_merge_stage` runs every configured merge mode; mode `agent` is `_agent_merge` |
| `merge.py` | per-agent branches, pairwise trial merges, merge modes naive/union/llm (the fully LLM-driven `agent` mode lives in `strategies._agent_merge`), overlap and patch statistics |
| `grader.py` | k-feature grading via the image's `runner.sh`; ported result parser and test-file filter |
| `runner.py` | experiment expansion, execution, grading, `run.json` metrics |
| `meter.py` | token meter: stdlib reverse proxy per run in front of OpenAI-compatible endpoints; per-request `meter.jsonl`, per-agent `usage_proxy` (docs/metrics_tokens.md) |
| `report.py` | `runs.csv` and `summary.md` (Wilson CIs, retention vs. S0) |

## Conventions

- **Usage normalisation.** `Usage.input` is *all* prompt tokens, cached ones included; `cached_input` is the cached subset. Harnesses report this differently (Claude, OpenCode and Pi exclude cache reads from `input`; Codex and Gemini include them), so each adapter converts. A new adapter must do the same.
- **Token meter.** `meter.py` is a reverse proxy the runner puts in front of every `openai_compat` model; reports use its counts (`token_source: proxy`). Definitions and per-harness mapping: `docs/metrics_tokens.md`. `Usage.output` includes reasoning.
- **Cumulative counters.** Set `usage_is_cumulative` or `cost_is_cumulative` on a harness whose JSON reports a session-level running total (Codex tokens, Claude cost) so resumed attempts aren't double counted.
- **Metrics sit in `runner.build_record`.** Add a metric there, expose it in `report.flatten`, and document it in `docs/research/Task4_Metrics.md` if it's new.
- **Strategy names are strings** (`S2+plan_first`, `S4@harness_native_worktrees`). A new strategy goes in `strategies.run_strategy`, and a prompt variant is a new file in `prompts/`.
- **Collect diffs with `Container.diff_against`**, which uses a throwaway git index, includes untracked files, and excludes each harness's `repo_artifacts` (e.g. `.claude/`, `.opencode/`).
- **Everything that crosses into a container goes through `put_file` / `put_path`** (`docker cp`). Don't `echo` patches into `bash -c`: large patches break on argv limits.
- **Host isolation.** In host mode `sandbox_policy.wrap_host` applies `hide_gold` (default on) and, with `sandbox: on`, network/write limits. Keep new host paths that hold answers (dataset, results, grading clones) inside `hidden_paths`.
- **Service errors vs agent outcomes.** `agent_runner._INFRA` (quota, capacity, server down, 5xx) triggers retry/backoff or an `agy` account switch and never spends a nudge; `_CONTEXT` (context overflow) is a valid outcome, recorded as `context_exceeded`.
- **Log everything raw.** Every prompt sent is saved as `attemptN.prompt.md`. `agents/<id>/attemptN.stdout.jsonl` and `.stderr.log` are the source of truth. When a parser is wrong, fix the parser and re-parse the logs; don't re-run the agent.

## Adding a harness

1. Subclass `Harness` in `harnesses/cli_agents.py`: set `name`, `providers`, `supports_subagents`, `repo_artifacts`, and implement `setup` (write config into the container, return env vars), `command` (a shell command run with cwd `/workspace/repo`, prompt read from a file) and `parse`.
2. Register it in `harnesses/__init__.py` and add its install step to `docker/install_harnesses.sh`.
3. Run `parbench probe --toy --harness <name> --model <id>`, read `results/_probes/.../attempt0.stdout.jsonl`, and correct field names against the real output. Then update the UNVERIFIED marks in `docs/harnesses.md`.
4. Check that subagent disabling actually works: with `subagents=False` the log must show zero subagent calls.

## Gotchas

- **Paths are per workspace.** Use `c.repo` (repo dir) and `c.work` (scratch dir) everywhere, never the constants `/workspace/repo` or `/parbench`; they differ in host mode. Prompt templates take `${repo}`. A harness is host-capable only if it sets `host_capable = True` and uses those attributes (OpenCode and agy do; Pi, Claude, Codex, Gemini CLI do not yet).
- Adapters for `agy` cannot disable subagents (no switch); the count is logged in `subagent_calls`.
- `merge.merge_mode` writes `.git/info/attributes` for the union driver and removes it afterwards. Keep that cleanup if you edit it.
- S2's merge order is the bundle order (seeded), so results depend on `seed`.
- The primary result of a merging run is the `final` tree if a strategy sets one, else the **last** mode in `merge.modes` (`runner.build_record`). Put `agent` last when it is the intended mode.
- Prompt templates are read from disk at render time, but code is loaded once: after changing a template's placeholders, restart running experiments or they render the new file with old arguments (`${notes}` once leaked this way).
- Tests mock `time.sleep`; any wait loop must be bounded by an iteration count, not only by wall-clock time, or the test suite hangs.
- `grader.grade` splits features across `grade_parallel` containers. With `grade_parallel > 1` on an old Docker Desktop VM with little RAM, typst or HF-datasets images may be killed; lower it.
- Containers are labelled `parbench=1`; `parbench cleanup` removes all of them.
