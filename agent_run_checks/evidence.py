"""Combine trusted verification receipts, never model claims."""

import hashlib
import subprocess
import time
import tempfile
import os
import signal


def assess(required, receipts, revision):
    required = tuple(required)
    if not required or len(set(required)) != len(required) or not revision:
        raise ValueError("Provide distinct required gates and a nonempty revision")
    current = {}
    for row in receipts:
        if row["revision"] != revision or row["name"] not in required:
            continue
        if row["name"] in current:
            raise ValueError("Ambiguous gate: use a fresh receipt set for a rerun")
        current[row["name"]] = row.get("ok")
    failed = [k for k in required if current.get(k) is False]
    missing = [k for k in required if type(current.get(k)) is not bool]
    return dict(
        status="failed" if failed else "unknown" if missing else "passed",
        failed=failed,
        missing=missing,
        passed=[k for k in required if current.get(k) is True],
        revision=revision,
    )


def run_check(name, argv, cwd, revision, *, timeout, env):
    """Operator-selected checks only. Execute inside a caller-provided isolated environment."""
    if not isinstance(argv, (tuple, list)) or not argv or timeout <= 0:
        raise ValueError("Expected nonempty argv and positive timeout")
    start = time.monotonic()
    digest = hashlib.sha256()
    with tempfile.TemporaryFile() as sink:
        try:
            with subprocess.Popen(
                argv,
                cwd=cwd,
                env=env,
                shell=False,
                stdin=subprocess.DEVNULL,
                stdout=sink,
                stderr=subprocess.STDOUT,
                start_new_session=os.name == "posix",
            ) as proc:
                try:
                    code, why = proc.wait(timeout=timeout), "exit"
                except subprocess.TimeoutExpired:
                    try:
                        if os.name == "posix":
                            os.killpg(proc.pid, signal.SIGKILL)
                        else:
                            proc.kill()
                    except ProcessLookupError:
                        pass
                    proc.wait()
                    code, why = None, "timeout"
        except OSError:
            code, why = None, "unavailable"
        size = sink.tell()
        sink.seek(0)
        while size > 0:
            block = sink.read(min(65536, size))
            if not block:
                break
            digest.update(block)
            size -= len(block)
    return dict(
        name=name,
        revision=revision,
        ok=code == 0 if code is not None else None,
        seconds=round(time.monotonic() - start, 3),
        rc=code,
        reason=why,
        output_sha256=digest.hexdigest(),
    )
