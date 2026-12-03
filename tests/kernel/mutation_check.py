"""Manual mutation analysis (not collected by pytest): inject one defect at a time into a COPY of the kernel and see
which test suites notice. Usage: python tests/kernel/mutation_check.py [name ...]. Writes
/tmp/qmp_kernel_stats/mutants.json. A surviving mutant is a hole in the tests (or an equivalent mutant)."""
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, "..", ".."))
SUITES = os.environ.get("MUT_SUITES", "test_core.py,test_regressions.py,test_store.py,test_stateful.py,test_campaign.py,test_concurrency.py").split(",")
ENV = dict(os.environ, KERNEL_STATEFUL_EXAMPLES="400", KERNEL_CAMPAIGN_N="3000", KERNEL_NO_SHRINK="1", PYTHONDONTWRITEBYTECODE="1", KERNEL_CRASH_RANDOM_KILLS="8", KERNEL_CRASH_POINT_REPS="4", KERNEL_CRASH_EXC_POSITIONS="4")

M = {  # name: (file, [(old, new), ...])
    "clip_over_invoice": ("core.py", [('"release": bound, "actual": actual,', '"release": bound, "actual": {u: min(x, bound.get(u, 0)) for u, x in actual.items()},')]),
    "no_finishing_reserve": ("core.py", [('fin, consume = a["needs_ver"], {}', 'fin, consume = {}, {}')]),
    "skip_snapshot_check": ("core.py", [('if s["versions"][f"{P[\'id\']}/{obj}"]["n"] != n:', 'if False:')]),
    "preempt_frees_slot": ("core.py", [('    a["cancel"] = True\n    a["lease"]["live"] = False', '    a["cancel"] = True\n    a["lease"]["live"] = False\n    _free_slot(s, a)')]),
    "ambiguous_drops_liability": ("core.py", [('    P["liability"] = vadd(P["liability"], e["moved"])\n    if a["lease"]:', '    if a["lease"]:')]),
    "promote_ignores_family": ("core.py", [('(not cl["contract"]["fam"] or (r["family"] and r["family"] not in fams))', 'True')]),
    "admit_ignores_provider_freeze": ("core.py", [('_need(not pv["frozen"], "PROVIDER_FROZEN", pv["frozen"])', 'pass')]),
    "admit_ignores_project_freeze": ("core.py", [('_need(not P["frozen"], "PROJECT_FROZEN", P["frozen"])', 'pass')]),
    "fixed_35pct_on_stop": ("core.py", [('        actual, ev = _vec(c[field], field), _str(c, "evidence")\n        if a["settled"]:', '        actual, ev = _vec(c[field], field), _str(c, "evidence")\n        if name == "confirm_stopped":\n            actual = {u: x * 35 // 100 for u, x in a["reserved"].items()}\n        if a["settled"]:')]),
    "inequality_ignores_floor": ("core.py", [('total = vadd(vadd(_held(P), draw), _floor_rem(P, a["branch"] if elig else None, basis if elig else None))', 'total = vadd(_held(P), draw)')]),
    "management_uses_floor": ("core.py", [('elig = a["kind"] == "work" and a["branch"] in P["branches"]', 'elig = a["branch"] in P["branches"]')]),
    "skip_envelope": ("core.py", [('    if cap["envelope"] is not None:\n        _need(vle(draw, vadd(cap["envelope"], cap["used"], -1)), "ENVELOPE_EXCEEDED")', '    pass')]),
    "envelope_not_cumulative": ("core.py", [('    cap["used"] = vadd(cap["used"], e["draw"])\n', '')]),
    "progress_on_stale": ("core.py", [('    a["reports"][e["rk"]] = {"hash": e["hash"], "disp": e["disp"], "why": e["why"]}', '    a["reports"][e["rk"]] = {"hash": e["hash"], "disp": e["disp"], "why": e["why"]}\n    _p = s["projects"][a["project"]]["progress"]\n    _p[a["branch"]] = _p.get(a["branch"], 0) + 1')]),
    "no_conflict_dedupe": ("core.py", [('if a["reports"][rk]["hash"] == h or {"rk": rk, "hash": h} in a["conflicts"]:', 'if a["reports"][rk]["hash"] == h:')]),
    "no_refin_on_cancel": ("core.py", [('P["fin"] = vadd(vadd(P["fin"], e["fin"], -1), e["refin"])', 'P["fin"] = vadd(P["fin"], e["fin"], -1)'), ('    if e["refin"]:  # a never-sent', '    if False:  # a never-sent')]),
    "double_reserve_on_readmit": ("core.py", [('    if a["status"] == "ADMITTED":\n        return []  # duplicate admit never double-reserves\n    _need(a["status"] == "PROPOSED", "BAD_STATE", a["status"])\n    pv', '    _need(a["status"] in ("PROPOSED", "ADMITTED"), "BAD_STATE", a["status"])\n    pv')]),
    "expire_ignores_clock": ("core.py", [('_need(s["clock"] >= a["lease"]["expiry"], "NOT_EXPIRED")', 'pass')]),
    "holder_not_checked": ("core.py", [('if pr != L["holder"]:\n        why.append("NOT_HOLDER")', 'if False:\n        why.append("NOT_HOLDER")')]),
    "lease_expiry_ignored_on_report": ("core.py", [('if s["clock"] >= L["expiry"]:\n        why.append("LEASE_EXPIRED")', 'if False:\n        why.append("LEASE_EXPIRED")')]),
    "unbounded_not_frozen": ("core.py", [('pv["frozen"] = pv["frozen"] or "UNBOUNDED_LIABILITY"', 'pass')]),
    "float_amounts_accepted": ("core.py", [('type(x) is int and 0 <= x <= MAXAMT', 'isinstance(x, (int, float)) and 0 <= x <= MAXAMT')]),
    "artifact_not_bound_to_version": ("core.py", [('_need(A is not None and A["snap"].get(f"claim:{claim}") == ver, "ARTIFACT_UNBOUND", art)', '_need(A is not None, "ARTIFACT_UNBOUND", art)')]),
    "author_can_self_verify": ("core.py", [('authors = {v["author"], A["author"]}', 'authors = set()')]),
    "slot_not_freed_on_report": ("core.py", [('        L["live"], a["slot"]', 'XX')]) if False else ("core.py", [('        a["lease"]["live"] = False\n        _free_slot(s, a)\n        if a["status"] == "DISPATCHED":', '        a["lease"]["live"] = False\n        if a["status"] == "DISPATCHED":')]),
    "bound_violation_not_frozen": ("core.py", [('    P["frozen"] = P["frozen"] or "BOUND_VIOLATION"\n', '')]),
    "reserve_not_released_on_unpublished_reconcile": ("core.py", [('(name != "confirm_stopped" and a["kind"]', '(name == "settle" and a["kind"]')]),
    "superseded_check_removed": ("core.py", [('if L["gen"] != s["intents"][a["ikey"]]["gen"]:\n        why.append("SUPERSEDED")', 'if False:\n        why.append("SUPERSEDED")')]),
    "chain_ignores_prev": ("store.py", [('if p != prev or h != _h(p, seq, cid, cmd, ev):', 'if h != _h(p, seq, cid, cmd, ev):')]),
    "head_check_skipped": ("store.py", [('if tuple(self._db_head()) != (self.seq, self.head):', 'if False:')]),
    "genesis_not_bound_to_root": ("store.py", [('return sha(f"qmp-kernel-genesis-v1:{root}")', 'return sha("qmp-kernel-genesis-v1")')]),
    "slots_lowered_below_in_use": ("core.py", [('_need(old is None or c["slots"] >= old["in_use"], "SLOTS_BELOW_IN_USE", name)', 'pass')]),
    "report_spam_uncapped": ("core.py", [('    _need(len(a["reports"]) < MAX_NOISE, "FLOOD", a["id"])', '    pass')]),
    "wal_off_commit_before_insert_done": ("store.py", [('            hk("before_commit")\n            db.execute("COMMIT")', '            hk("before_commit")\n            db.execute("COMMIT")\n            db.execute("BEGIN IMMEDIATE")\n            db.execute("DELETE FROM meta WHERE 0")')]) if False else ("store.py", [('                db.execute("INSERT INTO log VALUES(?,?,?,?,?,?)", (seq, cid, prev, cj if i == 0 else None, ej, h))\n                prev = h', '                db.execute("INSERT INTO log VALUES(?,?,?,?,?,?)", (seq, cid, prev, cj if i == 0 else None, ej, h))\n                if i == 0 and len(r) > 1:\n                    db.execute("COMMIT")\n                    db.execute("BEGIN IMMEDIATE")\n                prev = h')]),
}


