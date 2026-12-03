import csv
import os
import tempfile
import unittest
from datetime import date

from trainimpact import core
from trainimpact.cli import write_roster
from trainimpact.data import UsageError

from .helpers import make

REG = [["SOP-1", "Demo Doc", "B", "effective", "2026-01-01"]]
MAT = [["Packer", "SOP-1", "any"], ["Inspector", "SOP-1", "minor"], ["Lead", "SOP-1", "major"],
       ["Ghost", "SOP-1", "any"]]
PPL = [["DEMO-P002", "Blake Demo", "Inspector;Packer"], ["DEMO-P001", "Alex Demo", "Packer"],
       ["DEMO-P003", "Casey Demo", "Lead"]]


def run(change, records=(), new_rev="C", effective=date(2026, 3, 1), days=30, matrix=MAT):
    d, tmp = make(register=REG, matrix=matrix, people=PPL, records=records)
    with tmp:
        return core.impact(d, "SOP-1", new_rev, change, effective, days)


class ThresholdTests(unittest.TestCase):
    def roles(self, change):
        return [r["role"] for r in run(change)["roles"]]

    def test_editorial_triggers_only_any(self):
        self.assertEqual(self.roles("editorial"), ["Packer", "Ghost"])

    def test_minor_triggers_minor_and_any(self):
        self.assertEqual(self.roles("minor"), ["Packer", "Inspector", "Ghost"])

    def test_major_triggers_all(self):
        self.assertEqual(self.roles("major"), ["Packer", "Inspector", "Lead", "Ghost"])

    def test_blank_retrain_on_is_major(self):
        m = [["Lead", "SOP-1", ""]]
        self.assertEqual(run("minor", matrix=m)["roles"], [])
        self.assertEqual([r["role"] for r in run("major", matrix=m)["roles"]], ["Lead"])


class ImpactTests(unittest.TestCase):
    def test_roles_and_people(self):
        r = run("minor")
        self.assertEqual([(x["role"], x["people"]) for x in r["roles"]],
                         [("Packer", 2), ("Inspector", 1), ("Ghost", 0)])
        self.assertEqual([p["person_id"] for p in r["people"]], ["DEMO-P001", "DEMO-P002"])

    def test_person_with_two_roles_once(self):
        r = run("minor")
        self.assertEqual(len(r["people"]), 2)
        p2 = [p for p in r["people"] if p["person_id"] == "DEMO-P002"][0]
        self.assertEqual(sorted(p2["roles"]), ["Inspector", "Packer"])

    def test_already_trained_excluded(self):
        r = run("minor", records=[["DEMO-P001", "SOP-1", "C", "2026-02-01"],
                                  ["DEMO-P002", "SOP-1", "B", "2026-01-10"]])
        status = {p["person_id"]: p["status"] for p in r["people"]}
        self.assertEqual(status, {"DEMO-P001": "ALREADY_TRAINED", "DEMO-P002": "MUST_RETRAIN"})
        self.assertEqual(r["people"][1]["last_revision"], "B")

    def test_trainby_date(self):
        self.assertEqual(run("minor")["train_by"], "2026-03-31")
        self.assertEqual(run("minor", effective=date(2026, 4, 10), days=45)["train_by"], "2026-05-25")

    def test_role_without_person(self):
        r = run("minor")
        self.assertEqual([f.id for f in r["findings"]], ["TRN020"])
        self.assertIn("Ghost", r["findings"][0].msg)

    def test_roster_csv_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "roster.csv")
            write_roster(path, run("minor"))
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
        self.assertEqual(rows[0], ["person_id", "name", "roles", "status", "last_revision",
                                   "last_trained", "train_by"])
        self.assertEqual(len(rows), 3)

    def test_unknown_doc_exit_2(self):
        d, tmp = make(register=REG, matrix=MAT, people=PPL)
        with tmp, self.assertRaises(UsageError):
            core.impact(d, "SOP-404", "C", "minor", date(2026, 3, 1), 30)
