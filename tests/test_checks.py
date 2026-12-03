import unittest

from .helpers import REG, base, ids, run_check


def has(fid, **over):
    return fid in ids(run_check(**base(**over)))


class CheckTests(unittest.TestCase):
    def test_clean_base_has_no_findings(self):
        self.assertEqual(run_check(**base()), [])

    def test_trn001(self):
        self.assertTrue(has("TRN001", matrix=[["Packer", "SOP-9", "minor"]]))
        self.assertFalse(has("TRN001"))

    def test_trn002(self):
        self.assertTrue(has("TRN002", register=REG + [["SOP-2", "Demo Two", "A", "effective", "2026-01-01"]]))
        self.assertFalse(has("TRN002"))

    def test_trn003(self):
        self.assertTrue(has("TRN003", people=[["DEMO-P001", "Alex Demo", "Packer;Ghost"]]))
        self.assertFalse(has("TRN003"))

    def test_trn004(self):
        self.assertTrue(has("TRN004", records=[["DEMO-P009", "SOP-1", "B", "2026-01-05"]]))
        self.assertTrue(has("TRN004", records=[["DEMO-P001", "SOP-9", "B", "2026-01-05"]]))
        self.assertFalse(has("TRN004"))

    def test_trn005(self):
        self.assertTrue(has("TRN005", records=[["DEMO-P001", "SOP-1", "C", "2026-01-05"]]))
        self.assertFalse(has("TRN005", records=[["DEMO-P001", "SOP-1", "A", "2026-01-05"]]))

    def test_trn006(self):
        self.assertTrue(has("TRN006", records=[["DEMO-P001", "SOP-1", "2", "2026-01-05"]]))
        self.assertFalse(has("TRN006"))

    def test_trn007(self):
        self.assertTrue(has("TRN007", matrix=[["Packer", "SOP-1", "sometimes"]]))
        self.assertTrue(has("TRN007", records=[["DEMO-P001", "SOP-1", "B", "2026-02-30"]]))
        self.assertTrue(has("TRN007", records=[["DEMO-P001", "SOP-1", "B", "01/05/2026"]]))
        self.assertTrue(has("TRN007", people=[["DEMO-P001", "", "Packer"]]))
        self.assertFalse(has("TRN007"))

    def test_trn008(self):
        self.assertTrue(has("TRN008", register=[["SOP-1", "Demo Doc", "B", "obsolete", "2026-01-01"]]))
        self.assertFalse(has("TRN008"))

    def test_trn009(self):
        self.assertTrue(has("TRN009", people=[["DEMO-P001", "Alex Demo", "Packer"],
                                              ["DEMO-P001", "Alex Demo", "Packer"]]))
        rec = ["DEMO-P001", "SOP-1", "B", "2026-01-05"]
        self.assertTrue(has("TRN009", records=[rec, rec]))
        self.assertFalse(has("TRN009", records=[rec, ["DEMO-P001", "SOP-1", "A", "2025-01-05"]]))

    def test_trn010_011(self):
        late = run_check(**base(records=[]))  # today 2026-03-01 is day 59
        self.assertEqual(ids(late), ["TRN010"])
        reg = [["SOP-1", "Demo Doc", "B", "effective", "2026-02-15"]]
        soon = run_check(**base(register=reg, records=[]))
        self.assertEqual(ids(soon), ["TRN011"])
        self.assertEqual(soon[0].sev, "WARN")
        self.assertEqual(late[0].sev, "ERROR")

    def test_trn012_pretrain(self):
        self.assertTrue(has("TRN012", records=[["DEMO-P001", "SOP-1", "B", "2025-12-20"]]))
        self.assertFalse(has("TRN012"))

    def test_trn020(self):
        self.assertTrue(has("TRN020", matrix=[["Packer", "SOP-1", "minor"], ["Ghost", "SOP-1", "any"]]))
        self.assertFalse(has("TRN020"))

    def test_trn021(self):
        self.assertTrue(has("TRN021", people=[["DEMO-P001", "Alex Demo", "Packer"],
                                              ["DEMO-P002", "Blake Demo", ""]]))
        self.assertFalse(has("TRN021"))
