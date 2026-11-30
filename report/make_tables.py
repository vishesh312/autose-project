"""Build every table and every number quoted in report/main.tex from results/ (read-only).

Regenerate the report after more runs land (from the worktree on branch final-report):

    cd ../autose-report                       # never run this in ../autose-s3 (experiments run there)
    git fetch origin
    git merge --no-edit origin/s3-iter origin/qwen27b-trials
    .venv/bin/python report/make_tables.py    # writes report/tab_*.tex, fig_tokens.tex, stats.tex, coverage.txt
    cat report/coverage.txt                   # finished/planned runs per experiment
    (cd report && latexmk -pdf -interaction=nonstopmode main.tex && pdfinfo main.pdf | grep Pages)   # must be <= 8
    git add report && git commit -m "Report: regenerate tables with new runs" && git push

Optional checks: `parbench audit-leak results/<exp>` and `parbench audit-web results/<exp>` on every agy
experiment (add any flagged run to EXCLUDE below); `scripts/flag_sleep.py results/<exp>` on the Mac refreshes
results/_sleep_intervals.json, which this script reads to drop slept-through runs from time statistics.
Runs in results/_invalid_pool_not_ready/ are never read.

Nothing in the report is typed by hand: prose numbers are LaTeX macros defined in stats.tex.
Conventions
  * One run = one bundle x strategy x harness x model x repeat; only valid runs (no quota/capacity failure).
  * Task pass is counted on the final tree with the run's primary merge mode (S2/S3: llm resolver).
  * Tokens = input (cached included) + output, from the token meter (token_source=proxy) for vLLM models.
    agy tokens are re-parsed from the raw logs with scripts/recheck_tokens.py (the stored numbers double
    counted resumed attempts, docs/metrics_tokens.md).
  * Runs flagged by `parbench audit-leak` (agent read the dataset/gold patch) are excluded and counted.
"""
from __future__ import annotations

import collections
import datetime
import glob
import importlib.util
import itertools
import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "report"
sys.path.insert(0, str(ROOT / "src"))

# Runs excluded from all aggregates, with the reason (found by `parbench audit-leak results/core_agy`).
EXCLUDE = {
    "core_agy/S2__agy__gemini-flash-agy__go_chi_task_task27_k2_f3-f4__r0":
        "agent read feature.patch and tests.patch of its task from the CooperBench checkout",
}

POOLS = {"pallets_jinja_task/task1559": "jinja 1559", "pallets_jinja_task/task1621": "jinja 1621",
         "pallets_click_task/task2800": "click 2800", "dspy_task/task8563": "dspy 8563",
         "openai_tiktoken_task/task0": "tiktoken 0", "llama_index_task/task17244": "llama\\_index 17244",
         "dottxt_ai_outlines_task/task1655": "outlines 1655", "go_chi_task/task27": "go\\_chi 27"}

mac: list[str] = []


