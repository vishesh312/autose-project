"""Antigravity (`agy`) accounts: one profile (a HOME directory) per account, chosen per agent process.

`agy` keeps its login in the macOS keychain item service "gemini" / account "antigravity", in the *default*
keychain, which macOS looks up under $HOME/Library/Keychains. So `HOME=<profile> agy ...` uses the login stored
in <profile>/Library/Keychains/login.keychain-db and nothing else (verified 2026-11-23: a scratch HOME gets
"Please sign in", and keychain writes under it do not touch your real keychain list). Parallel agents on
different accounts therefore don't interfere. `scripts/agy_login_account.sh N` logs account N into profile N.

The user asked (2026-11-23) to cycle through their own 3 accounts. Policy: every new agent takes the first
account that is not marked exhausted; on a quota error (429 / RESOURCE_EXHAUSTED) that account is marked
exhausted (a file under ~/.parbench/agy_exhausted/, so all parbench processes see it) and the agent moves to the next
one. Accounts are identified by their 1-based position in the list (never by email).

Quota marks are per model pool: Antigravity has separate "Gemini" and "Claude and GPT" quotas per account
(antigravity.google/docs/models), so an account used up on GPT-OSS can still run Gemini. A sign-in failure marks
the account for every pool.
"""

from __future__ import annotations

import os
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path

import yaml

from .config import ROOT

CONFIG = ROOT / "configs" / "agy_accounts.yaml"
# Real texts (agy 1.5.x): 'RESOURCE_EXHAUSTED (code 429): Individual quota reached. ... Resets in 4h57m22s.' and, on a
# profile without a login, 'Authentication required' / 'authentication failed or timed out'. A bare "429" is not
# matched: the stderr tail checked on a crash can hold unrelated numbers. 503 "No capacity" is global, not per account.
QUOTA = re.compile(r"RESOURCE_EXHAUSTED|quota reached|(?:code|HTTP) 429", re.I)
NOT_SIGNED_IN = re.compile(r"Authentication required|authentication failed|Authentication expired|not logged in"
                           r"|Please sign in", re.I)
RESETS = re.compile(r"resets? in (?:(\d+)d)?\s*(?:(\d+)h)?\s*(?:(\d+)m)?\s*(?:(\d+)s)?", re.I)
DEFAULT_EXHAUSTED_S = 30 * 60
STATE = Path.home() / ".parbench" / "agy_exhausted"  # one file per profile: unix time it is usable again


def profiles() -> list[Path]:
    """Account profile dirs, in order. `PARBENCH_AGY_ACCOUNTS` (os.pathsep-separated) overrides the config."""
    env = os.environ.get("PARBENCH_AGY_ACCOUNTS")
    if env:
        items = [p for p in env.split(os.pathsep) if p]
    elif CONFIG.exists():
        items = (yaml.safe_load(CONFIG.read_text()) or {}).get("accounts") or ["~"]
    else:
        items = ["~"]
    return [Path(os.path.expanduser(str(p))) for p in items]


def _keychain(p: Path) -> Path:
    return p / "Library" / "Keychains" / "login.keychain-db"


def _signed_in(p: Path) -> bool:
    """Your normal HOME, or a profile whose keychain holds agy's login item (checked without reading it)."""
    if p.resolve() == Path.home().resolve():
        return True
    kc = _keychain(p)
    return kc.exists() and subprocess.run(["security", "find-generic-password", "-s", "gemini", "-a", "antigravity",
                                           str(kc)], capture_output=True, timeout=30).returncode == 0


def any_free(pool: str = "gemini") -> bool:
    """True if some signed-in account is not marked exhausted for `pool` (used to cut quota waits short)."""
    now = time.time()
    return any(_signed_in(p) and _until(p, pool) <= now for p in profiles())


def quota_pool(model: str) -> str:
    """Antigravity's quota pool for a model id: "gemini" or "other" (Claude and GPT models share one pool)."""
    return "gemini" if model.lower().startswith("gemini") else "other"


