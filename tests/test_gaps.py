import unittest
from datetime import date

from trainimpact import core

from .helpers import base, make


def run(today=date(2026, 3, 1), **over):
    d, tmp = make(**base(**over))
    with tmp:
        return core.gaps(d, today, 30), d


class GapTests(unittest.TestCase):
    def test_never_vs_stale(self):
        people = [["DEMO-P001", "Alex Demo", "Packer"], ["DEMO-P002", "Blake Demo", "Packer"]]
        g, _ = run(people=people, records=[["DEMO-P002", "SOP-1", "A", "2025-12-01"]])
        self.assertEqual([(x["person_id"], x["kind"], x["have_revision"]) for x in g],
                         [("DEMO-P001", "NEVER", ""), ("DEMO-P002", "STALE", "A")])

    def test_current_when_later_revision(self):
        self.assertEqual(run()[0], [])  # same revision
        self.assertEqual(run(records=[["DEMO-P001", "SOP-1", "C", "2026-02-01"]])[0], [])

    def test_days_late_boundary(self):
        # effective 2026-01-01 + 30 days = 2026-01-31, so day 30 is not late and day 31 is
        g30, d = run(today=date(2026, 1, 31), records=[])
        g31, _ = run(today=date(2026, 2, 1), records=[])
        self.assertEqual(g30[0]["days_late"], 0)
        self.assertEqual(g31[0]["days_late"], 1)
        self.assertEqual(core.gap_findings(d, g30)[0].id, "TRN011")
        self.assertEqual(core.gap_findings(d, g31)[0].id, "TRN010")

    def test_draft_doc_ignored(self):
        reg = [["SOP-1", "Demo Doc", "B", "draft", "2026-01-01"]]
        self.assertEqual(run(register=reg, records=[])[0], [])

    def test_obsolete_doc_ignored(self):
        reg = [["SOP-1", "Demo Doc", "B", "obsolete", "2026-01-01"]]
        self.assertEqual(run(register=reg, records=[])[0], [])