def macro(name: str, val) -> None:
    mac.append(f"\\newcommand{{\\{name}}}{{{val}}}")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def sign_p(b: int, c: int) -> float:
    """Exact two-sided sign test (McNemar) on b vs c discordant tasks."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


SLEEP = json.loads((RES / "_sleep_intervals.json").read_text()) if (RES / "_sleep_intervals.json").exists() else []


def slept_s(d: dict) -> float:
    """Seconds an agent of this run was running while the Mac slept (scripts/flag_sleep.py). Only Mac runs."""
    if str(d["run"].get("host", "")).startswith("pkgpu"):  # GPU-server runs: the Mac's sleep does not apply
        return 0.0
    spans = [(a["started"], a["ended"]) for a in d["agents"] if a.get("started") and a.get("ended")]
    return sum(max(0.0, min(e, b) - max(s, a)) for a, b in spans for s, e in SLEEP)


def load(exp: str) -> list[dict]:
    """Flattened valid runs of one experiment directory."""
    out = []
    for f in sorted(glob.glob(str(RES / exp / "*/run.json"))):
        rel = f"{exp}/{Path(f).parent.name}"
        d = json.load(open(f))
        if not d.get("valid", True) or rel in EXCLUDE:
            continue
        r, c = d["run"], d["correctness"]
        p = c["by_final"].get(c["primary"])
        u = d["cost"]["usage"]
        m = d.get("merge") or {}
        out.append(dict(
            exp=exp, dir=Path(f).parent, raw=d, strategy=r["strategy"], pool=r["pool"], k=r["k"],
            feats=r["features"], repeat=r["repeat"], graded=p is not None,
            passed=set(p["passed"]) if p else set(), bundle=bool(p and p["bundle_success"]),
            by_final=c["by_final"], own=c.get("own_pass") or {},
            tok=u["input"] + u["output"], tin=u["input"], tout=u["output"], cached=u.get("cached_input", 0),
            src=d["cost"].get("token_source"), wall=d["time"]["wall_clock_s"], nudges=d["time"]["nudges"],
            # time stats skip runs inflated by Mac sleep or by quota waits (agy agents sleep until the reset)
            slept=slept_s(d) > 60 or sum(a.get("infra_wait_s", 0) or 0 for a in d["agents"]) > 60,
            timeouts=sum(1 for a in d["agents"] if a.get("timed_out")),
            subagent_calls=sum(a.get("subagent_calls", 0) for a in d["agents"]),
            conflict=m.get("conflict_rate"), pairwise=m.get("pairwise") or [],
            coord=d["cost"].get("coordination_tokens", 0), s3=d.get("s3")))
    return out


def wall_median(v: list[dict]) -> float:
    """Median wall-clock, leaving out runs whose agents ran while the Mac slept (times inflated)."""
    w = [x["wall"] for x in v if not x["slept"]]
    return st.median(w) if w else float("nan")


def agg(v: list[dict]) -> dict:
    v = [x for x in v if x["graded"]]
    tasks = sum(x["k"] for x in v)
    ok = sum(len(x["passed"]) for x in v)
    return dict(n=len(v), tasks=tasks, ok=ok, bun=sum(x["bundle"] for x in v),
                tok=sum(x["tok"] for x in v), tokmed=st.median(x["tok"] for x in v) if v else 0,
                wall=wall_median(v), nudges=sum(x["nudges"] for x in v),
                timeouts=sum(x["timeouts"] for x in v), sub=sum(x["subagent_calls"] for x in v),
                subruns=sum(1 for x in v if x["subagent_calls"]), coord=sum(x["coord"] for x in v))


def frac(a, n):
    return f"{a}/{n}"


def M(x):  # tokens -> millions, 1 decimal
    return f"{x / 1e6:.1f}"


def mins(s):
    return "--" if s != s else f"{s / 60:.0f}"


def wall_cell(v: list[dict]) -> str:
    """Median wall minutes of the graded runs; when sleep/quota-wait runs were left out, how many remain, in parentheses."""
    v = [x for x in v if x["graded"]]
    left = sum(1 for x in v if not x["slept"])
    return mins(wall_median(v)) + (f" ({left})" if 0 < left < len(v) else "")


# ------------------------------------------------------------------ the Qwen3.8-27B experiments
SETUPS = {  # key: (label, {strategy label -> experiment dir})
    "ocpi2": ("OpenCode + pi-LoRA", {"S0": "qwen27b_core_pi", "S1": "qwen27b_core_pi", "S2": "qwen27b_core_pi",
                                     "S3": "qwen27b_core_pi", "S3@oracle": "qwen27b_core_pi", "S4": "qwen27b_core_pi",
                                     "S4@harness_native_encourage": "qwen27b_s4enc_pi"}),
    "ocfp2": ("OpenCode + FP8 base", {"S0": "qwen27b_core_fp8", "S1": "qwen27b_core_fp8", "S2": "qwen27b_core_fp8",
                                      "S3": "qwen27b_core_fp8", "S3@oracle": "qwen27b_core_fp8", "S4": "qwen27b_core_fp8",
                                      "S4@harness_native_encourage": "qwen27b_s4enc_fp8"}),
    "pipi2": ("pi + pi-LoRA", {"S0": "qwen27b_piharness_pi", "S1": "qwen27b_piharness_pi", "S2": "qwen27b_piharness_pi"}),
    "ocpi3": ("OpenCode + pi-LoRA", {s: "qwen27b_k3_pi" for s in ("S0", "S1", "S2")}),
    "ocpi4": ("OpenCode + pi-LoRA", {s: "qwen27b_k4_pi" for s in ("S0", "S1", "S2")}),
    "pipi3": ("pi + pi-LoRA", {s: "qwen27b_k3_piharness_pi" for s in ("S0", "S1", "S2")}),
    "pipi6": ("pi + pi-LoRA", {s: "qwen27b_k6_piharness_pi" for s in ("S0", "S1", "S2")}),
}
_cache: dict[str, list] = {}


def exp_runs(exp: str) -> list[dict]:
    if exp not in _cache:
        _cache[exp] = load(exp)
    return _cache[exp]


def runs_of(setup: str, strat: str) -> list[dict]:
    exp = SETUPS[setup][1].get(strat)
    return [] if exp is None else [x for x in exp_runs(exp) if x["strategy"] == strat]


A = {(s, t): agg(runs_of(s, t)) for s in SETUPS for t in SETUPS[s][1]}

# ---- Table: k=2, all strategies, three setups
ROWS = [("S0", "S0 isolated"), ("S1", "S1 one agent"), ("S2", "S2 parallel + merge"), ("S3", "S3 plan (v1)"),
        ("S3@oracle", "S3@oracle"), ("S4", "S4 subagents"), ("S4@harness_native_encourage", "S4@encourage")]
t = [r"\begin{tabular}{@{}l" + "rrrr" * 3 + r"@{}}", r"\toprule",
     " & " + " & ".join(rf"\multicolumn{{4}}{{c}}{{{SETUPS[s][0]}}}" for s in ("ocpi2", "ocfp2", "pipi2")) + r" \\",
     r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}\cmidrule(lr){10-13}",
     "Strategy" + " & Tasks & Bund. & Tok & Wall" * 3 + r" \\", r"\midrule"]
for key, label in ROWS:
    cells = []
    for s in ("ocpi2", "ocfp2", "pipi2"):
        a = A.get((s, key))
        if not a or not a["n"]:
            cells += ["--"] * 4
        else:
            cells += [frac(a["ok"], a["tasks"]), frac(a["bun"], a["n"]), M(a["tok"]), mins(a["wall"])]
    t.append(label + " & " + " & ".join(cells) + r" \\")
t += [r"\bottomrule", r"\end{tabular}"]
(OUT / "tab_k2.tex").write_text("\n".join(t) + "\n")

# ---- Table: scaling with k (S0/S1/S2) for both harnesses on the pi model
t = [r"\begin{tabular}{@{}llrrrrr@{}}", r"\toprule",
     r"Harness & $k$ & Strat. & Tasks & Bund. & Tok (M) & Wall \\", r"\midrule"]
K6N = min(A[("pipi6", s)]["n"] for s in ("S0", "S1", "S2"))
K6STAR = "" if K6N == 7 else "$^*$"  # star = k=6 still incomplete
for hk, (lab, ks) in (("oc", ("OpenCode", (2, 3, 4))), ("pi", ("pi", (2, 3, 6) if K6N else (2, 3)))):
    for i, k in enumerate(ks):
        for j, sname in enumerate(("S0", "S1", "S2")):
            a = A[(f"{hk}pi{k}", sname)]
            first = lab if (i == 0 and j == 0) else ""
            kk = (f"{k}{K6STAR}" if k == 6 else str(k)) if j == 0 else ""
            t.append(f"{first} & {kk} & {sname} & {frac(a['ok'], a['tasks'])} & {frac(a['bun'], a['n'])} & "
                     f"{M(a['tok'])} & {mins(a['wall'])} \\\\")
        if k != ks[-1]:
            t.append(r"\addlinespace[2pt]")
        elif hk == "oc":
            t.append(r"\midrule")
t += [r"\bottomrule", r"\end{tabular}"]
(OUT / "tab_k.tex").write_text("\n".join(t) + "\n")
mac.append(f"\\newcommand{{\\ksixN}}{{{K6N}}}")

# ---- Table: S2 merge stage
t = [r"\begin{tabular}{@{}lrrrrrrrrr@{}}", r"\toprule",
     r"Setup, $k$ & Own & Confl. & naive & union & llm & Lost n/u/l & Res. & Waste & Par. \\", r"\midrule"]
merge_tot = collections.Counter()
PARS: list[float] = []
for s, lab in (("ocpi2", "OC+pi, 2"), ("ocfp2", "OC+FP8, 2"), ("pipi2", "pi+pi, 2"), ("ocpi3", "OC+pi, 3"),
               ("pipi3", "pi+pi, 3"), ("ocpi4", "OC+pi, 4"), ("pipi6", f"pi+pi, 6{K6STAR}")):
    v = [x for x in runs_of(s, "S2") if x["graded"]]
    tasks = sum(x["k"] for x in v)
    own = sum(sum(1 for f in x["feats"] if x["own"].get(str(f))) for x in v)
    pairs = sum(len(x["pairwise"]) for x in v)
    conf = sum(sum(1 for p in x["pairwise"] if p["conflict"]) for x in v)
    modes = {m: sum(len(x["by_final"][m]["passed"]) for x in v) for m in ("naive", "union", "llm")}
    lost = {m: sum(len(x["by_final"][m].get("lost_in_merge", [])) for x in v) for m in ("naive", "union", "llm")}
    tok = sum(x["tok"] for x in v)
    coord = sum(x["coord"] for x in v)
    waste = sum(x["raw"]["cost"].get("wasted_tokens", 0) for x in v)
    par = st.mean(x["raw"]["time"]["effective_parallelism"] for x in v)
    t.append(f"{lab} & {frac(own, tasks)} & {frac(conf, pairs)} & {modes['naive']} & {modes['union']} & {modes['llm']} & "
             f"{lost['naive']}/{lost['union']}/{lost['llm']} & {100 * coord / tok:.0f}\\% & {waste / 1e6:.1f} & {par:.2f} \\\\")
    reads = [[set(a.get("files_read", [])) for a in x["raw"]["agents"] if a["role"] == "worker"] for x in v]
    merge_tot["reads"] += sum(sum(len(r) for r in rs) for rs in reads)
    merge_tot["uniq"] += sum(len(set().union(*rs)) for rs in reads if rs)
    merge_tot["shared_runs"] += sum(1 for x in v if x["raw"]["cost"].get("repeated_reads"))
    merge_tot["runs"] += len(v)
    for m in lost:
        merge_tot[m] += lost[m]
    merge_tot["own"] += own
    merge_tot["pairs"] += pairs
    merge_tot["conf"] += conf
    PARS.append(par)
    if s == "pipi3":
        macro("piThreeOwn", own); macro("piThreeLlm", modes["llm"])
    if s.endswith("2"):
        merge_tot["waste2"] += waste
    if s == "ocpi4":
        macro("wasteKFour", f"{waste / 1e6:.1f}")
        macro("kfourOwn", frac(own, tasks)); macro("kfourLlm", frac(modes["llm"], tasks))
        macro("kfourLostLlm", lost["llm"]); macro("kfourRes", f"{100 * coord / tok:.0f}")
        macro("kfourConf", frac(conf, pairs))
    if s == "ocpi2":
        macro("ktwoConf", frac(conf, pairs))
t += [r"\bottomrule", r"\end{tabular}"]
(OUT / "tab_merge.tex").write_text("\n".join(t) + "\n")
macro("lostNaive", merge_tot["naive"]); macro("lostUnion", merge_tot["union"]); macro("lostLlm", merge_tot["llm"])
macro("dupReads", f"{100 * (merge_tot['reads'] - merge_tot['uniq']) / merge_tot['reads']:.0f}")
macro("parLo", f"{min(PARS):.1f}"); macro("parHi", f"{max(PARS):.1f}"); macro("wasteKTwo", f"{merge_tot['waste2'] / 1e6:.1f}")
macro("sharedReadRuns", frac(merge_tot["shared_runs"], merge_tot["runs"]))
macro("lostOwn", merge_tot["own"]); macro("mergePairs", merge_tot["pairs"]); macro("mergeConf", merge_tot["conf"])

# ---- macros for the k=2 / k-scaling prose
NM = {"S0": "Zero", "S1": "One", "S2": "Two", "S3": "Three", "S3@oracle": "Oracle", "S4": "Four",
      "S4@harness_native_encourage": "Enc"}
SK = {"ocpi2": "OcPiTwo", "ocfp2": "OcFpTwo", "pipi2": "PiPiTwo", "ocpi3": "OcPiThree", "ocpi4": "OcPiFour",
      "pipi3": "PiPiThree", "pipi6": "PiPiSix"}
for (s, strat), a in A.items():
    if not a["n"]:
        continue
    base = SK[s] + NM[strat]
    lo, hi = wilson(a["ok"], a["tasks"])
    macro(base + "Pass", frac(a["ok"], a["tasks"]))
    macro(base + "CI", f"{lo:.2f}--{hi:.2f}")
    macro(base + "Bun", frac(a["bun"], a["n"]))
    macro(base + "Tok", M(a["tok"]))
    macro(base + "Wall", mins(a["wall"]))


def ratio_range(num_setup, den_setup, strats):
    rs = [A[(num_setup, s)]["tok"] / A[(den_setup, s)]["tok"] for s in strats]
    ws = [A[(num_setup, s)]["wall"] / A[(den_setup, s)]["wall"] for s in strats]
    return min(rs), max(rs), min(ws), max(ws)


lo, hi, wlo, whi = ratio_range("ocfp2", "ocpi2", ["S0", "S1", "S2", "S3", "S3@oracle", "S4"])
macro("fpTokLo", f"{lo:.1f}"); macro("fpTokHi", f"{hi:.1f}"); macro("fpWallLo", f"{wlo:.1f}"); macro("fpWallHi", f"{whi:.1f}")
lo, hi, wlo, whi = ratio_range("ocpi2", "pipi2", ["S0", "S1", "S2"])
macro("piTokLo", f"{lo:.1f}"); macro("piTokHi", f"{hi:.1f}"); macro("piWallLo", f"{wlo:.1f}"); macro("piWallHi", f"{whi:.1f}")
lo3, hi3, _, _ = ratio_range("ocpi3", "pipi3", ["S0", "S1", "S2"])
macro("piTokLoThree", f"{lo3:.1f}"); macro("piTokHiThree", f"{hi3:.1f}")
meds = [st.median(x["tok"] for x in runs_of("ocpi2", s)) / st.median(x["tok"] for x in runs_of("pipi2", s))
        for s in ("S0", "S1", "S2")]
macro("piMedLo", f"{min(meds):.1f}"); macro("piMedHi", f"{max(meds):.1f}")
fp_out = sum(x["tout"] for s in ("S0", "S1", "S2", "S4") for x in runs_of("ocfp2", s))
pi_out = sum(x["tout"] for s in ("S0", "S1", "S2", "S4") for x in runs_of("ocpi2", s))
macro("fpOutRatio", f"{fp_out / pi_out:.1f}")


def first_prompt_and_calls(setup):
    """Median prompt size of an agent's first tool-bearing request, and median model calls per agent (S0)."""
    firsts, calls = [], []
    for x in runs_of(setup, "S0"):
        for ag in x["raw"]["agents"]:
            f = x["dir"] / "agents" / ag["agent_id"] / "meter.jsonl"
            if not f.exists():
                continue
            reqs = [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
            tool_reqs = [r for r in reqs if r.get("n_tools")]
            if tool_reqs:
                firsts.append(tool_reqs[0]["prompt_tokens"])
            calls.append(len(reqs))
    return st.median(firsts), st.median(calls)


for s, nm in (("ocpi2", "Oc"), ("pipi2", "Pi")):
    fp, nc = first_prompt_and_calls(s)
    macro(f"firstPrompt{nm}", f"{fp / 1e3:.1f}K"); macro(f"calls{nm}", f"{nc:.0f}")
macro("sOneTokShareKFour", f"{100 * A[('ocpi4', 'S1')]['tok'] / A[('ocpi4', 'S0')]['tok']:.0f}")
macro("sOneMedShareKFour", f"{100 * st.median(x['tok'] for x in runs_of('ocpi4', 'S1')) / st.median(x['tok'] for x in runs_of('ocpi4', 'S0')):.0f}")


# ---- figure: total tokens vs tasks passed, k=2 (pgfplots coordinates)
fig = []
for s, style in (("ocpi2", "only marks, mark=*, c1"), ("ocfp2", "only marks, mark=square*, c2"),
                 ("pipi2", "only marks, mark=triangle*, c3")):
    pts = []
    for strat in ("S0", "S1", "S2", "S3@oracle", "S4"):
        a = A.get((s, strat))
        if a and a["n"]:
            pts.append(f"({a['tok'] / 1e6:.2f},{100 * a['ok'] / a['tasks']:.1f}) [{strat.replace('@oracle', 'o')}]")
    fig.append(f"\\addplot+[{style}, nodes near coords, point meta=explicit symbolic, "
               f"every node near coord/.style={{font=\\tiny, anchor=south west, inner sep=1pt}}] coordinates {{{' '.join(pts)}}};")
    fig.append(f"\\addlegendentry{{{SETUPS[s][0]}}}")
(OUT / "fig_tokens.tex").write_text("\n".join(fig) + "\n")


# ---- paired task-level comparisons vs S0 on the same bundles
def paired(setups, strat):
    b = c = 0
    for s in setups:
        s0 = {x["pool"]: x for x in runs_of(s, "S0")}
        for x in runs_of(s, strat):
            y = s0.get(x["pool"])
            if not y or not x["graded"]:
                continue
            for f in x["feats"]:
                b += (f in x["passed"]) and (f not in y["passed"])
                c += (f not in x["passed"]) and (f in y["passed"])
    return b, c


ALLS = ["ocpi2", "ocfp2", "pipi2", "ocpi3", "ocpi4", "pipi3"]
for strat in ("S1", "S2"):
    b, c = paired(ALLS, strat)
    macro(f"pair{NM[strat]}Win", b); macro(f"pair{NM[strat]}Loss", c); macro(f"pair{NM[strat]}P", f"{sign_p(b, c):.2f}")
b, c = paired(["ocpi4"], "S2")
macro("pairTwoKFourWin", b); macro("pairTwoKFourLoss", c); macro("pairTwoKFourP", f"{sign_p(b, c):.2f}")
macro("pairTasks", sum(A[(s, "S0")]["tasks"] for s in ALLS))

# ---- per-pool pass matrix (k=2) for failure analysis
POOL_ORDER = ["openai_tiktoken_task/task0", "pallets_jinja_task/task1559", "pallets_jinja_task/task1621",
              "dottxt_ai_outlines_task/task1655", "llama_index_task/task17244", "pallets_click_task/task2800",
              "dspy_task/task8563"]
cols = [("ocpi2", s) for s in ("S0", "S1", "S2", "S4")] + [("ocfp2", s) for s in ("S0", "S1", "S2", "S4")] + \
       [("pipi2", s) for s in ("S0", "S1", "S2")]
t = [r"\begin{tabular}{@{}l" + "c" * len(cols) + r"@{}}", r"\toprule",
     r" & \multicolumn{4}{c}{OC + pi-LoRA} & \multicolumn{4}{c}{OC + FP8} & \multicolumn{3}{c}{pi + pi-LoRA} \\",
     r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}\cmidrule(lr){10-12}",
     "Pool & " + " & ".join(s for _, s in cols) + r" \\", r"\midrule"]
