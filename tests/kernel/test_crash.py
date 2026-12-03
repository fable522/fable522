"""I09: crash recovery. SIGKILL a worker at random times and at exact transaction boundaries, inject exceptions at
every boundary, then recover in a fresh process and compare the surviving log to an in-memory model run of the
very same deterministic workload."""
import json
import os
import random
import signal
import subprocess
import sys
import time
from collections import Counter

import pytest

from kit import *  # noqa: F401,F403
from workload import INIT, drive
from qmp.kernel.core import Kernel, Rejection, canon, new_state, sha, vadd
from qmp.kernel.store import Store, replay_commands, verify_chain

HERE = os.path.dirname(__file__)
PY = sys.executable
N_CMDS = 4000
RANDOM_KILLS = int(os.environ.get("KERNEL_CRASH_RANDOM_KILLS", "200"))
POINT_REPS = int(os.environ.get("KERNEL_CRASH_POINT_REPS", "12"))
EXC_POSITIONS = int(os.environ.get("KERNEL_CRASH_EXC_POSITIONS", "12"))
POINTS = ["before_begin", "after_begin", "after_handle", "after_insert_0", "after_insert_1", "before_commit", "after_commit"]
STATS = Counter()
_MODEL = {}


def model(seed, upto=None):
    """In-memory run of the same deterministic workload -> (state after `upto` submissions, per-submission events)."""
    key = (seed, upto)
    if key in _MODEL:
        return _MODEL[key]
    s, per = new_state(ROOT), []

    def submit(cmd):
        r = Kernel.apply(s, cmd)
        per.append([] if isinstance(r, Rejection) else r)
        return r
    for i, _ in drive(seed, submit, lambda: s, N_CMDS):
        if upto is not None and i == upto:
            break
    if upto is None:
        _MODEL[key] = (s, per)
    return s, per


def cum_counts(per):
    c, t = [0], 0
    for e in per:
        t += len(e)
        c.append(t)
    return c  # c[j] = number of events after the first j submissions


def obligations_preserved(m, r):
    """Everything the model state owed must still be owed after recovery (DISPATCHED -> RECONCILING w/ liability)."""
    assert set(m["actions"]) == set(r["actions"])
    for aid, ma in m["actions"].items():
        ra = r["actions"][aid]
        if ma["status"] == "DISPATCHED":
            assert ra["status"] == "RECONCILING", aid
            assert ra["liab"] == ma["reserved"] and ra["reserved"] == {}, aid
            assert ra["lease"]["gen"] == ma["lease"]["gen"] and ra["lease"]["snap"] == ma["lease"]["snap"], aid
            assert ra["slot"] == ma["slot"] and ra["lease"]["holder"] == ma["lease"]["holder"], aid
        else:
            for f in ("status", "reserved", "liab", "confirmed", "fin", "slot", "published", "reports", "lease", "conflicts"):
                assert ra[f] == ma[f], (aid, f)
    for pj, mp_ in m["projects"].items():
        rp = r["projects"][pj]
        assert rp["confirmed"] == mp_["confirmed"] and rp["fin"] == mp_["fin"] and rp["limits"] == mp_["limits"]
        assert vadd(rp["reserved"], rp["liability"]) == vadd(mp_["reserved"], mp_["liability"])
        assert rp["progress"] == mp_["progress"] and rp["violations"] == mp_["violations"]
    for k in ("published", "versions", "artifacts", "intents", "claims", "caps", "principals", "clock"):
        assert r[k] == m[k], k


def fresh_recover(path):
    p = subprocess.run([PY, os.path.join(HERE, "crash_recover.py"), path], capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout.strip().splitlines()[-1])


def verify_recovery(seed, path, acks, expect_committed=None):
    """All crash assertions for one dead worker. -> number of in-flight dispatches that became liabilities."""
    out = fresh_recover(path)
    ok, n, why = out["chain"]
    assert ok, why  # hash chain intact after the crash
    s_full, per = model(seed)
    cum = cum_counts(per)
    assert n in cum, f"committed event count {n} is not a command boundary: partial command committed"
    j = cum.index(n)  # submissions without events leave no trace, so any j with cum[j] == n gives the same state
    last = max(acks) if acks else 0
    assert n >= cum[last], f"an acknowledged command was lost ({n} events committed, {cum[last]} acknowledged)"
    assert n <= cum[min(last + 1, len(per))], "more than one unacknowledged command was committed"
    if expect_committed is not None:
        assert n == cum[expect_committed], f"boundary kill: expected {cum[expect_committed]} events, found {n}"
    rows_sha = sha("\n".join(canon(e) for ev in per[:j] for e in ev))
    assert out["events_sha"] == rows_sha, "recovered events differ from the model's event stream"
    s_j, _ = model(seed, upto=j)
    assert canon(out["plain"]) == canon(s_j), "plain replay state != model state"
    obligations_preserved(s_j, out["recovered"])
    assert out["audit"] == [], out["audit"]
    assert out["replay_hash"] == out["state_hash"], "command replay is not deterministic"
    return sum(1 for a in s_j["actions"].values() if a["status"] == "DISPATCHED")


