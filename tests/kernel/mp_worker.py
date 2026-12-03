"""Entry points executed in separate OS processes (spawned) against one shared SQLite file."""
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from kit import *  # noqa: E402,F401,F403
from qmp.kernel.core import Rejection  # noqa: E402
from qmp.kernel.store import Store  # noqa: E402


def outcome(r):
    return "rej:" + r.code if isinstance(r, Rejection) else ("noop" if not r else "ok")


def hammer(path, seed, cmds, barrier=None):
    """Submit every command (in a per-process random order) and report each outcome."""
    rng = random.Random(seed)
    st = Store(path)
    if barrier is not None:
        barrier.wait()  # all processes start submitting at the same instant
    order = list(range(len(cmds)))
    rng.shuffle(order)
    res = {}
    for i in order:
        res[i] = outcome(st.submit(cmds[i]))
        time.sleep(rng.random() * 0.0004)  # yield so the processes interleave instead of running one after another
    st.close()
    return res, st.catchups


def chaos(path, seed, n, offset, barrier=None):
    """A random but state-directed workload from this process's own (possibly stale) view of the shared log."""
    from workload import next_cmds
    rng = random.Random(seed)
    st = Store(path)
    if barrier is not None:
        barrier.wait()  # all processes start submitting at the same instant
    log, ctr, tally = [], offset, {}
    done = 0
    while done < n:
        st.refresh()
        for cmd, must in next_cmds(rng, st.state, ctr, log):
            ctr += 1
            r = st.submit(cmd)
            tally[outcome(r).split(":")[0]] = tally.get(outcome(r).split(":")[0], 0) + 1
            if not isinstance(r, Rejection):
                log.append(cmd)
            done += 1
            if must and not isinstance(r, Rejection):
                tally["MUST_REJECT_ACCEPTED"] = tally.get("MUST_REJECT_ACCEPTED", 0) + 1
    st.close()
    return tally, st.catchups


def entry(fn_name, args, barrier, queue, idx):
    queue.put((idx, globals()[fn_name](*args, barrier=barrier)))