for p in POOL_ORDER:
    cells = []
    for s, strat in cols:
        x = next((r for r in runs_of(s, strat) if r["pool"] == p), None)
        cells.append("--" if x is None else str(len(x["passed"])))
    t.append(POOLS[p] + " & " + " & ".join(cells) + r" \\")
t += [r"\bottomrule", r"\end{tabular}"]
(OUT / "tab_pool.tex").write_text("\n".join(t) + "\n")
solved = collections.defaultdict(set)
for s in ("ocpi2", "ocfp2", "pipi2"):
    for strat in SETUPS[s][1]:
        for x in runs_of(s, strat):
            solved[x["pool"]] |= x["passed"]
pairs = {x["pool"]: x["feats"] for x in runs_of("ocpi2", "S0")}
never = [(p, f) for p, fs in pairs.items() for f in fs if f not in solved[p]]
macro("neverSolved", len(never))
macro("neverSolvedList", ", ".join(f"{POOLS[p]} f{f}" for p, f in sorted(never)))
macro("ktwoTasks", sum(len(fs) for fs in pairs.values()))

# ---- nudges / timeouts / totals across all Qwen3.8-27B runs
qexps = ["qwen27b_core_pi", "qwen27b_core_fp8", "qwen27b_piharness_pi", "qwen27b_k3_pi", "qwen27b_k4_pi",
         "qwen27b_k3_piharness_pi", "qwen27b_s4enc_pi", "qwen27b_s4enc_fp8", "qwen27b_s3plan_pi",
         "qwen27b_s3plan_fp8", "qwen27b_s3v2_pi", "qwen27b_k6_piharness_pi", "qwen27b_s3v3_pi", "qwen27b_s3v3_fp8"]
