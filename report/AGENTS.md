# AGENTS.md: report

Read the root `AGENTS.md` first. This folder is the final submission report (ACM `acmart` sigconf, at most 8 pages; it was 7 on 2026-11-30).

## Rules

- **Every number comes from `results/` through `make_tables.py`.** It writes `stats.tex` (about 265 macros), the `tab_*.tex` tables, `fig_tokens.tex` and `coverage.txt`. Never type a number into `main.tex`; add a macro instead. Hand-written sentences that describe the current data (Gemini scaling, S3 v3 observations) must be re-read when new runs land.
- `make_tables.py` excludes: `results/_invalid_pool_not_ready/`, runs listed in `EXCLUDE` (audit hits, e.g. the mid-term Gemini S2 go_chi 27 run), and, for time statistics only, runs that slept (`results/_sleep_intervals.json`, refreshed by `scripts/flag_sleep.py` on the Mac) or waited for agy quota.
- Before using new agy runs: `parbench audit-leak results/<exp>` and `parbench audit-web results/<exp>`; add flagged runs to `EXCLUDE`.
- Token counts are measured differently per harness (Qwen: proxy at the server; agy: per-step sums incl. cached input). Keep saying so where models are compared.
- Keep the team names in the author block; no account emails or other identities anywhere (public repo).

## Rebuild

```bash
git pull                                   # results land on main (or merge the experiment branch first)
.venv/bin/python report/make_tables.py     # regenerate macros and tables
cat report/coverage.txt                    # finished/planned runs per experiment
(cd report && latexmk -pdf -interaction=nonstopmode main.tex && pdfinfo main.pdf | grep Pages)
```

The GPU server has no TeX: build the PDF on the Mac. Commit with a single-line message, no AI trailer.
