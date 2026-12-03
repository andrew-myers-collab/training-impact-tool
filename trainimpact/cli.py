"""Command line interface."""
import argparse
import csv
import os
import sys
import tempfile
from datetime import date

from . import core, report, sample
from .data import COLUMNS, DEFAULT_NAMES, UsageError, load, parse_date
from .revs import kind as rev_kind


class Parser(argparse.ArgumentParser):
    def error(self, message):
        sys.stderr.write(f"error: {message}\n")
        sys.exit(2)


def date_arg(text):
    try:
        return parse_date(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"bad date (use YYYY-MM-DD): {text}")


def add_common(p, top):
    """Add global options. Subparsers use SUPPRESS so they do not override the top level."""
    d = (lambda v: v) if top else (lambda v: argparse.SUPPRESS)
    p.add_argument("--today", type=date_arg, default=d(None), help="date to use as today (default: system date)")
    p.add_argument("--format", choices=["text", "json", "md"], default=d("text"))
    p.add_argument("--train-by-days", type=int, default=d(30), help="days from effective date to train (default 30)")
    for kind in COLUMNS:
        p.add_argument(f"--{kind}", default=d(DEFAULT_NAMES[kind]), metavar="FILE")


def build_parser():
    p = Parser(prog="trainimpact", description="Find who must retrain when a document changes.")
    add_common(p, True)
    sub = p.add_subparsers(dest="cmd", parser_class=Parser, required=True)
    s = sub.add_parser("impact", help="list affected roles and people for a planned change")
    add_common(s, False)
    s.add_argument("--doc", required=True)
    s.add_argument("--new-rev", required=True)
    s.add_argument("--change-type", required=True, choices=list(core.CHANGE_RANK))
    s.add_argument("--effective", type=date_arg)
    s.add_argument("--roster-out", metavar="FILE.csv")
    s = sub.add_parser("gaps", help="list people not trained on the current revision")
    add_common(s, False)
    s.add_argument("--doc")
    s = sub.add_parser("check", help="run the data checks")
    add_common(s, False)
    s = sub.add_parser("generate-sample", help="write the synthetic sample files")
    add_common(s, False)
    s.add_argument("--out", required=True, metavar="DIR")
    s = sub.add_parser("demo", help="run check, impact, and gaps on the sample")
    add_common(s, False)
    return p


def paths_of(a):
    return {k: getattr(a, k) for k in COLUMNS}


def today_of(a):
    return a.today or date.today()


def check_days(a):
    if a.train_by_days < 0:
        raise UsageError("--train-by-days must be 0 or more")
    return a.train_by_days


def run_impact(a, d=None):
    days = check_days(a)
    if rev_kind(a.new_rev) is None:
        raise UsageError(f"bad revision: {a.new_rev}")
    d = d or load(paths_of(a))
    r = core.impact(d, a.doc, a.new_rev, a.change_type, a.effective or today_of(a), days)
    if a.roster_out:
        write_roster(a.roster_out, r)
    print(report.impact_out(a.format, r))
    return 0


def write_roster(path, r):
    try:
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["person_id", "name", "roles", "status", "last_revision", "last_trained", "train_by"])
            for p in r["people"]:
                w.writerow([p["person_id"], p["name"], ";".join(p["roles"]), p["status"],
                            p["last_revision"], p["last_trained"], r["train_by"]])
    except OSError as e:
        raise UsageError(f"cannot write {path}: {e}")


def run_gaps(a, d=None):
    days = check_days(a)
    d = d or load(paths_of(a))
    today = today_of(a)
    g = core.gaps(d, today, days, a.doc)
    print(report.gaps_out(a.format, today, g, core.gap_findings(d, g)))
    return 1 if any(x["days_late"] > 0 for x in g) else 0


def run_check(a, d=None):
    days = check_days(a)
    d = d or load(paths_of(a))
    findings = core.check(d, today_of(a), days)
    print(report.check_out(a.format, findings))
    return 1 if any(f.sev == "ERROR" for f in findings) else 0


def run_generate(a):
    sample.generate(a.out)
    print(f"wrote sample files to {a.out}")
    return 0


def run_demo(a):
    a.today = date(2026, 3, 1)
    with tempfile.TemporaryDirectory() as tmp:
        sample.generate(tmp)
        for k in COLUMNS:
            setattr(a, k, os.path.join(tmp, DEFAULT_NAMES[k]))
        d = load(paths_of(a))
        a.doc, a.new_rev, a.change_type = "SOP-1001", "D", "minor"
        a.effective, a.roster_out = None, None
        codes = [run_check(a, d)]
        print()
        codes.append(run_impact(a, d))
        print()
        a.doc = None  # gaps covers every document
        codes.append(run_gaps(a, d))
    return max(codes)


def main(argv=None):
    a = build_parser().parse_args(argv)
    try:
        if a.cmd == "generate-sample":
            return run_generate(a)
        if a.cmd == "demo":
            return run_demo(a)
        return {"impact": run_impact, "gaps": run_gaps, "check": run_check}[a.cmd](a)
    except UsageError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
