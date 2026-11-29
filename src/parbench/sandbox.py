"""Thin wrapper over the `docker` CLI: one container per agent / merge step / grading step."""

from __future__ import annotations

import os
import platform
import shlex
import subprocess
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

REPO = "/workspace/repo"
WORK = "/parbench"  # scratch dir inside the container (prompts, harness output); outside the repo

# Host-mode processes run in their own session (start_new_session), so a Ctrl-C or `kill` of parbench does not
# reach them. The runner calls stop_host_processes() on interrupt: kill every live group and refuse new ones.
_LIVE_PGIDS: set[int] = set()
_LIVE_LOCK = threading.Lock()
_STOPPING = threading.Event()


def stop_host_processes() -> int:
    """Kill all running host-mode process groups and make further HostWorkspace.exec calls raise. Returns #killed."""
    import signal

    _STOPPING.set()
    with _LIVE_LOCK:
        pgids = list(_LIVE_PGIDS)
    for g in pgids:
        try:
            os.killpg(g, signal.SIGKILL)
        except ProcessLookupError:
            pass
    return len(pgids)


def reset_host_stop() -> None:
    _STOPPING.clear()


@dataclass
class ExecResult:
    returncode: int
    stdout: str
    stderr: str
    started: float
    ended: float
    timed_out: bool = False

    @property
    def output(self) -> str:
        return self.stdout + self.stderr


def _docker(*args: str, timeout: float | None = None, check: bool = True, input: str | None = None):
    return subprocess.run(
        ["docker", *args], capture_output=True, text=True, timeout=timeout, check=check, input=input
    )


def image_exists(image: str) -> bool:
    return _docker("image", "inspect", image, check=False).returncode == 0


def ensure_image(image: str) -> None:
    if not image_exists(image):
        subprocess.run(["docker", "pull", image], check=True)


