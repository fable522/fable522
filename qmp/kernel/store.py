"""Append-only SQLite event log with a SHA-256 hash chain (contract K7).

One command = one `BEGIN IMMEDIATE` transaction: verify the DB head equals the head we folded (reload the tail
otherwise), run the pure `handle`, append every event of the command, COMMIT, then fold locally.
Row hash = sha256(prev | seq | cid | cmd | event) over canonical JSON text, so commands are chained too.
"""
from __future__ import annotations

import json
import sqlite3

from .core import Kernel, Rejection, canon, new_state, sha

def genesis(root):  # the chain is anchored to the root principal: swapping it breaks verification
    return sha(f"qmp-kernel-genesis-v1:{root}")

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS log(seq INTEGER PRIMARY KEY, cid INTEGER NOT NULL, prev TEXT NOT NULL,
                               cmd TEXT, ev TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS log_no_update BEFORE UPDATE ON log BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER IF NOT EXISTS log_no_delete BEFORE DELETE ON log BEGIN SELECT RAISE(ABORT, 'append-only'); END;
"""


class ChainError(Exception):
    pass


def _h(prev, seq, cid, cmd, ev):
    return sha(f"{prev}\n{seq}\n{cid}\n{cmd or ''}\n{ev}")


def _connect(path, sync="FULL"):
    db = sqlite3.connect(path, isolation_level=None, timeout=120)  # autocommit; we issue BEGIN IMMEDIATE ourselves
    db.execute("PRAGMA journal_mode=WAL")
    db.execute(f"PRAGMA synchronous={sync}")
    return db


def _rows(db, after=0):
    return db.execute("SELECT seq, cid, prev, cmd, ev, hash FROM log WHERE seq > ? ORDER BY seq", (after,))


def verify_chain(path):
    """-> (ok, n_events, reason). Detects edited, deleted, reordered or re-linked rows and a gapped log."""
    db = sqlite3.connect(path, timeout=120)
    try:
        row = db.execute("SELECT v FROM meta WHERE k='root'").fetchone()
        prev, n = genesis(row[0] if row else ""), 0
        for seq, cid, p, cmd, ev, h in _rows(db):
            if seq != n + 1:
                return False, n, f"gap before seq {seq}"
            if p != prev or h != _h(p, seq, cid, cmd, ev):
                return False, n, f"hash mismatch at seq {seq}"
            try:
                json.loads(ev)
            except ValueError:
                return False, n, f"bad json at seq {seq}"
            prev, n = h, seq
        return True, n, None
    finally:
        db.close()


class Store:
    def __init__(self, path, root="root", sync="FULL", hook=None):
        self.path, self.root, self.hook, self.catchups = path, root, hook or (lambda point: None), 0
        self.db = _connect(path, sync)
        self.db.executescript(SCHEMA)
        self.db.execute("INSERT OR IGNORE INTO meta VALUES('root', ?)", (root,))
        if self.db.execute("SELECT v FROM meta WHERE k='root'").fetchone()[0] != root:
            raise ChainError("log belongs to a different root principal")
        self._reset()
        self._catch_up()

    def _reset(self):
        self.state, self.seq, self.head = new_state(self.root), 0, genesis(self.root)

    def _catch_up(self):
        """Fold every committed row we have not seen, verifying the chain as we go."""
        try:
            for seq, cid, p, cmd, ev, h in _rows(self.db, self.seq):
                if seq != self.seq + 1 or p != self.head or h != _h(p, seq, cid, cmd, ev):
                    raise ChainError(f"chain broken at seq {seq}")
                Kernel.fold(self.state, json.loads(ev))
                self.seq, self.head = seq, h
        except BaseException:
            self._reset()  # never keep a half-folded state
            raise

    refresh = _catch_up

    def _db_head(self):
        r = self.db.execute("SELECT seq, hash FROM log ORDER BY seq DESC LIMIT 1").fetchone()
        return r if r else (0, genesis(self.root))

    def submit(self, cmd):
        """Atomically validate + append one command. -> list of events (maybe []) or Rejection."""
        hk, db = self.hook, self.db
        hk("before_begin")
        db.execute("BEGIN IMMEDIATE")
        try:
            hk("after_begin")
            if tuple(self._db_head()) != (self.seq, self.head):  # another writer committed since we folded
                self.catchups += 1
                self._catch_up()
            r = Kernel.handle(self.state, cmd)
            hk("after_handle")
            if isinstance(r, Rejection) or not r:
                db.execute("ROLLBACK")
                return r
            cj, prev, cid = canon(cmd), self.head, self.seq + 1
            for i, e in enumerate(r):
                ej, seq = canon(e), cid + i
                h = _h(prev, seq, cid, cj if i == 0 else None, ej)
                db.execute("INSERT INTO log VALUES(?,?,?,?,?,?)", (seq, cid, prev, cj if i == 0 else None, ej, h))
                prev = h
                hk(f"after_insert_{i}")
            hk("before_commit")
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        for e in r:
            Kernel.fold(self.state, e)
        self.seq, self.head = cid + len(r) - 1, prev
        hk("after_commit")
        return r

    @classmethod
    def recover(cls, path, root="root", **kw):
        """Replay the log; actions DISPATCHED with unknown outcome become RECONCILING with their liability."""
        ok, n, why = verify_chain(path)
        if not ok:
            raise ChainError(f"refusing to recover a corrupt log: {why}")
        st = cls(path, root, **kw)
        st.submit({"type": "recover_ambiguous", "principal": root})
        return st

    def commands(self):
        """[(command, [events])] exactly as recorded, in order."""
        out = []
        for seq, cid, p, cmd, ev, h in _rows(self.db):
            if cmd is not None:
                out.append((json.loads(cmd), []))
            out[-1][1].append(json.loads(ev))
        return out

    def close(self):
        self.db.close()


def replay_commands(path, root="root"):
    """Re-handle the recorded commands from a fresh state: events must equal the log byte for byte.
    -> (state_hash, n_commands). Raises ChainError on any divergence."""
    st = Store(path, root)
    s, n = new_state(root), 0
    for cmd, evs in st.commands():
        r = Kernel.handle(s, cmd)
        if isinstance(r, Rejection) or [canon(e) for e in r] != [canon(e) for e in evs]:
            raise ChainError(f"replay diverged at command {n}")
        for e in r:
            Kernel.fold(s, e)
        n += 1
    h = Kernel.state_hash(s)
    if h != Kernel.state_hash(st.state):
        raise ChainError("replayed state differs from folded state")
    st.close()
    return h, n