def spawn(path, seed, env=None):
    e = dict(os.environ, **(env or {}))
    return subprocess.Popen([PY, os.path.join(HERE, "crash_worker.py"), path, str(seed), str(N_CMDS)],
                            stdout=subprocess.PIPE, env=e)


def read_acks(p):
    out = p.stdout.read().split()
    return [int(x) for x in out if x.isdigit()], b"done" in out


@pytest.mark.parametrize("seed_block", range(4))
def test_sigkill_at_random_times(tmp_path, seed_block):
    per_block, kills, k = RANDOM_KILLS // 4, 0, 0
    rng = random.Random(1000 + seed_block)
    while kills < per_block and k < per_block * 6:  # count only runs that were really killed mid-flight
        seed = 5000 + seed_block * 1000 + k
        path = str(tmp_path / f"k{k}.db")
        k += 1
        p = spawn(path, seed)
        assert p.stdout.readline().strip() == b"ready"
        time.sleep(rng.uniform(0.0, 0.2))
        killed = p.poll() is None
        if killed:
            p.send_signal(signal.SIGKILL)
        acks, done = read_acks(p)
        p.wait()
        really = killed and not done
        kills += really
        STATS["random_kills" if really else "finished_before_kill"] += 1
        STATS["in_flight_dispatches_recovered"] += verify_recovery(seed, path, acks)
        STATS["acked_commands_checked"] += len(acks)
        os.remove(path)
    assert kills == per_block


def pick_nth(rng, per, point):
    """Choose the n-th hit of `point`; return (n, number of submissions that must be committed afterwards)."""
    if point in ("before_begin", "after_begin", "after_handle"):  # fires for every submission, even rejected ones
        nth = rng.randint(1, min(len(per), 400))
        return nth, nth - 1
    need = 2 if point == "after_insert_1" else 1  # after_insert_<i> fires only for commands with > i events
    hits = [i for i, e in enumerate(per) if len(e) >= need]
    nth = rng.randint(1, min(len(hits), 150))
    return nth, hits[nth - 1] + (1 if point == "after_commit" else 0)


@pytest.mark.parametrize("point", POINTS)
def test_sigkill_at_exact_transaction_boundaries(tmp_path, point):
    rng = random.Random(sum(map(ord, point)))
    for k in range(POINT_REPS):
        seed = 9000 + k
        _, per = model(seed)
        nth, expect = pick_nth(rng, per, point)
        path = str(tmp_path / f"b{k}.db")
        p = spawn(path, seed, {"QMP_KILL_POINT": point, "QMP_KILL_N": str(nth)})
        acks, done = read_acks(p)
        p.wait()
        assert p.returncode == -signal.SIGKILL and not done, f"{point}#{nth} did not fire (rc={p.returncode})"
        STATS[f"boundary:{point}"] += 1
        STATS["in_flight_dispatches_recovered"] += verify_recovery(seed, path, acks, expect_committed=expect)
        os.remove(path)


class Injected(Exception):
    pass


@pytest.mark.parametrize("point", POINTS)
def test_exception_injected_at_every_transaction_boundary(tmp_path, point):
    """In-process variant: the exception unwinds through submit(); the DB must hold all or none of the command."""
    rng = random.Random(77)
    for k in range(EXC_POSITIONS):
        seed = 3000 + k
        _, per = model(seed)
        nth, expect = pick_nth(rng, per, point)
        path = str(tmp_path / f"e{k}.db")
        seen = Counter()

        def hook(p):
            if p == point:
                seen[p] += 1
                if seen[p] == nth:
                    raise Injected(p)
        st = Store(path, hook=hook)
        acks, raised = [], False
        try:
            for i, _ in drive(seed, st.submit, lambda: st.state, N_CMDS):
                acks.append(i)
        except Injected:
            raised = True
        assert raised
        st.close()
        # after_commit raises after the commit: the command is durable although the caller never got an ack
        acked = acks if point != "after_commit" else acks + [expect]
        STATS[f"exception:{point}"] += 1
        STATS["in_flight_dispatches_recovered"] += verify_recovery(seed, path, acked, expect_committed=expect)
        # the dead store object left no half-written transaction behind: a new writer proceeds normally
        again = Store(path)
        base = cum_counts(per)[expect]
        extra = [json.loads(r[0]) for r in again.db.execute("SELECT ev FROM log WHERE seq > ? ORDER BY seq", (base,))]
        assert all(e["e"] == "Ambiguous" and e["reason"] == "crash_recovery" for e in extra), extra  # only recovery
        assert again.submit(tick(again.state["clock"] + 1))  # the log accepts new writers
        again.close()
        os.remove(path)


def test_zz_dump_stats():
    os.makedirs("/tmp/qmp_kernel_stats", exist_ok=True)
    with open("/tmp/qmp_kernel_stats/crash.json", "w") as f:
        json.dump(dict(STATS), f, indent=1, sort_keys=True)
    print("CRASH", dict(STATS))
