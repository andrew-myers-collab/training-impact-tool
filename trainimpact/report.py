"""Render results as text, json, or markdown."""
import json


def fdict(f):
    return {"file": f.file, "row": f.row, "id": f.id, "severity": f.sev, "message": f.msg}


def ftext(f):
    return f"{f.file}:{f.row}: {f.id} {f.sev} {f.msg}"


def counts(findings):
    return {s.lower(): sum(1 for f in findings if f.sev == s) for s in ("ERROR", "WARN", "INFO")}


def md_table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out


def dump(obj):
    return json.dumps(obj, indent=2)


def check_out(fmt, findings):
    c = counts(findings)
    if fmt == "json":
        return dump({"findings": [fdict(f) for f in findings], "summary": c})
    summary = f"{c['error']} error(s), {c['warn']} warning(s), {c['info']} info"
    if fmt == "md":
        rows = [(f.file, f.row, f.id, f.sev, f.msg) for f in findings]
        return "\n".join(["## Check", ""] + md_table(["File", "Row", "ID", "Severity", "Message"], rows)
                         + ["", summary])
    return "\n".join([ftext(f) for f in findings] + [summary])


def impact_out(fmt, r):
    must = [p for p in r["people"] if p["status"] == "MUST_RETRAIN"]
    done = len(r["people"]) - len(must)
    if fmt == "json":
        return dump({
            "change": {k: r[k] for k in ("doc_id", "new_rev", "change_type", "effective", "train_by")},
            "roles": r["roles"], "must_retrain": must,
            "already_trained": [p for p in r["people"] if p["status"] != "MUST_RETRAIN"],
            "counts": {"must_retrain": len(must), "already_trained": done, "affected": len(r["people"])},
            "findings": [fdict(f) for f in r["findings"]],
        })
    head = (f"Change {r['doc_id']} -> {r['new_rev']} ({r['change_type']}), "
            f"effective {r['effective']}, train by {r['train_by']}")
    roles = ", ".join(f"{x['role']} ({x['people']})" for x in r["roles"]) or "none"
    total = f"MUST_RETRAIN {len(must)} of {len(r['people'])} people"

    def last(p):
        return f"last trained rev {p['last_revision']} {p['last_trained']}".rstrip() if p["last_revision"] else "never trained"

    if fmt == "md":
        rows = [(p["person_id"], p["name"], ", ".join(p["roles"]), last(p)) for p in must]
        return "\n".join([f"## {head}", "", f"Affected roles: {roles}", "", f"**{total}**", ""]
                         + md_table(["Person", "Name", "Roles", "Last training"], rows)
                         + ["", f"ALREADY_TRAINED {done}"] + [""] + [f"- {ftext(f)}" for f in r["findings"]])
    lines = [head, f"Affected roles: {roles}", total]
    lines += [f"  {p['person_id']}  {', '.join(p['roles']):<12}  {last(p)}" for p in must]
    lines.append(f"ALREADY_TRAINED {done}")
    return "\n".join(lines + [ftext(f) for f in r["findings"]])


def gaps_out(fmt, today, gap_list, findings):
    over = sum(1 for g in gap_list if g["days_late"] > 0)
    line = f"Open gaps (today {today}): {len(gap_list)}, of which {over} overdue"
    if fmt == "json":
        return dump({"today": str(today), "open": len(gap_list), "overdue": over,
                     "gaps": gap_list, "findings": [fdict(f) for f in findings]})
    if fmt == "md":
        rows = [(g["person_id"], g["name"], g["doc_id"], g["kind"], g["have_revision"] or "-",
                 g["need_revision"], g["days_late"]) for g in gap_list]
        return "\n".join(["## Gaps", "", line, ""] + md_table(
            ["Person", "Name", "Document", "Kind", "Has", "Needs", "Days late"], rows))
    return "\n".join([line] + [ftext(f) for f in findings])
