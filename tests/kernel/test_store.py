"""K7: durable log, hash chain, tamper detection, recovery, deterministic replay, optimistic head check."""
import sqlite3

import pytest

from kit import *  # noqa: F401,F403
from qmp.kernel.core import Kernel, Rejection, canon
from qmp.kernel.store import ChainError, Store, replay_commands, verify_chain


def mk(tmp_path, name="k.db", **kw):
    st = Store(str(tmp_path / name), **kw)
    for cmd in setup_cmds():
        r = st.submit(cmd)
        assert not isinstance(r, Rejection), (cmd, r)
    return st


def workload(st):
    for cmd in (propose("a1"), admit("a1"), dispatch("a1"), report("a1"), settle("a1", {"usd_u": 12}),
                propose("a2"), admit("a2"), dispatch("a2", holder="w2"), propose("a3", provider="pu"), admit("a3")):
        r = st.submit(cmd)
        assert not isinstance(r, Rejection), (cmd, r)


def test_wal_mode_chain_and_rejections_not_logged(tmp_path):
    st = mk(tmp_path)
    assert st.db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    n = st.seq
    r = st.submit(propose("a1", provider="nope"))
    assert isinstance(r, Rejection) and st.seq == n
    assert st.submit(propose("a1")) and st.submit(propose("a1")) == []  # no-op not logged
    ok, cnt, why = verify_chain(st.path)
    assert ok and cnt == st.seq == n + 1 and why is None


def test_multi_event_command_shares_cid_and_commands_roundtrip(tmp_path):
    st = mk(tmp_path)
    workload(st)
    st.submit(propose("big"))
    st.submit(admit("big"))
    st.submit(dispatch("big"))
    st.submit(report("big", h="hb"))
    r = st.submit(settle("big", {"usd_u": 500}))
    assert len(r) == 2 and r[1]["e"] == "BoundViolation"
    rows = st.db.execute("SELECT cid, cmd IS NOT NULL FROM log ORDER BY seq DESC LIMIT 2").fetchall()
    assert rows[0][0] == rows[1][0] and rows[1][1] == 1 and rows[0][1] == 0
    assert sum(len(e) for _, e in st.commands()) == st.seq


@pytest.mark.parametrize("attack", ["edit_event", "edit_cmd", "delete_middle", "delete_tail_ok", "swap", "relink", "insert_gap"])
def test_verify_chain_detects_tampering(tmp_path, attack):
    st = mk(tmp_path)
    workload(st)
    path, n = st.path, st.seq
    st.close()
    raw = sqlite3.connect(path)
    with pytest.raises(sqlite3.DatabaseError):  # the append-only triggers stop casual edits
        raw.execute("UPDATE log SET ev='{}' WHERE seq=5")
    raw.execute("DROP TRIGGER log_no_update")
    raw.execute("DROP TRIGGER log_no_delete")
    if attack == "edit_event":
        raw.execute("UPDATE log SET ev=replace(ev,'1000','9999') WHERE seq=(SELECT min(seq) FROM log WHERE ev LIKE '%1000%')")
    elif attack == "edit_cmd":
        raw.execute("UPDATE log SET cmd=replace(cmd,'a1','zz') WHERE cmd LIKE '%\"a1\"%' AND seq=(SELECT min(seq) FROM log WHERE cmd LIKE '%\"a1\"%')")
    elif attack == "delete_middle":
        raw.execute("DELETE FROM log WHERE seq=7")
    elif attack == "delete_tail_ok":  # truncating the tail is a prefix of a valid chain (detectable only by an external head)
        raw.execute("DELETE FROM log WHERE seq>?", (n - 2,))
    elif attack == "swap":
        raw.execute("UPDATE log SET seq=-1 WHERE seq=6")
        raw.execute("UPDATE log SET seq=6 WHERE seq=7")
        raw.execute("UPDATE log SET seq=7 WHERE seq=-1")
    elif attack == "relink":
        raw.execute("UPDATE log SET prev='x' WHERE seq=9")
    elif attack == "insert_gap":
        raw.execute("UPDATE log SET seq=seq+1000 WHERE seq>10")
    raw.commit()
    raw.close()
    ok, cnt, why = verify_chain(path)
    if attack == "delete_tail_ok":
        assert ok and cnt == n - 2  # documented limitation: anchor the head hash externally
    else:
        assert not ok and why, attack
        with pytest.raises(ChainError):
            Store.recover(path)