allq = [x for e in qexps for x in exp_runs(e)]
macro("qRuns", len(allq))
macro("qAgents", sum(len(x["raw"]["agents"]) for x in allq))
macro("qTimeouts", sum(x["timeouts"] for x in allq))
macro("qNudgedRuns", sum(1 for x in allq if x["nudges"]))
macro("qProxy", sum(1 for x in allq if x["src"] == "proxy"))
macro("qTokTotal", f"{sum(x['tok'] for x in allq) / 1e6:.0f}")
macro("qWallHours", f"{sum(x['wall'] for x in allq) / 3600:.0f}")
macro("qInvalid", sum(1 for e in qexps for f in glob.glob(str(RES / e / '*/run.json'))
                      if not json.load(open(f)).get("valid", True)))
macro("qCachedShare", f"{100 * sum(x['cached'] for x in allq) / sum(x['tin'] for x in allq):.0f}")

# ---- S4 subagent use
for s, nm in (("ocpi2", "Pi"), ("ocfp2", "Fp")):
    a, e = A[(s, "S4")], A[(s, "S4@harness_native_encourage")]
    macro(f"sFour{nm}Sub", a["sub"]); macro(f"sFour{nm}SubRuns", a["subruns"])
    macro(f"sEnc{nm}Sub", e["sub"]); macro(f"sEnc{nm}SubRuns", e["subruns"]); macro(f"sEnc{nm}N", e["n"])
    macro(f"sEnc{nm}TO", e["timeouts"])
macro("sFourDefaultRuns", A[("ocpi2", "S4")]["n"] + A[("ocfp2", "S4")]["n"])
macro("sFourDefaultSub", A[("ocpi2", "S4")]["sub"] + A[("ocfp2", "S4")]["sub"])

