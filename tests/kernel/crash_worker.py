"""Child process for crash tests: drives the shared randomized workload into a durable store, acking each command.

Usage: crash_worker.py DB SEED N_CMDS. Env QMP_KILL_POINT/QMP_KILL_N make it SIGKILL itself at the N-th occurrence
of a named transaction boundary (before_begin, after_begin, after_handle, after_insert_<i>, before_commit,
after_commit); otherwise the parent kills it at a random time.
"""
import os
import signal
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from workload import drive  # noqa: E402
from qmp.kernel.store import Store  # noqa: E402

path, seed, n_cmds = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
point, nth, seen = os.environ.get("QMP_KILL_POINT"), int(os.environ.get("QMP_KILL_N", "0")), Counter()


def hook(p):
    if p == point:
        seen[p] += 1
        if seen[p] == nth:
            os.kill(os.getpid(), signal.SIGKILL)


st = Store(path, hook=hook)
os.write(1, b"ready\n")
for i, _ in drive(seed, st.submit, lambda: st.state, n_cmds):
    os.write(1, b"%d\n" % i)  # acknowledged: submit() returned, so the command is durably committed
os.write(1, b"done\n")