def test_recover_turns_dispatched_into_reconciling_with_liability_and_is_idempotent(tmp_path):
    st = mk(tmp_path)
    workload(st)  # a2 DISPATCHED (pa), a3 ADMITTED on unbounded pu, a1 SETTLED
    before = canon(st.state["projects"][P]["confirmed"])
    st.close()
    rec = Store.recover(str(tmp_path / "k.db"))
    a2 = rec.state["actions"]["a2"]
    assert a2["status"] == "RECONCILING" and a2["liab"] == {"usd_u": 100} and a2["reserved"] == {}
    assert rec.state["actions"]["a1"]["status"] == "SETTLED"
    assert rec.state["actions"]["a3"]["status"] == "ADMITTED" and rec.state["actions"]["a3"]["reserved"] == {"usd_u": 100}
    assert canon(rec.state["projects"][P]["confirmed"]) == before
    assert rec.state["projects"][P]["providers"]["pa"]["in_use"] == 1  # unknown outcome: slot still held
    assert not Kernel.audit(rec.state)
    h = Kernel.state_hash(rec.state)
    rec.close()
    again = Store.recover(str(tmp_path / "k.db"))  # repeated recovery changes nothing
    assert Kernel.state_hash(again.state) == h
    again.submit(reconcile("a2", {"usd_u": 20}))
    assert again.state["projects"][P]["liability"] == {} and not Kernel.audit(again.state)


def test_recover_unbounded_dispatched_freezes_provider(tmp_path):
    st = mk(tmp_path)
    for cmd in (propose("u1", provider="pu"), admit("u1"), dispatch("u1")):
        st.submit(cmd)
    st.close()
    rec = Store.recover(str(tmp_path / "k.db"))
    assert rec.state["projects"][P]["providers"]["pu"]["frozen"] == "UNBOUNDED_LIABILITY"
    assert isinstance(rec.submit(propose("u2", provider="pu")), list)
    assert isinstance(rec.submit(admit("u2")), Rejection)


def test_deterministic_replay_reproduces_events_and_state_hash(tmp_path):
    st = mk(tmp_path)
    workload(st)
    st.close()
    rec = Store.recover(str(tmp_path / "k.db"))  # includes the system recovery command
    h = Kernel.state_hash(rec.state)
    rec.close()
    h2, n = replay_commands(str(tmp_path / "k.db"))
    assert h2 == h and n > 10


def test_stale_writer_reloads_tail_before_appending(tmp_path):
    a = mk(tmp_path)
    b = Store(a.path)  # second writer, folded up to the same head
    assert b.seq == a.seq
    a.submit(propose("a1"))
    a.submit(admit("a1"))
    # b has not folded a's commits; its command must be validated against the *current* log
    r = b.submit(propose("a1", intent="i2"))
    assert isinstance(r, Rejection) and r.code == "DUPLICATE_ACTION"
    assert b.seq == a.seq and b.state["actions"]["a1"]["status"] == "ADMITTED"
    b.submit(propose("a2"))
    b.submit(admit("a2"))
    a.submit(propose("a3"))
    assert verify_chain(a.path)[0]
    a.refresh()
    assert a.state["projects"][P]["reserved"] == {"usd_u": 200}


def test_wrong_root_is_refused(tmp_path):
    mk(tmp_path).close()
    with pytest.raises(ChainError):
        Store(str(tmp_path / "k.db"), root="mallory")


def test_swapping_the_root_principal_in_meta_breaks_chain_verification(tmp_path):
    st = mk(tmp_path)
    workload(st)
    path = st.path
    st.close()
    raw = sqlite3.connect(path)
    raw.execute("UPDATE meta SET v='mallory' WHERE k='root'")  # meta is not append-only, the chain must notice
    raw.commit()
    raw.close()
    ok, _, why = verify_chain(path)
    assert not ok and "hash mismatch at seq 1" in why