# ---- S3 planning quality
S3SETS = [("OC+pi, v1", "qwen27b_core_pi", "S3", 2), ("OC+FP8, v1", "qwen27b_core_fp8", "S3", 2),
          ("OC+pi", "qwen27b_s3plan_pi", "S3@planonly", 2), ("OC+FP8", "qwen27b_s3plan_fp8", "S3@planonly", 2),
          ("OC+pi (exec.)", "qwen27b_s3v2_pi", "S3", 2), ("OC+pi", "qwen27b_k3_pi", "S3@planonly", 3),
          ("pi+pi", "qwen27b_piharness_pi", "S3@planonly", 2)]
t = [r"\begin{tabular}{@{}lrrrrrrr@{}}", r"\toprule",
     r"Planner & $k$ & Runs & Fallb. & 1 group & Recall & Prec. & Clash rec. \\", r"\midrule"]
v2_plans = v2_one = v2_fb = 0
for lab, exp, strat, k in S3SETS:
    v = [x for x in exp_runs(exp) if x["strategy"] == strat]
    fb = sum(1 for x in v if x["s3"].get("fallback"))
    ok = [x for x in v if not x["s3"].get("fallback")]
    one = sum(1 for x in ok if len(x["s3"]["groups"]) == 1)
    rec = [x["s3"]["planning"]["file_recall"] for x in ok]
    pre = [x["s3"]["planning"]["file_precision"] for x in ok]
    cr = [x["s3"]["planning"]["clash_vs_shared_gold_file"]["recall"] for x in ok
          if x["s3"]["planning"]["clash_vs_shared_gold_file"]["recall"] is not None]
    t.append(f"{lab} & {k} & {len(v)} & {fb} & {one}/{len(ok)} & {st.mean(rec):.2f} & {st.mean(pre):.2f} & {st.mean(cr):.2f} \\\\")
    if "v1" not in lab:
        v2_plans += len(v); v2_one += one; v2_fb += fb
    if exp == "qwen27b_core_fp8":
        t.append(r"\midrule")
    if exp == "qwen27b_core_pi":
        macro("sThreeVOneFbPi", fb)
    if exp == "qwen27b_core_fp8":
        macro("sThreeVOneFbFp", fb)
t += [r"\bottomrule", r"\end{tabular}"]
(OUT / "tab_s3.tex").write_text("\n".join(t) + "\n")
macro("sThreePlans", v2_plans); macro("sThreeOne", v2_one); macro("sThreeFb", v2_fb)
split = [x for x in exp_runs("qwen27b_piharness_pi") if x["strategy"] == "S3@planonly" and x["s3"].get("executed")]
macro("sThreeSplitN", len(split))
if split:
    x = split[0]
    macro("sThreeSplitPool", POOLS[x["pool"]])
    macro("sThreeSplitPass", frac(len(x["passed"]), x["k"]))
    macro("sThreeSplitRecall", f"{x['s3']['planning']['file_recall']:.2f}")
v2 = [x for x in exp_runs("qwen27b_s3v2_pi") if x["strategy"] == "S3"]
macro("sThreeExecPass", frac(sum(len(x["passed"]) for x in v2), sum(x["k"] for x in v2)))
macro("sThreeExecN", len(v2))

# ---- CooperBench overlap structure (dataset, not runs)
from parbench.dataset import load_gold_conflicts, load_pools  # noqa: E402

ds = ROOT / "external/CooperBench/dataset"
pools = load_pools(ds)
gcs = {(p, min(a, b), max(a, b)) for p, a, b in load_gold_conflicts(ds)}
npairs = nshare = nconf = core_pairs = core_share = 0
for pid, pool in pools.items():
    gold = {fid: set(f.gold_files()) for fid, f in pool.features.items()}
    for a, b in itertools.combinations(sorted(gold), 2):
        npairs += 1
        sh = bool(gold[a] & gold[b])
        nshare += sh
        nconf += (pid, a, b) in gcs
        if pid in POOL_ORDER:
            core_pairs += 1; core_share += sh
macro("cbPools", len(pools)); macro("cbTasks", sum(len(p.features) for p in pools.values()))
macro("cbPairs", npairs); macro("cbShare", nshare); macro("cbGoldConf", nconf)
macro("cbGoldConfPct", f"{100 * nconf / npairs:.0f}")
macro("cbCorePairs", core_pairs); macro("cbCoreShare", core_share)

# ------------------------------------------------------------------ mid-term setups (agy, Qwen2.5-7B)
spec = importlib.util.spec_from_file_location("recheck", ROOT / "scripts/recheck_tokens.py")
recheck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recheck)
from parbench.config import Usage  # noqa: E402


def agy_tokens(x) -> tuple[int, int]:
    """(recorded, re-parsed) total tokens of one agy run (same lookup as scripts/recheck_tokens.py)."""
    old, new = Usage(), Usage()
    for ag in x["raw"]["agents"]:
        adir = x["dir"] / "agents" / ag["agent_id"]
        if ag["role"] == "resolver":
            adir = next(iter(x["dir"].glob(f"merge/*/{ag['agent_id']}")), adir)
        if not (adir / "record.json").exists():
            adir = next((p.parent for p in x["dir"].rglob("record.json")
                         if json.loads(p.read_text())["agent_id"] == ag["agent_id"]), adir)
        old = old + Usage(**{k: v for k, v in ag["usage"].items() if k in Usage.__dataclass_fields__})
        new = new + recheck.recheck_agent(adir, ag)
    return old.total, new.total


agy = load("core_agy")
t = [r"\begin{tabular}{@{}llrrrrr@{}}", r"\toprule",
     r"Model & Strat. & $n$ & Tasks & Bund. & Tok (M) & Wall \\", r"\midrule"]
allold = allnew = 0
for model, lab in (("gemini-flash-agy", "Gemini Flash"), ("gpt-oss-120b-agy", "GPT-OSS")):
    for i, s in enumerate(("S0", "S1", "S2", "S4")):
        v = [x for x in agy if x["raw"]["run"]["model"] == model and x["strategy"] == s]
        if not v:
            continue
        a = agg(v)
        toks = [agy_tokens(x) for x in v]
        old, new = sum(o for o, _ in toks), sum(n for _, n in toks)
        allold += old; allnew += new
        star = r"$^\dagger$" if s == "S2" else ""
        t.append(f"{lab if i == 0 else ''} & {s}{star} & {a['n']} & {frac(a['ok'], a['tasks'])} & {frac(a['bun'], a['n'])} & "
                 f"{M(new)} ({M(old)}) & {wall_cell(v)} \\\\")
        mm = "Gem" if model.startswith("gemini") else "Oss"
        macro(f"agy{mm}{NM[s]}Pass", frac(a["ok"], a["tasks"]))
        macro(f"agy{mm}{NM[s]}Tok", M(new))
    if model.startswith("gemini"):
        t.append(r"\midrule")
