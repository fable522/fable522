"""Entry points executed in separate OS processes (spawned) against one shared SQLite file."""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from kit import *  # noqa: E402,F401,F403
from qmp.kernel.core import Rejection  # noqa: E402
from qmp.kernel.store import Store  # noqa: E402


def outcome(r):
    return "rej:" + r.code if isinstance(r, Rejection) else ("noop" if not r else "ok")


def hammer(path, seed, cmds):
    """Submit every command (in a per-process random order) and report each outcome."""
    rng = random.Random(seed)
    st = Store(path)
    order = list(range(len(cmds)))
    rng.shuffle(order)
    res = {}
    for i in order:
        res[i] = outcome(st.submit(cmds[i]))
    st.close()
    return res


def chaos(path, seed, n, offset):
    """A random but state-directed workload from this process's own (possibly stale) view of the shared log."""
    from workload import next_cmds
    rng = random.Random(seed)
    st = Store(path)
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
    return tally
