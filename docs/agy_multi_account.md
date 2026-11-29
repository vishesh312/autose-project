# agy multi-account cycling and Finch: status check (2026-11-29, agy 1.5.20)

Checked while the user was away, so nothing here needed a browser. VERIFIED = run on this Mac on this date.
UNVERIFIED = from docs, binary strings or inference only. Background: `docs/agy_quota.md` section 6,
`src/parbench/agy_accounts.py`, `configs/agy_accounts.yaml`.

## 1. Does multi-account cycling work?

**Short answer:** yes, the code works, but it only does anything once accounts 2 and 3 are logged in, and they are
not (`~/.parbench/agy_profiles` does not exist). Until then every agent uses account 1, and a quota error makes
the runner wait for the reset as before. I fixed four bugs (below).

### What was checked

| Check | Result |
|---|---|
| Unit tests `pytest -q tests` | VERIFIED: 46 pass (33 old + 13 new in `tests/test_agy_accounts.py`) |
| `HOME` still selects the login on agy 1.5.20 | VERIFIED (negative side): with `HOME=<scratch profile>` and an empty keychain, `agy -p` prints `Authentication required. Please visit the URL to log in`, waits 60 s, and then ends with `{"status":"ERROR","error":"authentication failed or timed out"}`, exit 1. The real login was not used. agy's log says `Print mode: not authenticated, trying silent auth` → `silent auth failed` → `triggering interactive OAuth`. With the real HOME the log says `ChainedAuth: authenticated via keyring`. So 1.5.20 still reads the login from the keyring that `$HOME` points to. Creating the scratch keychain did not change the real keychain search list (`security list-keychains` was the same before and after). |
| Positive side: a *profile* keychain holding a real login authenticates | UNVERIFIED on 1.5.20 (needs a second login). On 1.5.12 the switch was tested with a dummy profile plus the real login (`docs/findings.md`). |
| Real tiny call on account 1 through `env_for(0)` with the runner's env allowlist, new session, no TTY, `--sandbox`, `gemini-3.8-flash-low` | VERIFIED: `SUCCESS`, response `OK`, 11,311 tokens, 10 s |
| `pick()` with the current config | VERIFIED: `signed_in = [True, False, False]`, picks account 1; profiles 2 and 3 are skipped, so no agent waits 60 s on a missing login |
| `_signed_in` on a locked profile keychain | VERIFIED: the lookup still works (attributes only, no dialog) |
| Real error texts (from `results/core_agy_infra_failed` and `~/.gemini/antigravity-cli/log`) against the regexes | VERIFIED in tests: `RESOURCE_EXHAUSTED (code 429): Individual quota reached ... Resets in 4h57m22s` switches and marks the account until the reset; `UNAVAILABLE (code 503): No capacity ...` does not switch (waits, as intended) |
| Simulated switch path (fake profiles, marks in a temp dir) | VERIFIED in tests: quota → mark + next account; `Resets in` respected; profiles without a login skipped; all used up → stay and wait, new agents take the one that frees up first; sign-in errors mark for 24 h; one account → never switches; `run_agent` records `accounts: [1, 2]` and `account_switch_to_2` with the second attempt run under `HOME=<profile 2>` |

### Bugs found and fixed (branch `agy-multiaccount`)

1. **Crash when parallel agents hit the quota together.** Parallel agents of one parbench process are threads with
   the same pid, and `mark_exhausted` used `<mark>.<pid>` as its temp file. Two threads marking at once raised
   `FileNotFoundError` (reproduced: 7 of 8 threads failed), which would end the agent run. Now the temp name is
   unique per call.
2. **Quota marks ignored the model pool.** Antigravity has separate "Gemini" and "Claude and GPT" quotas per account
   (antigravity.google/docs/models; not observed by us). A GPT-OSS run that used up account 1 would have kept Gemini
   runs off account 1 for up to 5 h. Marks are now per pool (`quota_pool(model)`); a sign-in failure still marks all
   pools. The Gemini mark keeps the old file name, so existing marks still count.
3. **A shorter mark could overwrite a longer one** (e.g. a 30-min default after a 4 h reset). Marks now only grow.
4. **Regexes.** `Resets in` now also reads days (`2d3h`; the day format is UNVERIFIED, no real example). A bare `429`
   no longer counts as quota (the crash-time stderr tail can hold unrelated numbers); real quota errors always say
   `RESOURCE_EXHAUSTED` or `quota reached`. New sign-in texts in 1.5.20 (`Authentication expired. Please log back in.`,
   `not logged in and no controlling terminal`) now count as sign-in errors. `agent_runner.infra_wait_s` uses the same
   reset parser.

Remaining limits (not changed): when every account is used up, the agent waits on its *current* account (capped at
2 h) even if another one resets sooner; a 24 h sign-in mark has to be removed by hand
(`rm ~/.parbench/agy_exhausted/*`) after fixing a login.

