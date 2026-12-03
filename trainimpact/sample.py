"""Write synthetic sample files. All people, documents, and ids are fake."""
import csv
import json
import os
from datetime import date, timedelta

DOCS = [
    ("SOP-1001", "Demo Label Inspection", "C", "effective", "2025-06-01"),
    ("SOP-1002", "Demo Packing Procedure", "B", "effective", "2026-02-10"),
    ("SOP-1003", "Demo Gauge Handling", "2", "effective", "2026-02-20"),
    ("WI-2001", "Demo Pallet Wrap Instruction", "B", "effective", "2025-11-01"),
    ("SOP-1004", "Demo Cleaning Procedure", "A", "draft", "2026-04-01"),
    ("SOP-0900", "Demo Legacy Storage", "B", "obsolete", "2024-01-15"),
]
ROLES = ["Packer", "Inspector", "Operator", "Supervisor", "Auditor"]

# (role, doc_id, retrain_on) for documents that people must train on.
MATRIX = [
    ("Packer", "SOP-1001", "minor"), ("Inspector", "SOP-1001", "any"),
    ("Operator", "SOP-1001", "major"), ("Supervisor", "SOP-1001", "major"),
    ("Auditor", "SOP-1001", "major"),
    ("Inspector", "SOP-1002", "any"), ("Supervisor", "SOP-1002", "minor"),
    ("Auditor", "SOP-1002", "any"),
    ("Operator", "SOP-1003", "any"), ("Supervisor", "SOP-1003", "major"),
    ("Packer", "WI-2001", "any"), ("Inspector", "WI-2001", "major"),
    ("Operator", "WI-2001", "minor"), ("Supervisor", "WI-2001", "major"),
    ("Auditor", "WI-2001", "major"),
]
# Planted rows: a draft document, the obsolete document, and a document missing from the register.
MATRIX += [(r, "SOP-1004", "") for r in ROLES]
MATRIX += [(r, "SOP-0900", "any") for r in ROLES]
MATRIX += [(r, "SOP-9999", "minor") for r in ROLES]

NAMES = ["Alex", "Blake", "Casey", "Drew", "Emery", "Finley", "Gray", "Harper", "Indigo", "Jules",
         "Kai", "Lane", "Morgan", "Nico", "Oakley", "Parker", "Quinn", "Reese", "Sage", "Tatum"]
PEOPLE = [(f"DEMO-P{i:03d}", f"{n} Demo", "") for i, n in enumerate(NAMES, 1)]
ROLE_OF = (["Packer"] * 6 + ["Inspector"] * 3 + ["Operator"] * 5 + ["Supervisor"] * 3
           + ["Trainee", "Operator", ""])
PEOPLE = [(pid, name, role) for (pid, name, _), role in zip(PEOPLE, ROLE_OF)]
PEOPLE[0] = (PEOPLE[0][0], PEOPLE[0][1], "Packer;Operator")  # the person with two roles

NEVER = {("DEMO-P008", "SOP-1002"), ("DEMO-P016", "SOP-1002"), ("DEMO-P013", "SOP-1003")}
STALE = {("DEMO-P007", "SOP-1002"): "A", ("DEMO-P012", "SOP-1003"): "1",
         ("DEMO-P005", "WI-2001"): "A"}  # the last one is overdue
PLANNED = {"doc_id": "SOP-1001", "new_rev": "D", "change_type": "minor", "today": "2026-03-01"}
EXPECTED_COUNTS = {"TRN001": 5, "TRN003": 1, "TRN004": 1, "TRN005": 1, "TRN007": 1, "TRN008": 5,
                   "TRN009": 1, "TRN010": 1, "TRN011": 5, "TRN012": 1, "TRN020": 1, "TRN021": 1}


def build_records():
    docs = {d[0]: d for d in DOCS}
    people = {p[0]: p[2].split(";") for p in PEOPLE}
    recs, seen = [], set()
    for role, doc_id, _ in MATRIX:
        doc = docs.get(doc_id)
        if not doc or doc[3] != "effective":
            continue
        for pid, roles in people.items():
            if role not in roles or (pid, doc_id) in seen or (pid, doc_id) in NEVER:
                continue
            seen.add((pid, doc_id))
            rev, eff = doc[2], date.fromisoformat(doc[4])
            if (pid, doc_id) in STALE:
                recs.append([pid, doc_id, STALE[(pid, doc_id)], "2025-09-15"])
            else:
                recs.append([pid, doc_id, rev, str(eff + timedelta(days=9))])
    by = {(r[0], r[1]): r for r in recs}
    by[("DEMO-P001", "SOP-1001")][2:] = ["D", "2026-02-15"]  # revision later than the register
    by[("DEMO-P004", "SOP-1001")][3] = "2025-05-20"  # trained before the effective date
    by[("DEMO-P014", "WI-2001")][3] = "2026-13-45"  # bad date
    recs.append(["DEMO-P006", "SOP-1001", "C", "2025-06-10"])  # duplicate record
    recs.append(["DEMO-P099", "SOP-1001", "C", "2025-06-12"])  # unknown person
    return recs


def write_csv(path, head, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def generate(out):
    os.makedirs(out, exist_ok=True)
    write_csv(os.path.join(out, "register.csv"),
              ["doc_id", "title", "revision", "status", "effective_date"], DOCS)
    write_csv(os.path.join(out, "matrix.csv"), ["role", "doc_id", "retrain_on"], MATRIX)
    write_csv(os.path.join(out, "people.csv"), ["person_id", "name", "roles"], PEOPLE)
    write_csv(os.path.join(out, "records.csv"),
              ["person_id", "doc_id", "revision", "trained_date"], build_records())
    planted = {
        "expected_ids": sorted(EXPECTED_COUNTS),
        "expected_counts": EXPECTED_COUNTS,
        "planned_change": PLANNED,
        "expected_demo": {"affected_roles": {"Packer": 6, "Inspector": 3}, "must_retrain": 8,
                          "affected_people": 9, "open_gaps": 6, "overdue": 1},
        "never": sorted(f"{p} {d}" for p, d in NEVER),
        "stale": sorted(f"{p} {d}" for (p, d) in STALE if d != "WI-2001"),
        "overdue": ["DEMO-P005 WI-2001"],
    }
    with open(os.path.join(out, "planted.json"), "w", encoding="utf-8") as f:
        json.dump(planted, f, indent=2)
        f.write("\n")
