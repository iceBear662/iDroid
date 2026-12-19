# SPDX-License-Identifier: GPL-3.0-or-later
"""Run in a macOS guest. Check the poll -> kevent pattern used by Electron."""
from contextlib import closing
import os
import select
import time

with closing(select.kqueue()) as queue:
    poller = select.poll()
    duplicate = os.dup(queue.fileno())
    poller.register(duplicate, select.POLLIN)
    pairs = [os.pipe(), os.pipe()]
    try:
        for rd, wr in pairs:
            queue.control([select.kevent(rd, filter=select.KQ_FILTER_READ,
                           flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR)], 0, 0)
        assert not poller.poll(0), "initial queue readable"
        for rd, wr in pairs:
            os.write(wr, b"x")
        for _ in pairs:
            assert poller.poll(1000), "missed ready queue"
            events = queue.control(None, 1, 1)
            assert len(events) == 1
            assert os.read(events[0].ident, 1) == b"x"
        assert not queue.control(None, 4, 0)
        end = time.monotonic() + 0.3
        wakes = 0
        while time.monotonic() < end:
            if poller.poll(20):
                assert not queue.control(None, 4, 0)
                wakes += 1
        print("empty poll wakeups in 300 ms:", wakes)
        assert wakes == 0, "empty kqueue remained readable"
        for i in range(100):
            rd, wr = pairs[i % 2]
            os.write(wr, b"x")
            assert poller.poll(1000)
            assert queue.control(None, 1, 1)[0].ident == rd
            assert os.read(rd, 1) == b"x"
            assert not poller.poll(0)
        print("100 reactivations passed")
    finally:
        os.close(duplicate)
        for rd, wr in pairs:
            os.close(rd)
            os.close(wr)
