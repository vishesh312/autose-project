# Changes to make in `report/main.tex`

Checked on 2026-11-30 against `results/` at commit `ec828229`. Line numbers refer to `report/main.tex` at that commit.

Update: `main` moved to `27ca0156` during the review (last 7 `gemini_core` runs and a rebuild). Only L136 and L146 changed (see item 14 and the Gemini status line at the end); all other line numbers still match.

**The tables are fine.** A fresh run of `report/make_tables.py` on the current `results/` reproduces every `tab_*.tex`, `fig_tokens.tex` and all 265 macros in `stats.tex`. The only difference is the `\asof` timestamp. Every item below is in the hand-written prose, the captions or the references.

Each item gives where the text is, what is wrong (with the evidence), and the suggested change.

---

## A. False statements (must fix)

1. **L134, "the `core` subset is also the curated, Python-only part of CooperBench".**
   False. `external/CooperBench/dataset/subsets/core.json` has 10 pairs in 9 repositories, including go_chi (Go), react_hook_form (TypeScript) and typst (Rust).
   Change to: "our seven pools are the Python pools of the `core` subset, so one grader setup covers them".

2. **L134, grader check: "every task's hidden tests fail on the base code and pass with its gold patch ... (41 tasks in six pools ...)".**
   The 41 checked tasks (`results/_gold_checks/`) are in dspy 8563, go_chi 26, go_chi 27, click 2800, jinja 1559 and jinja 1621. Only 4 of our 7 study pools are covered. No gold check is recorded for tiktoken 0, llama_index 17244 or outlines 1655 (none in `results/`, and `docs/readiness.md` lists the same six pools for host mode). The numbers in the parentheses are right and all 41 checks pass; the problem is that "every task" reads as covering the study pools.
   Change to: either run `parbench check-gold` on those three pools and report it, or write: "Four of our seven pools are among them; no gold check is recorded for tiktoken 0, llama_index 17244 and outlines 1655."

3. **L44, CooperBench: "two agents solved about half as many pairs as one agent doing both".**
   Imprecise rather than false. The abstract (arXiv:2601.13295) gives the average: "on average 30% lower success rates when working together". The paper's introduction says GPT-5 and Claude Sonnet 4.5 agents reach "only 25% with two-agent cooperation ... around 50% lower than a 'Solo' baseline", so "about half" holds only for the strongest models.
   Change to: "about 30% lower success on average (about half for the strongest models, GPT-5 and Claude Sonnet 4.5)".

4. **L136, "80-minute budget" for the `agy` runs.**
   Not false as written, but a caveat is missing. L136 gives the budget of the cross-model runs, and that is right: `gemini_core`, `gemini_k3`, `gemini_k4` and `gptoss_core` all have `agent_timeout_s: 4800`. But the S3 v3 Gemini runs had 30 minutes (`results/s3v3_agy/experiment.json`: `agent_timeout_s: 1800`), and so did the mid-term `agy` runs (`results/core_agy/experiment.json`: 1800). The report states neither, so readers will assume 80 minutes.
   Change to: "80-minute budget (30 minutes for the S3 v3 and mid-term `agy` runs)". Add the S3 v3 note to the Table `tab:s3v3` caption.

5. **L239, "which makes @split the cheapest variant".**
   This holds only for pi-LoRA. Median tokens per run (`tab_s3v3`) show @assisted cheaper than @split with FP8 (2.2M vs 4.6M) and with Gemini (4.9M vs 5.5M). With FP8, @split is cheaper only than @workflow (12.2M; @lead 3.2M, @force 3.1M).
   Change to: "the cheapest variant with pi-LoRA".

6. **L270, "about 4.4K lines of Python".**
   `src/parbench/**/*.py` has 4,744 lines.
   Change to: "about 4.7K lines", ideally as a macro.

7. **L286, "more GPT-OSS runs (the model is listed as removed from Antigravity)".**
   The GPT-OSS runs in `gptoss_core` ran from 29 Nov 23:52 to 30 Nov 03:01 IST (the last one started at 02:55), after the 18 Nov removal date announced in `docs/agy_quota.md`. Their streams report the model `gpt-oss-120b-medium`, so it was still served. Removal is not why runs are missing.
   Change to: state what is missing without that reason, e.g. "GPT-OSS on outlines and llama_index and with S3, S3@oracle and S4@encourage".

