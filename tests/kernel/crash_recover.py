"""Fresh-process recovery check. Usage: crash_recover.py DB. Prints one JSON line."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from qmp.kernel.core import Kernel, canon, sha  # noqa: E402
from qmp.kernel.store import Store, replay_commands, verify_chain  # noqa: E402

path = sys.argv[1]
ok, n, why = verify_chain(path)
out = {"chain": [ok, n, why]}
if ok:
    st = Store(path)  # plain replay of whatever survived
    rows = [r[0] for r in st.db.execute("SELECT ev FROM log ORDER BY seq")]
    out.update(events=len(rows), events_sha=sha("\n".join(rows)), plain=st.state)
    st.close()
    rec = Store.recover(path)  # replay + liabilities for in-flight dispatches
    out.update(recovered=rec.state, audit=Kernel.audit(rec.state), state_hash=Kernel.state_hash(rec.state))
    rec.close()
    h, ncmd = replay_commands(path)  # deterministic replay of the recorded commands (incl. the recovery command)
    out.update(replay_hash=h, replayed_commands=ncmd)
print(json.dumps(out))
