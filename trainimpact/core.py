"""Rules: impact, gaps, and data checks."""
from datetime import timedelta

from .data import Finding, UsageError
from .revs import compare

CHANGE_RANK = {"editorial": 0, "minor": 1, "major": 2}
RETRAIN_RANK = {"any": 0, "minor": 1, "major": 2}


def role_members(d):
    """Map role -> list of unique people, in file order."""
    out, seen = {}, set()
    for p in d.people:
        if p.pid in seen:
            continue
        seen.add(p.pid)
        for r in p.roles:
            out.setdefault(r, []).append(p)
    return out


def last_record(d, pid, doc_id):
    """Return the record with the highest revision, or None."""
    best = None
    for r in d.rec_index.get((pid, doc_id), []):
        if best is None or compare(r.rev, best.rev) == 1:
            best = r
    return best


def impact(d, doc_id, new_rev, change, effective, days):
    if doc_id not in d.register:
        raise UsageError(f"unknown document: {doc_id}")
    rank = CHANGE_RANK[change]
    role_row = {}  # affected role -> first matrix row that triggers it
    for m in d.matrix:
        if m.doc_id == doc_id and m.ok and rank >= RETRAIN_RANK[m.retrain]:
            role_row.setdefault(m.role, m.row)
    members = role_members(d)
    findings = [
        Finding(d.names["matrix"], row, "TRN020", "WARN", f"role {role} has no person")
        for role, row in role_row.items()
        if not members.get(role)
    ]
    people, seen = [], set()
    for p in sorted(d.people, key=lambda p: p.pid):
        if p.pid in seen:
            continue
        seen.add(p.pid)
        causes = [r for r in p.roles if r in role_row]
        if not causes:
            continue
        done = any(r.rev == new_rev for r in d.rec_index.get((p.pid, doc_id), []))
        last = last_record(d, p.pid, doc_id)
        people.append({
            "person_id": p.pid,
            "name": p.name,
            "roles": causes,
            "status": "ALREADY_TRAINED" if done else "MUST_RETRAIN",
            "last_revision": last.rev if last else "",
            "last_trained": last.date.isoformat() if last and last.date else "",
        })
    return {
        "doc_id": doc_id,
        "new_rev": new_rev,
        "change_type": change,
        "effective": effective.isoformat(),
        "train_by": (effective + timedelta(days=days)).isoformat(),
        "roles": [{"role": r, "people": len(members.get(r, []))} for r in role_row],
        "people": people,
        "findings": findings,
    }


def gaps(d, today, days, only_doc=None):
    """Return gap dicts for effective documents, sorted by document and person."""
    if only_doc and only_doc not in d.register:
        raise UsageError(f"unknown document: {only_doc}")
    members = role_members(d)
    out = []
    for doc in d.register.values():
        if doc.status != "effective" or doc.eff is None:
            continue
        if only_doc and doc.doc_id != only_doc:
            continue
        needed = {}  # person_id -> (Per, roles)
        for m in d.matrix:
            if m.doc_id == doc.doc_id:
                for p in members.get(m.role, []):
                    roles = needed.setdefault(p.pid, (p, []))[1]
                    if m.role not in roles:
                        roles.append(m.role)
        late = (today - (doc.eff + timedelta(days=days))).days
        for pid in sorted(needed):
            person, roles = needed[pid]
            have, current = None, False
            for r in d.rec_index.get((pid, doc.doc_id), []):
                c = compare(r.rev, doc.rev)
                if c is None:
                    continue  # TRN006 reports this record
                if c >= 0:
                    current = True
                elif have is None or compare(r.rev, have) == 1:
                    have = r.rev
            if current:
                continue
            out.append({
                "person_id": pid, "name": person.name, "doc_id": doc.doc_id,
                "roles": roles, "kind": "STALE" if have else "NEVER",
                "have_revision": have or "", "need_revision": doc.rev,
                "days_late": late, "row": person.row,
            })
    return out


def gap_findings(d, gap_list):
    out = []
    for g in gap_list:
        over = g["days_late"] > 0
        detail = f"needs rev {g['need_revision']}"
        if g["kind"] == "STALE":
            detail += f", has rev {g['have_revision']}"
        msg = f"{g['person_id']} {g['kind']} on {g['doc_id']} ({detail}); days late {g['days_late']}"
        out.append(Finding(d.names["people"], g["row"], "TRN010" if over else "TRN011",
                           "ERROR" if over else "WARN", msg))
    return out


def check(d, today, days):
    fs = list(d.findings)
    add = lambda kind, row, fid, sev, msg: fs.append(Finding(d.names[kind], row, fid, sev, msg))
    matrix_docs = {m.doc_id for m in d.matrix}
    matrix_roles = {m.role for m in d.matrix}
    for m in d.matrix:
        doc = d.register.get(m.doc_id)
        if doc is None:
            add("matrix", m.row, "TRN001", "ERROR", f"{m.doc_id} is not in the register")
        elif doc.status == "obsolete":
            add("matrix", m.row, "TRN008", "ERROR", f"{m.doc_id} is obsolete")
    for doc in d.register.values():
        if doc.status == "effective" and doc.doc_id not in matrix_docs:
            add("register", doc.row, "TRN002", "WARN", f"{doc.doc_id} is effective but no role must train")
    ids = set()
    for p in d.people:
        if p.pid in ids:
            add("people", p.row, "TRN009", "ERROR", f"duplicate person_id {p.pid}")
        ids.add(p.pid)
        if not p.roles:
            add("people", p.row, "TRN021", "WARN", f"{p.pid} has no roles")
        for r in p.roles:
            if r not in matrix_roles:
                add("people", p.row, "TRN003", "ERROR", f"{p.pid} has role {r}, which no matrix row uses")
    people_roles = {r for p in d.people for r in p.roles}
    first = {}
    for m in d.matrix:
        first.setdefault(m.role, m.row)
    for role, row in first.items():
        if role not in people_roles:
            add("matrix", row, "TRN020", "WARN", f"role {role} has no person")
    keys = set()
    for r in d.records:
        doc = d.register.get(r.doc_id)
        if r.pid not in ids:
            add("records", r.row, "TRN004", "ERROR", f"unknown person {r.pid}")
        if doc is None:
            add("records", r.row, "TRN004", "ERROR", f"unknown document {r.doc_id}")
        key = (r.pid, r.doc_id, r.rev)
        if key in keys:
            add("records", r.row, "TRN009", "ERROR", f"duplicate record {r.pid} {r.doc_id} rev {r.rev}")
        keys.add(key)
        if doc is None:
            continue
        c = compare(r.rev, doc.rev)
        if c is None:
            add("records", r.row, "TRN006", "ERROR",
                f"cannot compare revision {r.rev} with register revision {doc.rev}")
        elif c == 1:
            add("records", r.row, "TRN005", "ERROR",
                f"revision {r.rev} is later than register revision {doc.rev}")
        elif c == 0 and r.date and doc.eff and r.date < doc.eff:
            add("records", r.row, "TRN012", "INFO",
                f"{r.pid} trained {r.date} before {doc.doc_id} rev {doc.rev} was effective {doc.eff}")
    fs += gap_findings(d, gaps(d, today, days))
    order = {name: i for i, name in enumerate(d.names.values())}
    return sorted(fs, key=lambda f: (order.get(f.file, 9), f.row, f.id))