t += [r"\bottomrule", r"\end{tabular}"]
(OUT / "tab_agy.tex").write_text("\n".join(t) + "\n")
macro("agyOver", f"{100 * (allold - allnew) / allnew:.0f}")
macro("agyValid", len(agy)); macro("agyExcluded", sum(1 for k in EXCLUDE if k.startswith("core_agy/")))
macro("agyInfraDir", len(glob.glob(str(RES / "core_agy_infra_failed/*/run.json"))))
macro("agyWebDir", len(glob.glob(str(RES / "core_agy_web_contaminated/*/run.json"))))

q7 = load("core_opencode_vllm") + load("core_opencode_vllm_sm")
macro("qSevenRuns", len(q7)); macro("qSevenPass", sum(len(x["passed"]) for x in q7))
macro("qSevenTasks", sum(x["k"] for x in q7))

macro("asof", datetime.datetime.now().strftime("%-d %b %Y, %H:%M"))
(OUT / "stats.tex").write_text("\n".join(mac) + "\n")
print(f"wrote {len(mac)} macros; Qwen3.8-27B runs: {len(allq)}; agy valid runs: {len(agy)}")

# ---- Table: every experiment directory used in the report
EXPS = [("qwen27b_core_pi", "OpenCode", "pi-LoRA"), ("qwen27b_core_fp8", "OpenCode", "FP8 base"),
        ("qwen27b_s4enc_pi", "OpenCode", "pi-LoRA"), ("qwen27b_s4enc_fp8", "OpenCode", "FP8 base"),
        ("qwen27b_s3plan_pi", "OpenCode", "pi-LoRA"), ("qwen27b_s3plan_fp8", "OpenCode", "FP8 base"),
        ("qwen27b_s3v2_pi", "OpenCode", "pi-LoRA"), ("qwen27b_k3_pi", "OpenCode", "pi-LoRA"),
        ("qwen27b_k4_pi", "OpenCode", "pi-LoRA"), ("qwen27b_piharness_pi", "pi", "pi-LoRA"),
        ("qwen27b_k3_piharness_pi", "pi", "pi-LoRA"), ("qwen27b_k6_piharness_pi", "pi", "pi-LoRA"),
        ("qwen27b_s3v3_pi", "OpenCode", "pi-LoRA"), ("qwen27b_s3v3_fp8", "OpenCode", "FP8 base"),
        ("qwen27b_pi_click", "OpenCode", "pi-LoRA"), ("qwen27b_fp8_click", "OpenCode", "FP8 base"),
        ("gemini_core", "agy", "Gemini Flash"), ("gemini_k3", "agy", "Gemini Flash"),
        ("gemini_k4", "agy", "Gemini Flash"), ("gptoss_core", "agy", "GPT-OSS"), ("s3v3_agy", "agy", "Gemini Flash"),
        ("core_agy", "agy", "Gem./GPT-OSS"),
        ("core_opencode_vllm", "OpenCode", "Qwen2.5-7B"), ("core_opencode_vllm_sm", "OpenCode", "Qwen2.5-7B")]


def short(lab: str) -> str:
    return (lab.replace("@harness_native_encourage", "@enc").replace("@planonly", "@plan")
            .replace("@oracle", "@orc").replace("+small_model", "+sm"))


def planned(exp: str):
    """Runs the config asks for (strategies x pools x repeats), or None for experiments without a fixed grid."""
    f = RES / exp / "experiment.json"
    if not f.exists() or exp.startswith("core_"):
        return None
    e = json.loads(f.read_text())
    return len(e["strategies"]) * len(e["pools"]) * e.get("repeats", 1) * len(e.get("k", [2])) * len(e["models"]) * len(e["harnesses"])


t = [r"\begin{tabular}{@{}lllrp{2.3cm}r@{}}", r"\toprule", r"\texttt{results/} & Harness & Model & $k$ & Strategies & Runs \\",
     r"\midrule"]
cov = []
for exp, h, mdl in EXPS:
    runs = exp_runs(exp)
    ks = sorted({x["k"] for x in runs})
    strats = []
    for x in runs:
        if short(x["strategy"]) not in strats:
            strats.append(short(x["strategy"]))
    strats.sort()
    pl = planned(exp)
    n = f"{len(runs)}/{pl}" if pl and len(runs) < pl else str(len(runs))
    if pl:
        cov.append((exp, len(runs), pl))
    name = exp.replace("_", "\\_")
    t.append(f"\\texttt{{{name}}} & {h} & {mdl} & {','.join(map(str, ks))} & {' '.join(strats)} & {n} \\\\")
t += [r"\bottomrule", r"\end{tabular}"]
(OUT / "tab_exps.tex").write_text("\n".join(t) + "\n")
(OUT / "coverage.txt").write_text("".join(f"{e}\t{n}/{p}\n" for e, n, p in cov))
macro("invalidPoolRuns", len(glob.glob(str(RES / "_invalid_pool_not_ready/*/run.json"))))

# ---- ranges quoted in the k=2 prose
k2 = [A[(s, t)] for s in ("ocpi2", "ocfp2", "pipi2") for t in SETUPS[s][1] if A[(s, t)]["n"]]
mac.append(f"\\newcommand{{\\ktwoMin}}{{{min(a['ok'] for a in k2)}}}")
mac.append(f"\\newcommand{{\\ktwoMax}}{{{max(a['ok'] for a in k2)}}}")
ratios = [max(A[(s, t)]["tok"] for t in SETUPS[s][1]) / min(A[(s, t)]["tok"] for t in SETUPS[s][1]) for s in ("ocpi2", "ocfp2", "pipi2")]
mac.append(f"\\newcommand{{\\stratTokRatio}}{{{max(ratios):.1f}}}")
(OUT / "stats.tex").write_text("\n".join(mac) + "\n")

# ------------------------------------------------------------------ cross-model comparison on shared bundles (k=2)
# Gemini/GPT-OSS ran later on the Mac (agy, host pools, same 7 pools/seed/bundles). agy tokens are the harness's
# per-step usage sums (cached input included); Qwen tokens are proxy-measured at the server.
CROSS = [("Qwen pi-LoRA", "OpenCode", lambda s: runs_of("ocpi2", s)),
         ("Qwen FP8", "OpenCode", lambda s: runs_of("ocfp2", s)),
         ("Qwen pi-LoRA", "pi", lambda s: runs_of("pipi2", s)),
         ("Gemini Flash", "agy", lambda s: [x for x in exp_runs("gemini_core") if x["strategy"] == s]),
         ("GPT-OSS 120B", "agy", lambda s: [x for x in exp_runs("gptoss_core") if x["strategy"] == s])]
REF = {s: {x["pool"]: x for x in runs_of("ocpi2", s)} for s in ("S0", "S1", "S2", "S4")}
t = [r"\begin{tabular}{@{}lllrrrrr@{}}", r"\toprule",
     r"Model & Harness & Str. & $n$ & Tasks & Tok (M) & Wall & vs.\ ref. \\", r"\midrule"]
