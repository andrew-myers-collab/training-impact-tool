"""Test helpers: build small CSV sets in a temp folder."""
import csv
import os
import tempfile
from datetime import date

from trainimpact import core
from trainimpact.data import COLUMNS, load

TODAY = date(2026, 3, 1)


def write_set(folder, register=(), matrix=(), people=(), records=(), drop_column=None):
    rows = {"register": register, "matrix": matrix, "people": people, "records": records}
    for kind, data in rows.items():
        head = list(COLUMNS[kind])
        if drop_column and drop_column[0] == kind:
            head.remove(drop_column[1])
        with open(os.path.join(folder, kind + ".csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(head)
            w.writerows(data)


def folder_args(folder):
    return [f"--{k}={os.path.join(folder, k + '.csv')}" for k in COLUMNS]


def make(**kw):
    """Write the files to a temp folder and return (Data, TemporaryDirectory)."""
    tmp = tempfile.TemporaryDirectory()
    write_set(tmp.name, **kw)
    d = load({k: os.path.join(tmp.name, k + ".csv") for k in COLUMNS})
    return d, tmp


def ids(findings):
    return [f.id for f in findings]


def run_check(**kw):
    d, tmp = make(**kw)
    with tmp:
        return core.check(d, TODAY, 30)


# A clean base data set. Tests change one thing at a time.
REG = [["SOP-1", "Demo Doc", "B", "effective", "2026-01-01"]]
MAT = [["Packer", "SOP-1", "minor"]]
PPL = [["DEMO-P001", "Alex Demo", "Packer"]]
REC = [["DEMO-P001", "SOP-1", "B", "2026-01-05"]]


def base(**over):
    kw = {"register": REG, "matrix": MAT, "people": PPL, "records": REC}
    kw.update(over)
    return kw
