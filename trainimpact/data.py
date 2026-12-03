"""Load and validate the four CSV files."""
import csv
import os
import re
from collections import namedtuple
from datetime import date


class UsageError(Exception):
    """Bad option, unreadable file, missing column, or bad date. Exit code 2."""


Finding = namedtuple("Finding", "file row id sev msg")
Doc = namedtuple("Doc", "row doc_id title rev status eff")
Mat = namedtuple("Mat", "row role doc_id retrain ok")
Per = namedtuple("Per", "row pid name roles")
Rec = namedtuple("Rec", "row pid doc_id rev date")

COLUMNS = {
    "register": ["doc_id", "title", "revision", "status", "effective_date"],
    "matrix": ["role", "doc_id", "retrain_on"],
    "people": ["person_id", "name", "roles"],
    "records": ["person_id", "doc_id", "revision", "trained_date"],
}
DEFAULT_NAMES = {k: k + ".csv" for k in COLUMNS}
STATUSES = ("draft", "effective", "obsolete")
RETRAIN_VALUES = ("any", "minor", "major")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_date(text):
    """Parse YYYY-MM-DD. Raise ValueError for any other text."""
    if not DATE_RE.match(text):
        raise ValueError(text)
    return date.fromisoformat(text)


class Data:
    def __init__(self, names):
        self.names = names  # kind -> file name shown in findings
        self.register = {}  # doc_id -> Doc (first row wins)
        self.matrix, self.people, self.records = [], [], []
        self.findings = []  # TRN007 findings found while loading
        self.rec_index = {}  # (person_id, doc_id) -> [Rec]

    def add(self, kind, row, fid, sev, msg):
        self.findings.append(Finding(self.names[kind], row, fid, sev, msg))


def read_rows(path, kind):
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            have = reader.fieldnames or []
            missing = [c for c in COLUMNS[kind] if c not in have]
            if missing:
                raise UsageError(f"{path}: missing column {', '.join(missing)}")
            return [
                (reader.line_num, {k: (v or "").strip() for k, v in r.items() if k})
                for r in reader
            ]
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise UsageError(f"cannot read {path}: {e}")


def load(paths):
    """paths: dict kind -> file path. Return a Data object."""
    d = Data({k: os.path.basename(p) for k, p in paths.items()})
    rows = {k: read_rows(paths[k], k) for k in COLUMNS}

    def empty(kind, n, r, fields):
        bad = [f for f in fields if not r.get(f)]
        for f in bad:
            d.add(kind, n, "TRN007", "ERROR", f"empty required field: {f}")
        return bool(bad)

    def date_of(kind, n, r, field):
        if not r[field]:
            return None
        try:
            return parse_date(r[field])
        except ValueError:
            d.add(kind, n, "TRN007", "ERROR", f"bad date in {field}: {r[field]}")
            return None

    for n, r in rows["register"]:
        empty("register", n, r, ["doc_id", "title", "revision", "status"])
        if r["status"] and r["status"] not in STATUSES:
            d.add("register", n, "TRN007", "ERROR", f"bad status: {r['status']}")
        if r["status"] == "effective" and not r["effective_date"]:
            d.add("register", n, "TRN007", "ERROR", "empty required field: effective_date")
        eff = date_of("register", n, r, "effective_date")
        if r["doc_id"] and r["revision"] and r["doc_id"] not in d.register:
            d.register[r["doc_id"]] = Doc(n, r["doc_id"], r["title"], r["revision"], r["status"], eff)

    for n, r in rows["matrix"]:
        if empty("matrix", n, r, ["role", "doc_id"]):
            continue
        value = r["retrain_on"] or "major"  # blank means major
        ok = value in RETRAIN_VALUES
        if not ok:
            d.add("matrix", n, "TRN007", "ERROR", f"bad retrain_on: {value}")
        d.matrix.append(Mat(n, r["role"], r["doc_id"], value, ok))

    for n, r in rows["people"]:
        if empty("people", n, r, ["person_id", "name"]):
            continue
        roles = []
        for x in r["roles"].split(";"):
            x = x.strip()
            if x and x not in roles:
                roles.append(x)
        d.people.append(Per(n, r["person_id"], r["name"], roles))

    for n, r in rows["records"]:
        if empty("records", n, r, ["person_id", "doc_id", "revision", "trained_date"]) and not (
            r["person_id"] and r["doc_id"] and r["revision"]
        ):
            continue
        rec = Rec(n, r["person_id"], r["doc_id"], r["revision"], date_of("records", n, r, "trained_date"))
        d.records.append(rec)
        d.rec_index.setdefault((rec.pid, rec.doc_id), []).append(rec)
    return d
