import asyncio
import unittest

from agent_run_checks import Unverified, run_scheduled


class Schedule(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.owner = "job-a"
        self.calls = []
        self.opts = dict(
            owner=self.owner,
            current_owner=lambda: self.owner,
            verify=lambda owner, value: value == (owner, "verified"),
            stop=self.calls.append,
        )

    async def test_success(self):
        async def work(owner):
            return owner, "verified"

        self.assertEqual(await run_scheduled(work, **self.opts), ("job-a", "verified"))
        self.assertEqual(self.calls, [])

    async def test_reused_receipt(self):
        async def work(owner):
            return "old", "verified"

        with self.assertRaises(Unverified):
            await run_scheduled(work, **self.opts)

    async def test_changed_owner(self):
        async def work(owner):
            self.owner = "job-b"
            return owner, "verified"

        with self.assertRaises(Unverified):
            await run_scheduled(work, **self.opts)

    async def test_late_result_cannot_override_timeout(self):
        cleaned = asyncio.Event()

        async def work(owner):
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cleaned.set()
                return owner, "verified"

        with self.assertRaises(asyncio.TimeoutError):
            await run_scheduled(work, timeout=0.02, **self.opts)
        await asyncio.wait_for(cleaned.wait(), 1)
        self.assertEqual(self.calls, ["job-a"])

    async def test_never_stops_another_owner(self):
        async def work(owner):
            self.owner = "job-b"
            await asyncio.Event().wait()

        with self.assertRaises(asyncio.TimeoutError):
            await run_scheduled(work, timeout=0.02, **self.opts)
        self.assertEqual(self.calls, [])

    async def test_cancelled_by_host(self):
        started = asyncio.Event()

        async def work(owner):
            started.set()
            await asyncio.Event().wait()

        task = asyncio.create_task(run_scheduled(work, **self.opts))
        await asyncio.wait_for(started.wait(), 1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(self.calls, ["job-a"])

    async def test_error_propagates_once(self):
        async def work(owner):
            self.calls.append("work")
            raise LookupError()

        with self.assertRaises(LookupError):
            await run_scheduled(work, **self.opts)
        self.assertEqual(self.calls, ["work"])

    async def test_bad_timeout(self):
        for seconds in [True, 0, -1, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                await run_scheduled(None, **self.opts, timeout=seconds)