### Can accounts 2 and 3 be logged in without a browser?

Not without the user. Every route needs a Google consent screen for that account, done by a person:

- **Paste-a-code flow (works with any browser, e.g. a phone).** VERIFIED that agy 1.5.20 prints a Google sign-in
  URL (redirect `https://antigravity.google/oauth-callback`) and `Or, paste the authorization code here and press
  Enter`. So `scripts/agy_login_account.sh N` can be finished from any device: open the URL, sign in as account N,
  copy the code, paste it into the terminal. Docs describe the same "manual URL loop" for SSH sessions.
- No consumer device-code flow was found (`device_code` appears only as a generic OAuth library string).
- Copying a token from another machine or keychain: not attempted (the rules forbid moving tokens), and it would
  give the same account, not a new one.
- Alternatives that need no account login: `GEMINI_API_KEY` with `modelProvider: "gemini"` (pay-as-you-go, outside
  the subscription quota) or ADC (`AGY_ADC_AUTH=true` after `gcloud auth application-default login`, Google Cloud
  projects only). Both are documented on antigravity.google/docs/install?tab=cli; neither was tried.

**User to-do:** `scripts/agy_login_account.sh 2` and `... 3` (each: sign in as that account, quit agy). Then
`.venv/bin/python -c "from parbench import agy_accounts as A; print([A._signed_in(p) for p in A.profiles()])"`
should print `[True, True, True]`.

## 2. Finch instead of Docker Desktop

**Install:** Finch is not installed. The Homebrew cask (`brew install --cask finch`, v1.19.0) installs a `.pkg`,
which runs `installer` as root, and the Finch docs say admin rights are required. `sudo -n true` here asks for a
password, so I stopped. To install it yourself:

```bash
brew install --cask finch     # asks for your macOS password
finch vm init                 # creates the Lima VM (vz on macOS 13+)
finch run --rm public.ecr.aws/finch/hello-finch
```

Finch runs containers with nerdctl/containerd inside a Lima VM (`vmType: vz` by default, `qemu` optional). Config
is in `~/.finch/finch.yaml` (`cpus`, `memory`, `rosetta`, `additional_directories`). Only your home directory is
shared with the VM by default. Tested by Finch on macOS 15 and 26. (Docs: github.com/runfinch/finch,
runfinch.com/docs/managing-finch/macos/installation/.) parbench calls the `docker` CLI; Finch's CLI is `finch`
(nerdctl-compatible, with a `dockercompat` option). Whether parbench's `docker` calls work through it unchanged is
UNVERIFIED.

**How agy would sign in inside a Linux container or VM:**

- Docs (VERIFIED as text): agy keeps its login in the OS keyring, "Apple Keychain, Linux Secret Service/dbus, or
  Windows Credential Manager". On a remote/headless machine it falls back to the paste-a-code loop. For CI the docs
  recommend `GEMINI_API_KEY`.
- Binary strings of agy 1.5.20 (macOS build) show a token store that combines keyring and file
  (`compositeTokenStorage`, `fallbackSaveTokenToFile`, `useFileIfKeyringWritesDisabled`, `dbusDetector`) and an env
  var `AGY_CLI_FORCE_FILE_TOKEN_STORAGE`. VERIFIED on the Mac (scratch HOME, no login): with that variable set, agy
  logs `Using file-based token storage because AGY_CLI_FORCE_FILE_TOKEN_STORAGE is set`. Without a login no file
  appeared, so the file's name and location (probably under `$HOME/.gemini`) are UNVERIFIED. In a container without
  D-Bus/Secret Service agy most likely falls back to this file on its own; the Linux build was not inspected
  (UNVERIFIED). The same variable could also replace the keychain trick on the Mac (`HOME=<profile>` plus file
  storage, no per-profile keychain), once one login has shown where the file goes.
- Our earlier container probe (findings.md) got `Authentication required` because no login existed in the
  container. That fits: a container starts with no keyring.
- If the file fallback works as the strings suggest, per-account isolation becomes clean: log each account in once
  (paste-a-code) inside a container with its own `HOME` volume, then mount that volume per container. This would
  replace the HOME/keychain trick and would not touch the Mac keychain. It needs one interactive login per account
  and a test that a mounted file login survives token refresh. UNVERIFIED end to end.
- `~/.gemini` on this Mac holds no agy token file (`oauth_creds.json` there is the older Gemini CLI's file from
  March; agy logs `authenticated via keyring`). Token values were not read.

Recommendation: keep the host HOME profiles for now (they work and need nothing new). Finch is worth trying only
if you also want Docker-style isolation back; install it yourself (needs your password) and the first test would be
`finch run -it -v agy1:/root <image with agy> agy` with a paste-a-code login, then a second container reusing the
volume with `agy -p`.