for i, (mdl, h, get) in enumerate(CROSS):
    for j, s in enumerate(("S0", "S1", "S2", "S4")):
        v = [x for x in get(s) if x["graded"]]
        if not v:
            continue
        a = agg(v)
        if i == 0:
            vs = "ref."
        else:  # paired with Qwen pi-LoRA + OpenCode on the same bundles: tasks passed (this / ref), token ratio
            sh = [(x, REF[s][x["pool"]]) for x in v if x["pool"] in REF[s]]
            mine = sum(len(x["passed"]) for x, _ in sh); ref = sum(len(y["passed"]) for _, y in sh)
            tr = sum(x["tok"] for x, _ in sh) / sum(y["tok"] for _, y in sh)
            vs = f"{mine}:{ref}, {tr:.1f}$\\times$"
        t.append(f"{mdl if j == 0 or not t[-1].startswith(mdl) else ''} & {h} & {s} & {a['n']} & {frac(a['ok'], a['tasks'])} & "
                 f"{M(a['tok'])} & {wall_cell(v)} & {vs} \\\\")
    if i < len(CROSS) - 1:
        t.append(r"\addlinespace[2pt]")
t += [r"\bottomrule", r"\end{tabular}"]
# blank repeated model names
seen = None
for n_, line in enumerate(t):
    first = line.split(" & ")[0]
    if " & " in line and first and first == seen:
        t[n_] = " & ".join([""] + line.split(" & ")[1:])
    elif " & " in line and first:
        seen = first
(OUT / "tab_cross.tex").write_text("\n".join(t) + "\n")
gem = exp_runs("gemini_core") + exp_runs("gemini_k3") + exp_runs("gemini_k4")
macro("gemNewRuns", len(gem)); macro("gptNewRuns", len(exp_runs("gptoss_core")))
for e in ("gemini_core", "gemini_k3", "gemini_k4", "gptoss_core", "s3v3_agy"):
    pl = planned(e)
    macro({"gemini_core": "covGemCore", "gemini_k3": "covGemKThree", "gemini_k4": "covGemKFour",
           "gptoss_core": "covGpt", "s3v3_agy": "covVThree"}[e], f"{len(exp_runs(e))}/{pl}")
slept = [x for e in ("gemini_core", "gemini_k3", "gemini_k4", "gptoss_core", "s3v3_agy") for x in exp_runs(e) if x["slept"]]
macro("sleptRuns", len(slept))
# paired: GPT-OSS vs Qwen pi-LoRA (OpenCode) over all shared k=2 cells
mine = ref = 0
for s in ("S0", "S1", "S2", "S4"):
    for x in exp_runs("gptoss_core"):
        if x["strategy"] == s and x["graded"] and x["pool"] in REF[s]:
            for f in x["feats"]:
                mine += (f in x["passed"]) and (f not in REF[s][x["pool"]]["passed"])
                ref += (f not in x["passed"]) and (f in REF[s][x["pool"]]["passed"])
p = sign_p(mine, ref)  # \gptP carries its relation: written as $p\gptP$
macro("gptWin", mine); macro("gptLoss", ref); macro("gptP", "{<}0.001" if p < 0.001 else f"{{=}}{p:.3f}")
# paired: Gemini Flash vs Qwen pi-LoRA (OpenCode) over all shared k=2 cells, and its token ratio on them
mine = ref = 0; gt = qt = 0
for s in ("S0", "S1", "S2", "S4"):
    for x in exp_runs("gemini_core"):
        if x["strategy"] == s and x["graded"] and x["pool"] in REF[s]:
            y = REF[s][x["pool"]]; gt += x["tok"]; qt += y["tok"]
            for f in x["feats"]:
                mine += (f in x["passed"]) and (f not in y["passed"])
                ref += (f not in x["passed"]) and (f in y["passed"])
macro("gemWin", mine); macro("gemLoss", ref); macro("gemP", f"{sign_p(mine, ref):.2f}"); macro("gemTokRatio", f"{gt / qt:.1f}")

# ------------------------------------------------------------------ S3 v3 (barebones variants)
# One row per model x variant. n = bundles (k=2): Qwen pi-LoRA all 7 pools; FP8 and Gemini the click 2800 +
# jinja 1621 iteration set. Tasks = primary result (merge agent for the branch variants; naive merge in parentheses).
V3 = [("Qwen pi-LoRA", "Pi", "qwen27b_s3v3_pi"), ("Qwen FP8", "Fp", "qwen27b_s3v3_fp8"), ("Gemini Flash", "Gem", "s3v3_agy")]
VARS = ("lead", "assisted", "force", "split", "workflow")
t = [r"\begin{tabular}{@{}llrrrrrr@{}}", r"\toprule",
     r"Model & Variant & $n$ & Tasks & Bund. & Sub. & Tok & Wall \\", r"\midrule"]
for i, (mdl, nm, exp) in enumerate(V3):
    for j, var in enumerate(VARS):
        v = [x for x in exp_runs(exp) if x["strategy"] == f"S3@{var}" and x["graded"]]
        if not v:
            continue
        a = agg(v)
        tasks = frac(a["ok"], a["tasks"])
        naive = [x for x in v if "naive" in x["by_final"] and "agent" in x["by_final"]]
        if naive:
            nv = sum(len(x["by_final"]["naive"]["passed"]) for x in naive)
            tasks += f" ({nv})"
            ag = sum(len(x["by_final"]["agent"]["passed"]) for x in naive)
            macro(f"vThree{nm}{var.capitalize()}Naive", nv); macro(f"vThree{nm}{var.capitalize()}Agent", ag)
        sub = f"{a['sub']} ({a['subruns']})"
        t.append(f"{mdl if j == 0 else ''} & @{var} & {a['n']} & {tasks} & {frac(a['bun'], a['n'])} & {sub} & "
                 f"{M(a['tokmed'])} & {mins(a['wall'])} \\\\")
        base = f"vThree{nm}{var.capitalize()}"
        macro(base + "Pass", frac(a["ok"], a["tasks"])); macro(base + "Bun", frac(a["bun"], a["n"]))
        macro(base + "Sub", a["sub"]); macro(base + "SubRuns", a["subruns"]); macro(base + "N", a["n"])
        macro(base + "TokMed", M(a["tokmed"])); macro(base + "Wall", mins(a["wall"]))
        if var in ("split", "workflow"):  # how the planner/lead split the bundle
            plans = [x for x in v if x["s3"] and not x["s3"].get("fallback")]
            macro(base + "Multi", sum(1 for x in plans if len(x["s3"]["groups"]) > 1))
            macro(base + "Plans", len(plans))
    if i < len(V3) - 1:
        t.append(r"\addlinespace[2pt]")