## B. Claims the repository cannot back (confirm, or reword)

8. **L136, "vLLM 0.33.0 on one NVIDIA RTX 5000 Ada (32 GB)", "OpenCode 1.19.5", "`pi-coding-agent` 0.84.4".**
   - No `run.json` stores the GPU, the vLLM version or a harness version; the Qwen3.8-27B runs record only the host `pkgpu2`.
   - `docs/hardware_nvidia_box.md` gives the GPUs and OpenCode 1.19.5. Its model table lists vLLM 0.33.0 only for an INT4 27B build marked "not yet run". The FP8 and pi-LoRA servers are not listed there.
   - The Qwen2.5-7B runs recorded host `pkgpu`, not `pkgpu2`, so it is not shown that this is the same machine.
   - pi 0.84.4 is documented only for the dev Mac (`docs/harnesses.md`) and in a config comment (`qwen27b_piharness_pi.yaml`).
   - `docs/AGENTS.md` says "vLLM 0.33.0 for the 27B runs", but cites the same hardware doc. The run logs hold no version strings (pi's `"version":3` is its stream format).

   Change to: whoever ran `pkgpu2` runs `nvidia-smi`, `pip show vllm`, `opencode --version` and `pi --version` there, and adds FP8 and pi-LoRA rows to `docs/hardware_nvidia_box.md`. If that is not possible, drop the version numbers.

9. **L239, "it dropped part of f1's fix, and f1's hidden test `test_files_closed` failed (grading log)".**
   The grading logs are not in the repository (`grading/agent.json` points to a path on a teammate's Mac), but the repository still backs the test name:
   - f1's `tests.patch` adds exactly one test, `test_files_closed`;
   - the base code fails exactly 1 of f1's 68 tests (`results/_gold_checks/pallets_click_task__task2800/no_patch.json`); f1 passed 68/68 after the plain merge and 67/68 after the agent merge.

   "Part of f1's fix" is wrong. The merge agent's diff has no change to `shell_completion.py` at all: it dropped b1's whole change to that file (b1 changed nothing else apart from a test file) and b4's change to it too, and kept only b4's `core.py` changes.
   Change to: "it dropped f1's whole change to that file, and f1's only new hidden test, `test_files_closed`, failed as on the base code (it passed after the plain merge)".

10. **L44, subagent study: "−11.9 to +2.3 points for 1.4–3.3× the tokens".**
    Correct, no change needed. The abstract of arXiv:2610.10263 says "token usage reaching 1.41–3.31 times that of sequential execution", and its introduction says "the resolution effects range from an 11.9 percentage point decrease to a 2.3 point increase". Optionally write "1.41–3.31×".

11. **L44, Merge-Bench: "finds LLMs fix fewer than 60% of real merge conflicts".**
    The abstract says "the best models correctly resolve less than 60%".
    Change to: "even the best LLMs resolve fewer than 60% of real merge conflicts".

12. **L136 and L300, the pi adapter.**
    - The Hugging Face page exists, published by the harness-hub organization. Its card says: "A LoRA adapter for Qwen/Qwen3.8-27B, trained with reinforcement learning to work as the model behind the pi coding agent". It confirms thinking off.
    - The bibliography title "Qwen3.8-27B fine-tuned for the pi coding-agent harness" does not appear on the page, and no year is shown.

    Change to:
    - L136: "a LoRA adapter trained with reinforcement learning for the pi harness".
    - L300: use the page's own name ("harness-hub/Qwen3.8-27B-pi-adapted, a LoRA adapter for Qwen3.8-27B"), the URL and "accessed 30 Nov 2026" instead of a year.

13. **L134, "Qwen3.8-27B decodes slowly on one of them".**
    This is true, but no number backs it. From the meter logs, the median request produces 18 output tokens/s (pi-LoRA) and 19 output tokens/s (FP8), including prompt processing, with two runs sharing the GPU. Counting only the time after the first token, it is about 20 (pi-LoRA) and 22 (FP8) tokens/s.
    Change to: add that number as a macro.

14. **L146, "The `agy` experiments were still running at \asof".**
    Already fixed upstream. Commit `27ca0156` completes `gemini_core` (49/49 runs, all valid) and changes L146 to "finished on \asof" and L136 to "All planned Gemini runs are complete". One small wording point: \asof is the time of the rebuild (18:34), not when the runs finished.
    Change to (optional): "had all finished by \asof".

## C. Overstated conclusions

15. **One agent doing all tasks (S1) compared with isolated runs (S0).**
    The text overstates S1 in four places:
    - abstract L30: "stays close to isolated runs at k=4";
    - summary L152: "keeps pace with isolated runs";
    - discussion L243: "lost little correctness up to k=4";
    - conclusion L289: "stays near isolated runs up to k=4".

    What the data shows:
    - Pooled over the six Qwen cells, S1 passes 5 tasks that S0 fails and fails 14 that S0 passes (sign test p = 0.06; macros `\pairOneWin`, `\pairOneLoss`).
    - At k=3, S1 trails S0 by 4 of 21 tasks in both harnesses (13/21 vs 17/21).
    - What holds everywhere: S1 uses the fewest tokens of S0–S2 in every setup. With pi at k=3 it is nearly a tie (2.03M vs 2.05M).

    Change to:
    - Abstract: add "though not at k=3 (`\OcPiThreeOnePass` vs. `\OcPiThreeZeroPass`)".
    - Summary (ii): "one session costs less than isolated runs but passes somewhat fewer tasks (not significant at this sample size)".
    - Discussion: "used the fewest tokens of S0–S2 in every setup, at some cost in correctness (pooled: 14 tasks lost and 5 gained against S0, p = 0.06)".
    - Conclusion: "uses the fewest tokens of S0–S2 and passes slightly fewer tasks than isolated runs (not significant)".

16. **L224, "So the merge losses reported above for Qwen depend on the model".**
    Gemini and Qwen differ in model, harness (`agy` vs OpenCode) and machine, with one repeat each. At k=4, Gemini's S2 had more conflicting pairs than Qwen's (28/42 vs 22/42), but its LLM resolver lost 1 task against Qwen's 5. Naive merging lost about the same in both (11 vs 10), so the difference is in the resolver only.
    Change to: "Merge losses differ between the two setups (model and harness both differ): at k=4 Gemini's resolver lost 1 task against Qwen's 5, although Gemini had more conflicts (28 vs 22 of 42 pairs)."

17. **L224, Gemini S1 runs "for about a third of S0's tokens".**
    S1/S0 token ratios are 26% (k=2), 43% (k=3) and 32% (k=4).
    Change to: "for 26–43% of S0's tokens".

18. **L180, "The parallel workers are as good as isolated agents".**
    Own-tree passes are up to two tasks below S0 (pi, k=3: 15 vs 17).
    Change to: "about as good as isolated agents (within two tasks of S0 in every setup)".

## D. Missing caveats

19. **Wall times in the cross-model table (`tab:cross`) and the mid-term table (`tab:agy`) rest on few runs.**
    After dropping runs that slept or waited for quota, these runs remain per cell:
    - Gemini k=2: S0 3/7, S1 4/7, S2 2/7, S4 5/7.
    - GPT-OSS: S0 0/5 (shown as "--"), S1 3/5, S2 2/5, S4 3/5.
    - Mid-term GPT-OSS: S0 1/5, S1 1/4, S2 0/2.

    The `tab:cross` caption already says that runs which slept or waited for quota are left out of Wall, but not how few remain or what "--" means. The `tab:agy` caption says neither.
    Change to: add to both captions "Wall = median over the runs not excluded (often 2 to 5; -- = none left)". Better still, show that count in the table.

20. **L262, the audits paragraph.**
    It says only "no web use and no reads of the dataset or gold files". The network check of `audit-leak` (shell `curl`, `wget`, `pip`, `git clone`) also flags 44 of the 309 Qwen runs and 33 of the 128 new `agy` runs (31 of 121 before `27ca0156`). The sandbox was off, so these commands were not blocked.
    Most flags are false positives:
    - 90 of the 172 matches are `nc`: in the logged JSON, a newline before `c = ...` reads `\nc `, which matches `\bnc\s` in `_NET` (`src/parbench/report.py`);
    - many URL matches are strings in test code (e.g. `http://example.com/pic.png`).

    Without the `nc` artifact, 13 Qwen and 20 `agy` runs stay flagged; 5 Qwen and 14 `agy` runs ran `pip install`/`pip download` or similar.
    Change to: add one sentence saying this, e.g. "The network check flags 5 Qwen and 14 `agy` runs that ran `pip` or similar commands (not blocked, as the sandbox was off)". Optionally fix the `nc` pattern. The web and gold results are correct: 0 gold-access runs apart from the excluded mid-term run, and no web-tool calls.

21. **Threats to validity (L266): the base-model mismatch is missing.**
    `configs/models.yaml` notes that the pi-LoRA adapter was trained on the BF16 base and is applied here to the FP8 base.
    Change to: add this under *Internal*.

22. **L279, the demo command.**
    `configs/experiments/qwen27b_pi_click.yaml` runs S0/S1/S2 with the `+small_model` prompt extra, not the default prompt used for the main results. It also differs in budget: 30 minutes per agent (main runs: 80), 60 steps (main: 100) and 3 parallel runs (main: 2).
    Change to: say so in the sentence before the demo, or use a config that matches the main runs.

23. **Abstract, "GPT-OSS ($k{=}2$) runs on the same bundles".**
    GPT-OSS covers 5 of the 7 bundles.
    Change to: "GPT-OSS ($k{=}2$, five of the seven bundles)".

## E. Formatting and report rules

24. **L224, `$p{=}\gptP$` prints "p = 0.000".**
    The exact p is about 2.4×10⁻⁷.
    Change to: make the macro emit `{<}0.001` and write `$p\gptP$`.

25. **Hand-typed numbers.**
    `report/AGENTS.md` says never to type a number into `main.tex`. These are currently correct, but will not update with the data:
    - L134: "about 12 (pi-LoRA) to 30 (FP8) hours" (summed wall-clock: 11.5 h and 29.5 h);
    - L224: the Gemini scaling numbers (4/7, 3/7, 4/7; 22/28 vs 1/7 and 17/28; 4.3×, 171M vs 40M; 21 vs 23).

    Change to: macros in `make_tables.py`.

---

## Checked and correct (no change needed)

- All tables, the figure and the `stats.tex` macros reproduce from `results/`. An independent recount from the raw `run.json` files matched every Qwen cell, the merge losses, and the totals (309 valid runs, 0 invalid, 667 agent sessions, 378M tokens, 92% cached).
- Gemini status (at `27ca0156`): all 49 `gemini_core` runs (7 pools × S0, S1, S2, S3, S3@oracle, S4, S4@encourage) complete and valid; `gemini_k3` 28/28 and `gemini_k4` 21/21.
- Up to six `agy` accounts. GPT-OSS on the five pools that were ready (the first valid outlines and llama_index runs started at 02:00, after GPT-OSS began at 23:52).
- The count of runs excluded for sleep or quota waits (53).
- Gemini scaling numbers in L224 (only their wording is an issue, items 16–17).
- The 12-to-30-hours figure (only its form is an issue, item 25).
- 78 unit tests, all passing.
- pi has no step limit (`cli_agents.py`). Gold hiding with Landlock is recorded for all 315 Qwen runs.
- CooperBench structure: 30 pools, 199 tasks, 652 pairs; every pair shares a gold file; 499 pairs (77%) have conflicting gold patches.
- Bundle nesting: the k=3 bundle contains the pair, and the k=4 bundle contains the k=3 one.
- The excluded mid-term run had read the gold patch and was graded 2/2. FP8 S2 on tiktoken: both own trees failed.
- Claims backed by docs:
  - OpenCode under-reported S4 input by 16% (`docs/findings.md`);
  - OpenCode 1.19.5 system prompt byte-identical (`docs/findings.md`);
  - nested `sandbox-exec` fails (`docs/sandboxing.md`).
- References: titles and authors match arXiv for CooperBench, ParallACT, NP-Bench, the subagent study, CAID, Merge-Bench and SWE-smith (capitalisation aside). The NP-Bench claim (1/9 to 9/9 scenarios) is in its abstract.
- The ParallACT and CAID descriptions come from `docs/research/Task5_Strategies.md` and were not re-checked against the papers.
