"""Real multi-process concurrency: OS processes hammer one SQLite file through BEGIN IMMEDIATE transactions."""
import json
import multiprocessing as mp
import os
import time
from collections import Counter

import pytest

from kit import *  # noqa: F401,F403
import mp_worker
from workload import WORLD_CMDS
from qmp.kernel.core import Kernel, Rejection, canon, fold, load, new_state, vle
from qmp.kernel.store import Store, replay_commands, verify_chain

PROCS = int(os.environ.get("KERNEL_MP_PROCS", "6"))
STATS = {}


def seed_db(tmp_path, extra=()):
    path = str(tmp_path / "shared.db")
    st = Store(path)
    for cmd in [*WORLD_CMDS, *extra]:
        r = st.submit(cmd)
        assert not isinstance(r, Rejection), (cmd, r)
    st.close()
    return path


def run_procs(fn, argsets):
    """One real OS process per argset (spawned), released together by a barrier; returns results in argset order."""
    ctx = mp.get_context("spawn")
    barrier, q = ctx.Barrier(len(argsets)), ctx.Queue()
    procs = [ctx.Process(target=mp_worker.entry, args=(fn.__name__, a, barrier, q, i)) for i, a in enumerate(argsets)]
    for p in procs:
        p.start()
    out = dict(q.get(timeout=300) for _ in procs)
    for p in procs:
        p.join(60)
        assert p.exitcode == 0, p.exitcode
    return [out[i] for i in range(len(procs))]


def prefix_ledger_ok(path):
    """Replay the log command by command (a command's events commit atomically); the K3 inequality must hold
    after EVERY committed command while the project is not frozen."""
    st = Store(path)
    s, n = new_state(ROOT), 0
    for cmd, evs in st.commands():
        for e in evs:
            fold(s, e)
            n += 1
        for P_ in s["projects"].values():
            assert P_["frozen"] or vle(load(P_), P_["limits"]), f"inequality violated after event {n}"
    assert not Kernel.audit(s)
    st.close()
    return s, n


def test_concurrent_admit_hammer_respects_budget_and_never_double_reserves(tmp_path):
    n_actions, budget = 200, 5000
    props = [propose(f"a{i}", intent=f"i{i}", branch="b1", provider="pa") for i in range(n_actions)]
    path = seed_db(tmp_path, [adm("set_limits", limits={"usd_u": budget, "tokens": 1000}), *props])
    admits = [admit(f"a{i}") for i in range(n_actions)]
    t0 = time.time()
    raw = run_procs(mp_worker.hammer, [(path, 100 + p, admits) for p in range(PROCS)])
    results, reloads = [r for r, _ in raw], sum(k for _, k in raw)
    secs = time.time() - t0
    ok, n, why = verify_chain(path)
    assert ok, why
    st = Store(path)
    admitted = Counter(e["action"] for _, evs in st.commands() for e in evs if e["e"] == "Admitted")
    assert all(v == 1 for v in admitted.values()), "an action was reserved twice"
    assert len(admitted) == budget // 100  # exactly as many as fit; the floor is irrelevant (no exploratory branch)
    s = st.state
    assert s["projects"][P]["reserved"] == {"usd_u": budget}
    # every admission was acknowledged to exactly one process; everyone else saw no-op or INSUFFICIENT
    ack = Counter(i for r in results for i, o in r.items() if o == "ok")
    assert sum(ack.values()) == budget // 100 and all(v == 1 for v in ack.values())
    assert {o for r in results for o in r.values()} <= {"ok", "noop", "rej:INSUFFICIENT"}
    s2, nev = prefix_ledger_ok(path)
    assert Kernel.state_hash(s2) == Kernel.state_hash(s)
    replay_commands(path)
    STATS["admit_hammer"] = dict(processes=PROCS, attempts=PROCS * n_actions, admitted=budget // 100, events=nev, seconds=round(secs, 2), tail_reloads=reloads, winners_per_process=[sum(1 for o in r.values() if o == "ok") for r in results],
                                 outcomes=dict(Counter(o for r in results for o in r.values())))


def test_concurrent_duplicate_report_result_publishes_exactly_once(tmp_path):
    n = 12
    setup = []
    for i in range(n):
        setup += [propose(f"a{i}", intent=f"i{i}", provider="pw"), admit(f"a{i}"), dispatch(f"a{i}", holder="w1", ttl=1000)]
    path = seed_db(tmp_path, [adm("register_provider", provider="pw", max_charge={"usd_u": 1}, slots=64), *setup])
    # half of the processes send result X, half send a different result Y for the very same lease
    sets = [(path, 7 + p, [report(f"a{i}", h="X" if p % 2 == 0 else "Y") for i in range(n)]) for p in range(PROCS)]
    raw = run_procs(mp_worker.hammer, sets)
    results, reloads = [r for r, _ in raw], sum(k for _, k in raw)
    assert verify_chain(path)[0]
    st = Store(path)
    evs = [e for _, es in st.commands() for e in es]
    recv = Counter(e["action"] for e in evs if e["e"] == "ResultReceived")
    pub = Counter(e["action"] for e in evs if e["e"] == "ResultReceived" and e["disp"] == "PUBLISHED")
    assert set(recv) == {f"a{i}" for i in range(n)} and all(v == 1 for v in recv.values())
    assert all(v == 1 for v in pub.values()) and len(pub) == n
    conflicts = Counter(e["action"] for e in evs if e["e"] == "ResultConflict")
    assert all(v == 1 for v in conflicts.values())  # one recorded conflict per action (deduplicated), not one per retry
    s = st.state
    assert s["projects"][P]["progress"] == {"b1": n} and len(s["published"]) == n
    for i in range(n):  # the winner's hash is the one on the artifact; the loser is only a recorded conflict
        a = s["actions"][f"a{i}"]
        assert a["status"] == "RESULT_RECEIVED" and len(a["reports"]) == 1
    wins = Counter(o for r in results for o in r.values())
    prefix_ledger_ok(path)
    replay_commands(path)
    STATS["duplicate_report"] = dict(tail_reloads=reloads, processes=PROCS, leases=n, published=len(pub), conflicts=sum(conflicts.values()),
                                     outcomes=dict(wins))


def test_concurrent_mixed_chaos_keeps_chain_audit_and_replay_valid(tmp_path):
    path = seed_db(tmp_path)
    n = int(os.environ.get("KERNEL_MP_CHAOS_CMDS", "3000"))
    t0 = time.time()
    raw = run_procs(mp_worker.chaos, [(path, 31 + p, n, (p + 1) * 1_000_000) for p in range(PROCS)])
    tallies, reloads = [t for t, _ in raw], sum(k for _, k in raw)
    secs = time.time() - t0
    assert all("MUST_REJECT_ACCEPTED" not in t for t in tallies), tallies
    ok, nev, why = verify_chain(path)
    assert ok, why
    s, _ = prefix_ledger_ok(path)
    h, ncmd = replay_commands(path)
    assert h == Kernel.state_hash(s)
    total = Counter()
    for t in tallies:
        total.update(t)
    STATS["mixed_chaos"] = dict(tail_reloads=reloads, processes=PROCS, submitted=PROCS * n, committed_commands=ncmd, events=nev,
                                seconds=round(secs, 1), outcomes=dict(total))


def test_zz_dump_stats():
    os.makedirs("/tmp/qmp_kernel_stats", exist_ok=True)
    with open("/tmp/qmp_kernel_stats/concurrency.json", "w") as f:
        json.dump(STATS, f, indent=1, sort_keys=True)
    print("CONCURRENCY", STATS)
