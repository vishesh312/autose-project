"""agy account cycling (parbench/agy_accounts.py) with fake profiles: no keychain, no agy, no network.

The error strings are real agy 1.5.x output (results/core_agy_infra_failed, ~/.gemini/antigravity-cli/log, and a
scratch-HOME probe of agy 1.5.20 on 2026-11-29).
"""

import os
import threading
import time

import pytest

from parbench import agent_runner, agy_accounts as A
from parbench.config import ModelSpec, Usage
from parbench.harnesses.base import ParsedRun, RunOptions
from parbench.harnesses.cli_agents import AgyHarness
from parbench.sandbox import ExecResult

QUOTA = ("ERROR: Individual quota reached. Please upgrade your subscription to increase your limits. "
         "Resets in 1h20m19s.")
QUOTA_STDERR = ('AGY_ERROR: {"short_error":"RESOURCE_EXHAUSTED (code 429): Individual quota reached. Please upgrade '
                'your subscription to increase your limits. Resets in 4h57m22s.","status":"RESOURCE_EXHAUSTED",'
                '"error_code":429,"code_kind":"http","retryable":true}')
CAPACITY = ("ERROR: Our servers are experiencing high traffic right now, please try again in a minute. "
            "(UNAVAILABLE (code 503): No capacity available for model gpt-oss-120b-medium on the server)")
NO_LOGIN = "ERROR: authentication failed or timed out"


@pytest.fixture
def accounts(tmp_path, monkeypatch):
    """Three profiles, all 'signed in', marks under tmp_path (never the real ~/.parbench)."""
    ps = [tmp_path / f"p{i}" for i in (1, 2, 3)]
    for p in ps:
        p.mkdir()
    monkeypatch.setenv("PARBENCH_AGY_ACCOUNTS", os.pathsep.join(map(str, ps)))
    monkeypatch.setattr(A, "STATE", tmp_path / "state")
    monkeypatch.setattr(A, "_signed_in", lambda p: True)
    return ps


def left(p, pool="gemini"):
    return A._until(p, pool) - time.time()


def test_reset_parsing():
    assert A.reset_seconds(QUOTA) == 3600 + 20 * 60 + 19
    assert A.reset_seconds(QUOTA_STDERR) == 4 * 3600 + 57 * 60 + 22
    assert A.reset_seconds("Resets in 45s") == 45
    assert A.reset_seconds("Resets in 2d3h") == 2 * 86400 + 3 * 3600  # day format UNVERIFIED against real agy
    assert A.reset_seconds(CAPACITY) is None and A.reset_seconds(None) is None
    assert agent_runner.infra_wait_s(QUOTA, 1) == 3600 + 20 * 60 + 19 + 30


def test_quota_switches_and_respects_reset(accounts):
    assert A.pick() == 0
    assert A.on_error(0, QUOTA) == 1
    assert 4800 < left(accounts[0]) <= 4819
    assert A.pick() == 1
    assert A.on_error(1, QUOTA_STDERR) == 2
    assert A.on_error(2, QUOTA) is None  # all used up: stay and wait
    assert A.pick() == 0  # ... and new agents take the one that frees up first


def test_capacity_and_other_errors_do_not_switch(accounts):
    for err in (CAPACITY, "tool failed: exit status 1", '"duration_seconds":429.2', None):
        assert A.on_error(0, err) is None
    assert not (A.STATE.exists() and os.listdir(A.STATE))


@pytest.mark.parametrize("err", [NO_LOGIN, "Authentication required. Please visit the URL to log in:",
                                 "Authentication expired. Please log back in.",
                                 "Print mode: not logged in and no controlling terminal; cannot complete interactive login"])
def test_sign_in_error_marks_all_pools(accounts, err):
    assert A.on_error(1, err, "other") == 0
    assert left(accounts[1], "gemini") > 23 * 3600 and left(accounts[1], "other") > 23 * 3600


def test_quota_is_per_pool(accounts):
    assert A.quota_pool("gemini-3.8-flash-low") == "gemini" and A.quota_pool("gpt-oss-120b-medium") == "other"
    assert A.on_error(0, QUOTA, "other") == 1
    assert A.pick(pool="other") == 1 and A.pick(pool="gemini") == 0


def test_mark_never_shortens(accounts):
    A.mark_exhausted(0, 4 * 3600)
    A.mark_exhausted(0, 60)
    assert left(accounts[0]) > 3 * 3600


def test_profiles_without_login_are_skipped(accounts, monkeypatch):
    monkeypatch.setattr(A, "_signed_in", lambda p: p != accounts[1])
    assert A.on_error(0, QUOTA) == 2


def test_single_account_never_switches(tmp_path, monkeypatch):
    monkeypatch.setenv("PARBENCH_AGY_ACCOUNTS", str(tmp_path))
    monkeypatch.setattr(A, "STATE", tmp_path / "state")
    assert A.on_error(0, QUOTA) is None


def test_parallel_marks_from_threads(accounts):
    # parallel agents of one parbench process are threads with the same pid; they often hit the quota together
    errors = []

    def worker():
        try:
            for _ in range(100):
                A.mark_exhausted(0, 60)
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    ts = [threading.Thread(target=worker) for _ in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors and 0 < left(accounts[0]) <= 60
    assert os.listdir(A.STATE) == [A._mark(accounts[0], "gemini").name]  # no temp files left


class AgyWorkspace:
    repo, work = "/ws/repo", "/ws/work"

    def __init__(self, outputs):
        self.outputs, self.envs = list(outputs), []

    def put_file(self, path, content, mode=None):
        pass

    def exec(self, cmd, *, timeout=None, env=None, stdout_path=None, stderr_path=None, workdir=None):
        if cmd.startswith("git"):
            return ExecResult(0, "changed\n", "", time.time(), time.time())
        self.envs.append(dict(env))
        out = self.outputs.pop(0)
        for p, t in ((stdout_path, out), (stderr_path, "")):
            if p:
                p.write_text(t)
        return ExecResult(0, out, "", time.time(), time.time())


class ScriptedAgy(AgyHarness):
    def parse(self, stdout, stderr):
        return ParsedRun(session_id="c1", usage=Usage(input=10, output=1, calls=1), final_text="done",
                         error=stdout or None)


def test_runner_switches_account_on_quota(accounts, tmp_path, monkeypatch):
    monkeypatch.setattr("parbench.harnesses.cli_agents.ROOT", tmp_path)
    monkeypatch.setattr(agent_runner.time, "sleep", lambda s: None)
    ws = AgyWorkspace([QUOTA, ""])
    rec = agent_runner.run_agent(ws, ScriptedAgy(), ModelSpec(id="g", provider="antigravity", model="gemini-3.8-flash-low"),
                                 "do it", RunOptions(False, 10, 600), tmp_path / "log", agent_id="a", role="worker",
                                 feature_ids=[1], max_nudges=0, base_sha="abc")
    assert rec.accounts == [1, 2] and rec.attempts[0].nudge_reason == "account_switch_to_2"
    assert ws.envs[0]["HOME"] == str(accounts[0]) and ws.envs[1]["HOME"] == str(accounts[1])
    assert rec.infra_wait_s == 0
