"""One scheduled invocation. The host owns the clock, worker and durable receipt."""

import asyncio
import math


class Unverified(RuntimeError):
    """The worker returned without the required new receipt for this invocation."""


def _observe(task):
    # A cooperative worker can take time to stop or suppress cancellation.
    # Observe its eventual exception without ever turning a late return into success.
    if not task.cancelled():
        task.exception()


async def run_scheduled(work, *, owner, current_owner, verify, timeout=None, stop=None):
    """Await work(owner) once. Never retry an action or stop a different job.

    Use a unique owner per invocation. current_owner(), verify(owner, value) and
    stop(owner) are fast synchronous callbacks. The host must implement an atomic
    ownership check in stop, and verify a fresh durable receipt, not just exit code.
    A deadline governs elapsed worker time. It does not change model settings.
    Cancellation is cooperative. This helper cannot forcibly stop a remote action.
    """
    if not isinstance(owner, str) or not owner.strip():
        raise ValueError("Provide a unique invocation ID")
    if timeout is not None and (
        isinstance(timeout, bool) or not math.isfinite(timeout) or timeout <= 0
    ):
        raise ValueError("Use a positive finite timeout or None")
    if current_owner() != owner:
        raise Unverified("Invocation is no longer active")
    worker = asyncio.create_task(work(owner))
    try:
        done, _ = await asyncio.wait((worker,), timeout=timeout)
        if not done:
            raise asyncio.TimeoutError("No worker result before the deadline")
        value = worker.result()
        if current_owner() != owner or verify(owner, value) is not True:
            raise Unverified("No verified result for this invocation")
        return value
    finally:
        if not worker.done():
            worker.add_done_callback(_observe)
            worker.cancel()
            if stop is not None and current_owner() == owner:
                stop(owner)
        elif not worker.cancelled():
            worker.exception()

