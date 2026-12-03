"""Overhead benchmark: commands/second in memory and with the durable SQLite store (WAL, hash chain).

The same pre-generated stream (accepted, no-op and rejected commands, the campaign mix) is replayed in each mode.
Numbers are written to /tmp/qmp_kernel_stats/bench.json and are specific to this sandbox (2 vCPU, overlay FS).
"""
import copy
import json
import os
import time

from kit import *  # noqa: F401,F403
from workload import drive
from qmp.kernel.core import Kernel, Rejection, canon, new_state
from qmp.kernel.store import Store, verify_chain

N = int(os.environ.get("KERNEL_BENCH_CMDS", "20000"))
OUT = {}


def stream():
    s, cmds = new_state(ROOT), []

    def submit(cmd):
        r = Kernel.apply(s, cmd)
        cmds.append((cmd, not isinstance(r, Rejection) and bool(r)))
        return r
    for _ in drive(777, submit, lambda: s, N):
        pass
    return cmds


CMDS = stream()
ACCEPTED = [c_ for c_, ok in CMDS if ok]


def timed(fn):
    t0 = time.perf_counter()
    fn()
    return time.perf_counter() - t0


def test_bench_in_memory():
    def run(cmds):
        s = new_state(ROOT)
        for c_ in cmds:
            Kernel.apply(s, c_)
    t_all = timed(lambda: run([c_ for c_, _ in CMDS]))
    t_acc = timed(lambda: run(ACCEPTED))
    s = new_state(ROOT)
    for c_ in ACCEPTED:
        Kernel.apply(s, c_)
    t_handle = timed(lambda: [Kernel.handle(s, c_) for c_, _ in CMDS[:5000]])  # pure validation against a big state
    OUT["in_memory"] = {"commands": len(CMDS), "accepted": len(ACCEPTED), "cmds_per_s_all": round(len(CMDS) / t_all),
                        "cmds_per_s_accepted_only": round(len(ACCEPTED) / t_acc),
                        "handle_only_per_s": round(5000 / t_handle), "final_actions": len(s["actions"])}
    assert OUT["in_memory"]["cmds_per_s_all"] > 2000


def durable(tmp_path, sync, cmds):
    st = Store(str(tmp_path / f"b-{sync}.db"), sync=sync.split("-")[0])
    t = timed(lambda: [st.submit(c_) for c_ in cmds])
    n = st.seq
    st.close()
    return t, n


def test_bench_durable_sqlite(tmp_path):
    res = {}
    for sync in ("FULL", "NORMAL"):
        t_all, n_ev = durable(tmp_path, sync, [c_ for c_, _ in CMDS])
        t_acc, n_acc = durable(tmp_path, sync + "-acc", ACCEPTED)  # every command commits a transaction
        res[sync] = {"commands": len(CMDS), "events": n_ev, "seconds": round(t_all, 2),
                     "cmds_per_s_all": round(len(CMDS) / t_all), "events_per_s": round(n_ev / t_all),
                     "commits_per_s_accepted_only": round(len(ACCEPTED) / t_acc)}
    ok, n, why = verify_chain(str(tmp_path / "b-FULL.db"))
    t_v = timed(lambda: verify_chain(str(tmp_path / "b-FULL.db")))
    res["verify_chain"] = {"events": n, "seconds": round(t_v, 2), "events_per_s": round(n / t_v)}
    res["size_bytes"] = os.path.getsize(str(tmp_path / "b-FULL.db"))
    res["bytes_per_event"] = round(res["size_bytes"] / max(n, 1))
    OUT["durable"] = res
    assert ok and res["FULL"]["cmds_per_s_all"] > 200


def test_zz_dump_bench():
    if "in_memory" in OUT and "durable" in OUT:
        OUT["durable"]["overhead_vs_memory_FULL"] = round(OUT["in_memory"]["cmds_per_s_all"] / OUT["durable"]["FULL"]["cmds_per_s_all"], 1)
    os.makedirs("/tmp/qmp_kernel_stats", exist_ok=True)
    with open("/tmp/qmp_kernel_stats/bench.json", "w") as f:
        json.dump(OUT, f, indent=1, sort_keys=True)
    print("BENCH", json.dumps(OUT))
