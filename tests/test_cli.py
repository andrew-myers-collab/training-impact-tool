import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest
from collections import Counter

from trainimpact import sample
from trainimpact.cli import main

from .helpers import base, folder_args, write_set


def read(path, mode):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()


def run(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(args)
        except SystemExit as e:  # argparse exits for usage errors
            code = e.code
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name
        self.addCleanup(self._tmp.cleanup)

    def sample(self):
        sample.generate(self.dir)
        return folder_args(self.dir)

    def test_exit_codes_gaps(self):
        a = self.sample()
        self.assertEqual(run(["--today=2026-03-01", "gaps"] + a)[0], 1)
        # On the last day of the oldest train-by window, no gap is overdue.
        self.assertEqual(run(["--today=2025-12-01", "gaps"] + a)[0], 0)

    def test_exit_codes_check(self):
        self.assertEqual(run(["--today=2026-03-01", "check"] + self.sample())[0], 1)
        write_set(self.dir, **base())
        self.assertEqual(run(["--today=2026-03-01", "check"] + folder_args(self.dir))[0], 0)

    def test_exit_2_missing_column(self):
        write_set(self.dir, **base(), drop_column=("records", "trained_date"))
        code, _, err = run(["check"] + folder_args(self.dir))
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("error: "))
        self.assertIn("trained_date", err)

    def test_exit_2_other_errors(self):
        a = self.sample()
        self.assertEqual(run(["--today=2026-13-01", "check"] + a)[0], 2)
        self.assertEqual(run(["check", "--register", os.path.join(self.dir, "nope.csv")])[0], 2)
        self.assertEqual(run(["impact", "--doc", "SOP-1001", "--new-rev", "D", "--change-type", "huge"] + a)[0], 2)
        self.assertEqual(run(["impact", "--doc", "NOPE", "--new-rev", "D", "--change-type", "minor"] + a)[0], 2)
        self.assertEqual(run([])[0], 2)

    def test_format_json_shape(self):
        a = self.sample()
        code, out, _ = run(["--format=json", "--today=2026-03-01", "check"] + a)
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(set(data), {"findings", "summary"})
        self.assertEqual(set(data["findings"][0]), {"file", "row", "id", "severity", "message"})
        _, out, _ = run(["--format=json", "--today=2026-03-01", "impact", "--doc", "SOP-1001",
                         "--new-rev", "D", "--change-type", "minor"] + a)
        self.assertEqual(set(json.loads(out)), {"change", "roles", "must_retrain", "already_trained",
                                                "counts", "findings"})
        _, out, _ = run(["--format=json", "--today=2026-03-01", "gaps"] + a)
        self.assertEqual(json.loads(out)["open"], 6)

    def test_format_md(self):
        a = self.sample()
        for cmd in (["check"], ["gaps"], ["impact", "--doc", "SOP-1001", "--new-rev", "D",
                                          "--change-type", "minor"]):
            code, out, _ = run(["--format=md", "--today=2026-03-01"] + cmd + a)
            self.assertIn("|", out)

    def test_planted_match(self):
        a = self.sample()
        with open(os.path.join(self.dir, "planted.json"), encoding="utf-8") as f:
            planted = json.load(f)
        _, out, _ = run(["--format=json", "--today=2026-03-01", "check"] + a)
        found = Counter(f["id"] for f in json.loads(out)["findings"])
        self.assertEqual(sorted(found), planted["expected_ids"])
        self.assertEqual(dict(found), planted["expected_counts"])
        exp = planted["expected_demo"]
        ch = planted["planned_change"]
        _, out, _ = run(["--format=json", f"--today={ch['today']}", "impact", "--doc", ch["doc_id"],
                         "--new-rev", ch["new_rev"], "--change-type", ch["change_type"]] + a)
        r = json.loads(out)
        self.assertEqual({x["role"]: x["people"] for x in r["roles"]}, exp["affected_roles"])
        self.assertEqual(r["counts"]["must_retrain"], exp["must_retrain"])
        self.assertEqual(r["counts"]["affected"], exp["affected_people"])
        _, out, _ = run(["--format=json", f"--today={ch['today']}", "gaps"] + a)
        g = json.loads(out)
        self.assertEqual((g["open"], g["overdue"]), (exp["open_gaps"], exp["overdue"]))

    def test_sample_shape(self):
        self.sample()
        lines = lambda n: read(os.path.join(self.dir, n), "r").splitlines()
        self.assertEqual(len(lines("register.csv")) - 1, 6)
        self.assertEqual(len(lines("matrix.csv")) - 1, 30)
        self.assertEqual(len(lines("people.csv")) - 1, 20)
        self.assertGreaterEqual(len(lines("records.csv")) - 1, 45)

    def test_sample_is_fake(self):
        self.sample()
        with open(os.path.join(self.dir, "people.csv"), encoding="utf-8") as f:
            for line in f.read().splitlines()[1:]:
                self.assertIn("Demo", line.split(",")[1])

    def test_impact_changes_only_roster(self):
        a = self.sample()
        names = ["register.csv", "matrix.csv", "people.csv", "records.csv", "planted.json"]
        digest = lambda: {n: hashlib.sha256(read(os.path.join(self.dir, n), "rb")).hexdigest()
                          for n in names}
        before = digest()
        roster = os.path.join(self.dir, "roster.csv")
        code, _, _ = run(["--today=2026-03-01", "impact", "--doc", "SOP-1001", "--new-rev", "D",
                          "--change-type", "minor", "--roster-out", roster] + a)
        self.assertEqual(code, 0)
        self.assertEqual(before, digest())
        self.assertEqual(sorted(os.listdir(self.dir)), sorted(names + ["roster.csv"]))

    def test_demo(self):
        code, out, _ = run(["demo"])
        self.assertEqual(code, 1)
        self.assertIn("Change SOP-1001 -> D (minor), effective 2026-03-01, train by 2026-03-31", out)
        self.assertIn("Affected roles: Packer (6), Inspector (3)", out)
        self.assertIn("MUST_RETRAIN 8 of 9 people", out)
        self.assertIn("Open gaps (today 2026-03-01): 6, of which 1 overdue", out)

    def test_committed_samples_match_generator(self):
        self.sample()
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples")
        names = sorted(os.listdir(self.dir))
        self.assertEqual(sorted(os.listdir(root)), names)
        norm = lambda path: read(path, "rb").replace(b"\r\n", b"\n")
        for n in names:
            self.assertEqual(norm(os.path.join(root, n)), norm(os.path.join(self.dir, n)), n)