t += [r"\bottomrule", r"\end{tabular}"]
(OUT / "tab_s3v3.tex").write_text("\n".join(t) + "\n")
macro("vThreeN", len(exp_runs("s3v3_agy")))
macro("vThreeQN", len(exp_runs("qwen27b_s3v3_pi")) + len(exp_runs("qwen27b_s3v3_fp8")))
# merge agent vs plain git on the branch variants (all models): tasks the naive merge kept but the agent lost, and back
lost = gained = 0
for _, _, exp in V3:
    for x in exp_runs(exp):
        bf = x["by_final"]
        if "naive" in bf and "agent" in bf:
            lost += len(set(bf["naive"]["passed"]) - set(bf["agent"]["passed"]))
            gained += len(set(bf["agent"]["passed"]) - set(bf["naive"]["passed"]))
macro("vThreeAgentLost", lost); macro("vThreeAgentGained", gained)
# best S3 v3 variant vs S0 on the 7 pi-LoRA bundles: total tokens ratio of @lead / @split to S0 and S1
for var in ("lead", "split", "force", "workflow"):
    v = [x for x in exp_runs("qwen27b_s3v3_pi") if x["strategy"] == f"S3@{var}"]
    macro(f"vThreePi{var.capitalize()}TokTot", M(sum(x["tok"] for x in v)))
# ------------------------------------------------------------------ numbers quoted in hand-written prose
# Gold checks (`parbench check-gold`, results/_gold_checks/): tasks and pools checked, and how many of our pools that covers.
STUDY = set(json.loads((RES / "qwen27b_core_pi" / "experiment.json").read_text())["pools"])
gold = [Path(p) for p in glob.glob(str(RES / "_gold_checks/*/gold_f*.json")) if "toy_task" not in p]
gold_pools = {p.parent.name.replace("__", "/") for p in gold}
macro("goldTasks", len(gold)); macro("goldPools", len(gold_pools)); macro("goldStudyPools", len(gold_pools & STUDY))


def budget_min(exp: str) -> int:
    return json.loads((RES / exp / "experiment.json").read_text())["agent_timeout_s"] // 60


assert budget_min("s3v3_agy") == budget_min("core_agy"), "the prose gives one short budget for both"
macro("mainBudget", budget_min("qwen27b_core_pi")); macro("agyShortBudget", budget_min("s3v3_agy"))
macro("locK", f"{sum(len(p.read_text().splitlines()) for p in (ROOT / 'src/parbench').rglob('*.py')) / 1000:.1f}")
# decode speed: median output tokens/s per request (prompt processing included), from the Qwen meter logs
tps = collections.defaultdict(list)
for f in glob.glob(str(RES / "qwen27b_*/**/meter.jsonl"), recursive=True):
    for line in open(f):
        r = json.loads(line)
        if r.get("status") == 200 and r.get("kind") == "chat" and (r.get("completion_tokens") or 0) > 0 and r.get("latency_s"):
            tps[r["model"]].append(r["completion_tokens"] / r["latency_s"])
macro("tpsPi", f"{st.median(tps['qwen3.8-pi']):.0f}"); macro("tpsFp", f"{st.median(tps['qwen3.8-27b-fp8']):.0f}")
# summed agent wall-clock of the two k=2 seven-pool sweeps
macro("sweepHoursPi", f"{sum(x['wall'] for x in exp_runs('qwen27b_core_pi')) / 3600:.0f}")
macro("sweepHoursFp", f"{sum(x['wall'] for x in exp_runs('qwen27b_core_fp8')) / 3600:.0f}")
# own-tree passes of S2 workers vs S0, largest shortfall over all Qwen setups
gaps = [A[(s, "S0")]["ok"] - sum(sum(1 for f in x["feats"] if x["own"].get(str(f))) for x in runs_of(s, "S2") if x["graded"])
        for s in ("ocpi2", "ocfp2", "pipi2", "ocpi3", "pipi3", "ocpi4", "pipi6")]
macro("ownGapMax", max(gaps))
# Gemini scaling (S0/S1/S2 at k=2,3,4) and its k=4 merge
GEMK = {"Two": "gemini_core", "Three": "gemini_k3", "Four": "gemini_k4"}
gk = {}
for kn, e in GEMK.items():
    for s in ("S0", "S1", "S2"):
        a = gk[(kn, s)] = agg([x for x in exp_runs(e) if x["strategy"] == s])
        macro(f"Gem{kn}{NM[s]}Bun", frac(a["bun"], a["n"])); macro(f"Gem{kn}{NM[s]}Pass", frac(a["ok"], a["tasks"]))
        macro(f"Gem{kn}{NM[s]}Tok", f"{a['tok'] / 1e6:.0f}")
shares = [gk[(kn, "S1")]["tok"] / gk[(kn, "S0")]["tok"] for kn in GEMK]
macro("gemOneShareLo", f"{100 * min(shares):.0f}"); macro("gemOneShareHi", f"{100 * max(shares):.0f}")
macro("gemOneGapMax", max(gk[(kn, "S0")]["ok"] - gk[(kn, "S1")]["ok"] for kn in GEMK))
macro("GemFourTwoOverOne", f"{gk[('Four', 'S2')]['tok'] / gk[('Four', 'S1')]['tok']:.1f}")
v = [x for x in exp_runs("gemini_k4") if x["strategy"] == "S2" and x["graded"]]
macro("GemFourConf", frac(sum(sum(1 for p in x["pairwise"] if p["conflict"]) for x in v), sum(len(x["pairwise"]) for x in v)))
macro("GemFourLostLlm", sum(len(x["by_final"]["llm"].get("lost_in_merge", [])) for x in v))
# audit-leak over the reported runs: dataset/gold access, network flags, and the subset that ran a network command
import re  # noqa: E402

from parbench.report import _NET_CMD, agent_calls, call_text, scan_calls  # noqa: E402

cmd_re = re.compile(_NET_CMD, re.I)
newagy = [x for e in ("gemini_core", "gemini_k3", "gemini_k4", "gptoss_core", "s3v3_agy") for x in exp_runs(e)]
for nm, runs in (("Q", allq), ("A", newagy)):
    leak = net = cmd = 0
    for x in runs:
        calls = [c for ag in sorted((x["dir"] / "agents").glob("*")) for c in agent_calls(ag)]
        lk, nt = scan_calls(calls)
        leak += bool(lk); net += bool(nt); cmd += any(cmd_re.search(call_text(c)) for c in calls)
    macro(f"auditRuns{nm}", len(runs)); macro(f"auditLeak{nm}", leak)
    macro(f"auditNet{nm}", net); macro(f"auditCmd{nm}", cmd)
import subprocess  # noqa: E402

col = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", str(ROOT / "tests")],
                     capture_output=True, text=True, cwd=ROOT).stdout
macro("testCount", sum(1 for line in col.splitlines() if "::" in line))
(OUT / "stats.tex").write_text("\n".join(mac) + "\n")