def reset_seconds(error: str | None) -> int | None:
    """Seconds from an agy 'Resets in 1d2h3m4s' text (any part optional), or None if there is none."""
    m = RESETS.search(error or "")
    if not m or not any(m.groups()):
        return None
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def _mark(p: Path, pool: str) -> Path:
    return STATE / (str(p.resolve()).strip("/").replace("/", "_") + ("" if pool == "gemini" else f"__{pool}"))


def _read(mark: Path) -> float:
    try:
        return float(mark.read_text())
    except (OSError, ValueError):
        return 0.0


def _until(p: Path, pool: str = "gemini") -> float:
    """Unix time account `p` is usable again for `pool` (0 = now); a sign-in mark counts for every pool."""
    return max(_read(_mark(p, pool)), _read(_mark(p, "login")))


_RR, _RR_LOCK = -1, threading.Lock()  # PARBENCH_AGY_SPREAD round-robin state (one process)


def pick(exclude: int | None = None, pool: str = "gemini") -> int:
    """First account not marked exhausted for `pool` (skipping `exclude`); if all are, the one that frees up first.
    Profiles without a login (scripts/agy_login_account.sh) are skipped: agy -p would wait 60 s for a sign-in."""
    ps, now = profiles(), time.time()
    order = [i for i in range(len(ps)) if i != exclude and _signed_in(ps[i])]
    order = order or [0]
    free = [i for i in order if _until(ps[i], pool) <= now]
    if not free:
        return min(order, key=lambda i: _until(ps[i], pool))
    if os.environ.get("PARBENCH_AGY_SPREAD") == "1":  # spread parallel agents over the free accounts (round robin)
        with _RR_LOCK:
            global _RR
            _RR += 1
            return free[_RR % len(free)]
    return free[0]


def mark_exhausted(idx: int, seconds: int | None, pool: str = "gemini") -> None:
    """Mark account `idx` unusable for `pool` for `seconds`. Never shortens an existing mark. Safe across processes
    and threads (unique temp file, atomic rename); a concurrent writer can at worst keep the shorter of two marks."""
    mark = _mark(profiles()[idx], pool)
    STATE.mkdir(parents=True, exist_ok=True)
    until = max(time.time() + (seconds or DEFAULT_EXHAUSTED_S), _read(mark))
    tmp = mark.with_name(f"{mark.name}.{os.getpid()}.{uuid.uuid4().hex}")
    tmp.write_text(str(until))
    os.replace(tmp, mark)


def on_error(idx: int, error: str | None, pool: str = "gemini") -> int | None:
    """After a quota or sign-in error on account `idx`: mark it, return a free other account (None = stay+wait)."""
    ps = profiles()
    if not error or len(ps) < 2 or idx >= len(ps):
        return None
    if QUOTA.search(error):
        mark_exhausted(idx, reset_seconds(error), pool)
    elif NOT_SIGNED_IN.search(error):
        mark_exhausted(idx, 24 * 3600, "login")
    else:
        return None
    new = pick(exclude=idx, pool=pool)
    return new if _until(ps[new], pool) <= time.time() else None


def env_for(idx: int, pool: str = "gemini") -> dict[str, str]:
    """Env for an agy process on account `idx`: HOME=<profile> (nothing for your normal HOME)."""
    p = profiles()[idx]
    env = {"PARBENCH_AGY_ACCOUNT": str(idx + 1),  # 1-based, as in the config file and the login script
           "PARBENCH_AGY_POOL": pool}  # read back by AgyHarness.switch_account
    if p.resolve() == Path.home().resolve():
        return env
    kc = _keychain(p)
    if kc.exists():  # profile keychains have an empty password; unlock so `security` never shows a dialog
        subprocess.run(["security", "unlock-keychain", "-p", "", str(kc)], env={**os.environ, "HOME": str(p)},
                       capture_output=True, timeout=30)
    return {**env, "HOME": str(p)}