class Container:
    """A long-lived container (`sleep infinity`) that we `docker exec` into."""

    def __init__(
        self,
        image: str,
        *,
        name: str | None = None,
        env: dict[str, str] | None = None,
        network: str | None = None,
        memory: str | None = None,
        cpus: str | None = None,
        labels: dict[str, str] | None = None,
        sandbox=None,  # sandbox_policy.SandboxPolicy; None/off = unchanged behaviour
    ):
        self.image = image
        self.name = name or f"parbench-{uuid.uuid4().hex[:10]}"
        self.env = env or {}
        self.network = network
        self.memory = memory
        self.cpus = cpus
        self.labels = {"parbench": "1", **(labels or {})}
        self.started = False
        self.work = WORK  # scratch dir (prompts, harness config); outside the repo
        self.repo = REPO
        self.sandbox = sandbox
        self._egress = None

    # -- lifecycle -------------------------------------------------------
    def start(self) -> "Container":
        args = ["run", "-d", "--name", self.name, "--entrypoint", "", "-w", REPO]
        if self.sandbox is not None and self.sandbox.enabled:
            from .sandbox_policy import DockerEgress, describe

            describe(self.sandbox, host=False)  # logs the mode
            self._egress = DockerEgress(self.name, self.sandbox.allow, _docker)
            args += self._egress.start()  # --internal network + --add-host <endpoint>:<forwarder>
        else:
            if platform.system() == "Linux":
                # Docker Desktop provides host.docker.internal; plain Linux docker needs this mapping.
                args += ["--add-host", "host.docker.internal:host-gateway"]
            if self.network:
                args += ["--network", self.network]
        if self.memory:
            args += ["--memory", self.memory]
        if self.cpus:
            args += ["--cpus", self.cpus]
        for k, v in self.labels.items():
            args += ["--label", f"{k}={v}"]
        for k, v in self.env.items():
            args += ["-e", f"{k}={v}"]
        args += [self.image, "sleep", "infinity"]
        try:
            _docker(*args)
        except Exception:
            if self._egress:
                self._egress.remove()
            raise
        self.started = True
        self.exec(f"mkdir -p {WORK}")
        return self

    def remove(self) -> None:
        if self.started:
            _docker("rm", "-f", self.name, check=False)
            self.started = False
        if self._egress:
            self._egress.remove()

    def __enter__(self) -> "Container":
        return self.start()

    def __exit__(self, *exc) -> None:
        if os.environ.get("PARBENCH_KEEP_CONTAINERS") != "1":
            self.remove()

    # -- exec ------------------------------------------------------------
    def exec(
        self,
        cmd: str,
        *,
        timeout: float | None = None,
        env: dict[str, str] | None = None,
        workdir: str | None = None,
        stdout_path: Path | None = None,
        stderr_path: Path | None = None,
    ) -> ExecResult:
        """Run `bash -c cmd` in the container. A timeout kills the in-container process too."""
        inner = cmd
        if timeout:
            # `timeout` exists in coreutils (debian) and busybox (alpine). -k: SIGKILL 10s after SIGTERM.
            inner = f"timeout -k 10 {int(timeout)} bash -c {shlex.quote(cmd)}"
        args = ["docker", "exec", "-w", workdir or self.repo]
        for k, v in (env or {}).items():
            args += ["-e", f"{k}={v}"]
        args += [self.name, "bash", "-c", inner]
        started = time.time()
        out_f = open(stdout_path, "w") if stdout_path else None
        err_f = open(stderr_path, "w") if stderr_path else None
        try:
            proc = subprocess.run(
                args,
                stdout=out_f or subprocess.PIPE,
                stderr=err_f or subprocess.PIPE,
                text=True,
                timeout=(timeout + 60) if timeout else None,
            )
            rc, timed_out = proc.returncode, proc.returncode == 124
            stdout = proc.stdout if out_f is None else ""
            stderr = proc.stderr if err_f is None else ""
        except subprocess.TimeoutExpired:
            rc, timed_out, stdout, stderr = 124, True, "", "host-side timeout"
        finally:
            for f in (out_f, err_f):
                if f:
                    f.close()
        if stdout_path:
            stdout = Path(stdout_path).read_text(errors="replace")
        if stderr_path:
            stderr = Path(stderr_path).read_text(errors="replace")
        return ExecResult(rc, stdout, stderr, started, time.time(), timed_out)

    def sh(self, cmd: str, **kw) -> str:
        """exec and raise on failure; return stdout."""
        r = self.exec(cmd, **kw)
        if r.returncode != 0:
            raise RuntimeError(f"[{self.name}] command failed ({r.returncode}): {cmd}\n{r.output[-2000:]}")
        return r.stdout

    # -- files -----------------------------------------------------------
    def put_file(self, container_path: str, content: str | bytes, mode: str | None = None) -> None:
        """Copy content in via `docker cp` (no argv size limits, unlike echo-into-bash)."""
        data = content.encode() if isinstance(content, str) else content
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        try:
            parent = os.path.dirname(container_path)
            self.exec(f"mkdir -p {shlex.quote(parent)}")
            _docker("cp", tmp_path, f"{self.name}:{container_path}")
            if mode:
                self.exec(f"chmod {mode} {shlex.quote(container_path)}")
        finally:
            os.unlink(tmp_path)

    def put_path(self, host_path: Path, container_path: str) -> None:
        self.exec(f"mkdir -p {shlex.quote(os.path.dirname(container_path))}")
        _docker("cp", str(host_path), f"{self.name}:{container_path}")

    def get_file(self, container_path: str) -> str:
        r = self.exec(f"cat {shlex.quote(container_path)}")
        return r.stdout if r.returncode == 0 else ""

    # -- repo helpers ----------------------------------------------------
    def base_sha(self) -> str:
        return self.sh("git rev-parse HEAD").strip()

    def scrub_history(self) -> None:
        """Remove refs to commits after the base (CooperBench images clone full upstream history).

        Ported from CooperBench `GitConnector._detach_upstream` (MIT). History before the base is kept.
        """
        self.exec(
            "git remote remove origin 2>/dev/null || true; "
            "git for-each-ref --format='%(refname)' refs/remotes | xargs -r -n1 git update-ref -d 2>/dev/null || true; "
            "git tag -l | xargs -r git tag -d >/dev/null 2>&1 || true; "
            "git for-each-ref --format='%(refname:short)' refs/heads | xargs -r -n1 git branch -D >/dev/null 2>&1 || true; "
            "git stash clear 2>/dev/null || true; "
            "git reflog expire --expire=now --all >/dev/null 2>&1; git gc --prune=now --quiet >/dev/null 2>&1 || true",
            timeout=600,
        )
        self.exec(
            "git config --global user.email parbench@local && git config --global user.name parbench "
            "&& git config --global --add safe.directory '*'"
        )

    def diff_against(self, base_sha: str, exclude: list[str] | None = None) -> str:
        """All changes (tracked + untracked, binary-safe) vs base, without disturbing the working tree."""
        excludes = " ".join(shlex.quote(f":(exclude){p}") for p in (exclude or []))
        # Use a throwaway index so we never touch the agent's own index/staging.
        cmd = (
            f"export GIT_INDEX_FILE={self.work}/diff.index; rm -f $GIT_INDEX_FILE; "
            f"git read-tree {base_sha} && git add -A -- . {excludes} && "
            f"git diff --cached --binary {base_sha} -- . {excludes}"
        )
        r = self.exec(cmd, timeout=300)
        if r.returncode != 0:
            raise RuntimeError(f"diff failed: {r.stderr[-1000:]}")
        return r.stdout