def run(name, patches, fname):
    root = f"/tmp/mut/{name}"
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(f"{root}/qmp")
    shutil.copytree(f"{SRC}/qmp/kernel", f"{root}/qmp/kernel", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(f"{SRC}/tests/kernel", f"{root}/tests/kernel", ignore=shutil.ignore_patterns("__pycache__", ".hypothesis"))
    if patches:
        p = f"{root}/qmp/kernel/{fname}"
        t = open(p).read()
        for old, new in patches:
            assert t.count(old) == 1, f"{name}: pattern not unique/found: {old[:60]!r} ({t.count(old)})"
            t = t.replace(old, new)
        open(p, "w").write(t)
    killed = {}
    for suite in SUITES:
        r = subprocess.run([sys.executable, "-m", "pytest", f"tests/kernel/{suite}", "-x", "-q", "-p", "no:cacheprovider"],
                           cwd=root, env=ENV, capture_output=True, text=True, timeout=600)
        killed[suite] = r.returncode != 0
    shutil.rmtree(root, ignore_errors=True)
    return killed


if __name__ == "__main__":
    names = sys.argv[1:] or ["BASELINE"] + list(M)
    res = {}
    for n in names:
        t0 = time.time()
        fname, patches = M[n] if n != "BASELINE" else ("core.py", [])
        k = run(n, patches, fname)
        res[n] = {"killed_by": [s for s, v in k.items() if v], "seconds": round(time.time() - t0, 1)}
        print(n, res[n], flush=True)
    os.makedirs("/tmp/qmp_kernel_stats", exist_ok=True)
    with open("/tmp/qmp_kernel_stats/mutants.json", "w") as f:
        json.dump(res, f, indent=1, sort_keys=True)
    surv = [n for n, r in res.items() if n != "BASELINE" and not r["killed_by"]]
    print("SURVIVORS:", surv)
