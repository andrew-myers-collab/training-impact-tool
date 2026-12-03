# training-impact-tool

[![ci](https://github.com/andrew-myers-collab/training-impact-tool/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/training-impact-tool/actions/workflows/ci.yml)

When a controlled document changes revision, someone must find which roles and people have to retrain, and who is still untrained. This tool reads a role-to-document matrix, a people list, training records, and a document register. It lists the affected roles and people for a planned change, and the open training gaps. It lists who may need training. A person decides the actual training need.

All data in this repository is synthetic. Python 3 standard library only.

## Quick start

```
python -m trainimpact demo
python -m trainimpact generate-sample --out samples
python -m trainimpact --today 2026-03-01 impact --doc SOP-1001 --new-rev D --change-type minor --roster-out roster.csv
python -m trainimpact gaps
python -m trainimpact check
```

The folder `samples/` holds the committed synthetic sample files. The commands read `register.csv`, `matrix.csv`, `people.csv`, and `records.csv` in the current folder. Use `--register`, `--matrix`, `--people`, and `--records` to name other files. Run the tests with `python -m unittest discover -s tests -t .`.

Options: `--today YYYY-MM-DD` (default: system date), `--format text|json|md`, `--train-by-days N` (default 30).

Exit codes: `impact` 0. `gaps` 0 or 1 (1 = at least one overdue gap). `check` 0 or 1 (1 = at least one ERROR). All commands: 2 for a usage error, unreadable file, missing column, or bad date. The demo exits 1 because the sample has an overdue gap.

## Sample output

Output of `python -m trainimpact demo` (check findings shortened here to the first and last lines):

```
matrix.csv:6: TRN020 WARN role Auditor has no person
matrix.csv:22: TRN008 ERROR SOP-0900 is obsolete
...
records.csv:52: TRN004 ERROR unknown person DEMO-P099
16 error(s), 7 warning(s), 1 info

Change SOP-1001 -> D (minor), effective 2026-03-01, train by 2026-03-31
Affected roles: Packer (6), Inspector (3)
MUST_RETRAIN 8 of 9 people
  DEMO-P002  Packer        last trained rev C 2025-06-10
  DEMO-P003  Packer        last trained rev C 2025-06-10
  DEMO-P004  Packer        last trained rev C 2025-05-20
  DEMO-P005  Packer        last trained rev C 2025-06-10
  DEMO-P006  Packer        last trained rev C 2025-06-10
  DEMO-P007  Inspector     last trained rev C 2025-06-10
  DEMO-P008  Inspector     last trained rev C 2025-06-10
  DEMO-P009  Inspector     last trained rev C 2025-06-10
ALREADY_TRAINED 1

Open gaps (today 2026-03-01): 6, of which 1 overdue
people.csv:8: TRN011 WARN DEMO-P007 STALE on SOP-1002 (needs rev B, has rev A); days late -11
people.csv:9: TRN011 WARN DEMO-P008 NEVER on SOP-1002 (needs rev B); days late -11
people.csv:17: TRN011 WARN DEMO-P016 NEVER on SOP-1002 (needs rev B); days late -11
people.csv:13: TRN011 WARN DEMO-P012 STALE on SOP-1003 (needs rev 2, has rev 1); days late -21
people.csv:14: TRN011 WARN DEMO-P013 NEVER on SOP-1003 (needs rev 2); days late -21
people.csv:6: TRN010 ERROR DEMO-P005 STALE on WI-2001 (needs rev B, has rev A); days late 90
```

## File formats

UTF-8 CSV with a header row. Dates use `YYYY-MM-DD`. Ids are synthetic.

| File | Columns | Example |
|---|---|---|
| `register.csv` | `doc_id, title, revision, status, effective_date` | `SOP-1001,Demo Label Inspection,C,effective,2025-06-01` |
| `matrix.csv` | `role, doc_id, retrain_on` | `Packer,SOP-1001,minor` |
| `people.csv` | `person_id, name, roles` | `DEMO-P001,Alex Demo,Packer;Operator` |
| `records.csv` | `person_id, doc_id, revision, trained_date` | `DEMO-P002,SOP-1001,C,2025-06-10` |

- `status` is `draft`, `effective`, or `obsolete`.
- `retrain_on` is `any`, `minor`, or `major`. A blank value means `major`.
- `roles` holds one or more roles joined by `;`.
- Revision order: letters `A` to `Z`, then `AA` and up (compare by length, then alphabetically). Digits compare as integers. A letter and a digit never compare (TRN006).

## Algorithms

Change ranks: `editorial` = 0, `minor` = 1, `major` = 2. A matrix row triggers retraining when the rank of the change is at least the rank of `retrain_on`.

| Change type | Triggers rows with `retrain_on` |
|---|---|
| editorial | any |
| minor | any, minor |
| major | any, minor, major (and blank) |

**Impact** (`impact --doc D --new-rev R --change-type T`):
1. Affected roles are the roles whose matrix rows for D trigger for T.
2. Affected people are all people with at least one affected role. Each person appears once.
3. A person with a record for D at revision R is `ALREADY_TRAINED`. All others are `MUST_RETRAIN`.
4. Train-by date = `--effective` (default today) + `--train-by-days`.
5. A matrix role with no person gives TRN020.

The new revision does not need to be in the register. The user gives the change type; the tool does not decide it.

**Gaps** (`gaps [--doc D]`): for each effective document, for each person with a role in any matrix row for it, the person is current when a record has a revision equal to or later than the register revision. No record means `NEVER`. Only older records means `STALE`. Days late = today - (effective date + train-by days). Late means days late above 0. A person with two roles that need the same document appears once.

## Checks

| ID | Severity | Meaning |
|---|---|---|
| TRN001 | ERROR | Matrix `doc_id` is not in the register |
| TRN002 | WARN | Effective document is in no matrix row |
| TRN003 | ERROR | A person has a role that no matrix row uses |
| TRN004 | ERROR | Record names an unknown person or document |
| TRN005 | ERROR | Record revision is later than the register revision |
| TRN006 | ERROR | Two revisions cannot be compared (letter against digit) |
| TRN007 | ERROR | Bad `retrain_on`, bad date, bad status, or empty required field |
| TRN008 | ERROR | Matrix row points to an obsolete document |
| TRN009 | ERROR | Duplicate `person_id`, or duplicate (person, document, revision) record |
| TRN010 | ERROR | Person not current and days late above 0 |
| TRN011 | WARN | Person not current, days late 0 or below |
| TRN012 | INFO | Record for the current revision is dated before the effective date |
| TRN020 | WARN | Matrix role has no person |
| TRN021 | WARN | Person has no roles |

`check` also runs `gaps` and includes TRN010 and TRN011. Finding line format: `<file>:<row>: <ID> <SEVERITY> <message>`. Row numbers are CSV line numbers (the header is row 1).

## Sample data

`generate-sample` writes the four files and `planted.json`. The sample has 6 documents (one draft, one obsolete), 5 matrix roles plus one unused role, 20 people, 30 matrix rows, and 51 records. It plants one case of each check except TRN002 and TRN006. `planted.json` lists the expected IDs and counts, and a test compares them with the real `check` output. The 6 open gaps are 3 `NEVER`, 2 `STALE`, and 1 overdue `STALE`.

## Design notes

- Same style as a document-register linter: CSV in, numbered checks, `--today` for repeatable output, and one exit-code scheme.
- `impact` only reads files. It writes one file at most: the `--roster-out` file.
- A record with a bad date still counts as training on its revision. TRN007 reports the bad date.
- A record whose revision cannot be compared with the register revision is ignored by `gaps`. TRN006 reports it.
- The tool stores only the four people fields: id, name, roles. Reports show a name only in json and md output and in the roster.

## Limits

- The tool lists who may need training. A person decides the actual training need.
- It does not judge training effectiveness or competence, and it does not schedule classes.
- It does not call or write to any training or HR system.
- It makes no compliance claim. The idea comes from ISO 13485:2016 clause 6.2 (competence and training). 21 CFR Part 820 (QMSR, effective 2026-02-02) incorporates ISO 13485:2016. Confirm the current editions before you cite them.
- Role names match exactly (case sensitive). Revisions must be upper-case letters or digits.

## License

MIT. All data is synthetic.