_HOST_ENV_ALLOW = {"PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "TERM", "TMPDIR", "TZ"}


class HostWorkspace(Container):
    """Same interface as Container, but the repo is a temp dir on the HOST (cloned out of the pool image).

    Only for harnesses whose login cannot be carried into a container (agy: Keychain). The agent still runs
    under its own sandbox flags (see AgyHarness.command). Git is isolated from the user's config via
    GIT_CONFIG_GLOBAL=/dev/null; nothing under $HOME is modified by us.
    """

    def __init__(self, image: str, *, name=None, env=None, labels=None, sandbox=None, **_ignored):
        super().__init__(image, name=name or f"parbench-host-{uuid.uuid4().hex[:8]}", env=env, labels=labels,
                         sandbox=sandbox)
        import shutil

        self._shutil = shutil
        self.root = Path(tempfile.mkdtemp(prefix="parbench-host-"))
        self.repo = str(self.root / "repo")
        self.work = str(self.root / "work")

    def start(self) -> "HostWorkspace":
        try:
            (self.root / "owner.pid").write_text(str(os.getpid()))  # `cleanup --host-temp` skips live owners
            return self._start()
        except BaseException:
            self.remove()  # don't leak the temp clone when setup fails
            raise

    def _start(self) -> "HostWorkspace":
        if self.image.startswith("hostpool:"):  # no-Docker mode (PARBENCH_HOST_POOLS), see scripts/host_setup_pools.sh
            pool = Path(os.environ["PARBENCH_HOST_POOLS"]) / self.image.split(":", 1)[1]
            if not (pool / "READY").exists():  # setup still running or failed: the venv is incomplete
                raise RuntimeError(f"host pool {pool} is not READY (run scripts/host_setup_pools.sh)")
            self._shutil.copytree(pool / "repo", self.repo, symlinks=True)
            Path(self.work).mkdir(parents=True, exist_ok=True)
            venv = pool / "venv"
            self.env = {**self.env, "VIRTUAL_ENV": str(venv), "PATH": f"{venv}/bin:{os.environ['PATH']}",
                        "PYTHONPATH": f"{self.repo}:{self.repo}/src"}
            self.started = True
            return self
        cid = _docker("create", "--entrypoint", "", self.image, "sleep", "1").stdout.strip()
        try:
            _docker("cp", f"{cid}:{REPO}", str(self.root))  # -> <root>/repo
        finally:
            _docker("rm", "-f", cid, check=False)
        Path(self.work).mkdir(parents=True, exist_ok=True)
        self.started = True
        return self

    def remove(self) -> None:
        self._shutil.rmtree(self.root, ignore_errors=True)  # also when start failed or never ran
        self.started = False

    def exec(self, cmd, *, timeout=None, env=None, workdir=None, stdout_path=None, stderr_path=None) -> ExecResult:
        import signal

        # Only a short allowlist of the host environment reaches the agent: it can run `env`, and your shell holds
        # API keys and session tokens (an earlier agy run dumped them into its log). HOME stays so logins work.
        base = {k: v for k, v in os.environ.items() if k in _HOST_ENV_ALLOW or k.startswith("LC_")}
        full_env = {**base, **self.env, **(env or {}),
                    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_TERMINAL_PROMPT": "0"}
        out_f = open(stdout_path, "w") if stdout_path else subprocess.PIPE
        err_f = open(stderr_path, "w") if stderr_path else subprocess.PIPE
        started, timed_out = time.time(), False
        from .sandbox_policy import wrap_host

        argv, full_env = wrap_host(["bash", "-c", cmd], full_env, self.root, self.sandbox)
        with _LIVE_LOCK:
            if _STOPPING.is_set():
                raise RuntimeError("parbench is stopping: not starting a host process")
            proc = subprocess.Popen(argv, cwd=workdir or self.repo, env=full_env, stdout=out_f,
                                    stderr=err_f, text=True, start_new_session=True)
            _LIVE_PGIDS.add(proc.pid)
        try:
            stdout, stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(proc.pid, signal.SIGKILL)
            stdout, stderr = proc.communicate()
        finally:
            with _LIVE_LOCK:
                _LIVE_PGIDS.discard(proc.pid)
            for f in (out_f, err_f):
                if hasattr(f, "close"):
                    f.close()
        if _STOPPING.is_set():  # killed by stop_host_processes(): don't let the caller retry or nudge
            raise RuntimeError("parbench was stopped while this host process ran")
        if stdout_path:
            stdout = Path(stdout_path).read_text(errors="replace")
        if stderr_path:
            stderr = Path(stderr_path).read_text(errors="replace")
        return ExecResult(124 if timed_out else proc.returncode, stdout or "", stderr or "", started, time.time(),
                          timed_out)

    def put_file(self, container_path, content, mode=None) -> None:
        p = Path(container_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content.encode() if isinstance(content, str) else content)
        if mode:
            p.chmod(int(mode, 8))

    def put_path(self, host_path, container_path) -> None:
        Path(container_path).parent.mkdir(parents=True, exist_ok=True)
        self._shutil.copy2(host_path, container_path)

    def get_file(self, container_path) -> str:
        p = Path(container_path)
        return p.read_text(errors="replace") if p.exists() else ""

    def scrub_history(self) -> None:
        self.exec(
            "git remote remove origin 2>/dev/null || true; "
            "git for-each-ref --format='%(refname)' refs/remotes | xargs -n1 git update-ref -d 2>/dev/null || true; "
            "git tag -l | xargs -n1 git tag -d >/dev/null 2>&1 || true; "
            "git for-each-ref --format='%(refname:short)' refs/heads | xargs -n1 git branch -D >/dev/null 2>&1 || true; "
            "git stash clear 2>/dev/null || true; "
            "git reflog expire --expire=now --all >/dev/null 2>&1; git gc --prune=now --quiet >/dev/null 2>&1 || true; "
            "git config user.email parbench@local; git config user.name parbench; git config commit.gpgsign false",
            timeout=600,
        )


def _parbench_jobs() -> list[str]:
    """Command lines of running parbench jobs (run / probe / check-gold) other than this process."""
    out = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True).stdout
    jobs = []
    for line in out.splitlines():
        pid, _, cmd = line.strip().partition(" ")
        words = cmd.split()
        is_cli = any(os.path.basename(w) == "parbench" for w in words[:3]) or "-m parbench " in cmd
        if pid.isdigit() and int(pid) != os.getpid() and is_cli and {"run", "probe", "check-gold"} & set(words):
            jobs.append(cmd)
    return jobs


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def cleanup_host_temp(hours: float, tmpdir: str | None = None, jobs: list[str] | None = None) -> list[Path]:
    """Remove `parbench-host-*` clones older than `hours`. Refuses while any parbench job runs, and never touches
    a clone whose owner process (owner.pid) is alive. Returns the removed directories."""
    import shutil

    jobs = _parbench_jobs() if jobs is None else jobs
    if jobs:
        raise RuntimeError("parbench jobs are running; not removing host clones:\n  " + "\n  ".join(jobs[:5]))
    cutoff = time.time() - hours * 3600
    removed = []
    for d in Path(tmpdir or tempfile.gettempdir()).glob("parbench-host-*"):
        if d.is_symlink() or not d.is_dir() or d.stat().st_mtime > cutoff:
            continue
        pid = (d / "owner.pid").read_text().strip() if (d / "owner.pid").exists() else ""
        if pid.isdigit() and _pid_alive(int(pid)):
            continue
        shutil.rmtree(d, ignore_errors=True)
        removed.append(d)
    return removed


def cleanup_all() -> None:
    """Remove every container (and sandbox network) we started (label parbench=1)."""
    import shutil

    if not shutil.which("docker"):  # no-Docker machines (host pools): nothing to remove
        return
    ids = _docker("ps", "-aq", "--filter", "label=parbench=1", check=False).stdout.split()
    if ids:
        _docker("rm", "-f", *ids, check=False)
    nets = _docker("network", "ls", "-q", "--filter", "label=parbench=1", check=False).stdout.split()
    if nets:  # sandbox networks (sandbox_policy.DockerEgress)
        _docker("network", "rm", *nets, check=False)
