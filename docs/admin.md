# Invoice reconciliation 1.0

Two administrative systems can export the same invoice in different units. Each release needs an approved latest revision with an identifiable source. A quarantined invoice goes to manual review. All examples use synthetic invoices.

## Reproduce from the repository root

Use Python 3.11 or newer. The package uses the standard library including SQLite. The original analysis has its own dependencies in requirements.lock.

```sh
python -m pip install .
invoice-reconcile generate artifacts/inputs
invoice-reconcile run artifacts/inputs artifacts/review --policy review
invoice-reconcile trace artifacts/review INV-000004
invoice-reconcile verify artifacts/inputs artifacts/review --policy review
python -m unittest discover -s tests -p "test_invoice*.py"
python benchmark.py example
python benchmark.py --check
python sensitivity.py --check
```

The first four CLI commands also work with `python -m reconciliation` in place of `invoice-reconcile`. Choose fresh paths for generated inputs and outputs. The example command regenerates the compact explorer export. The two checks replay the experiments against the saved results. Omit --check and redirect standard output to save a fresh JSON report with local timings. Use a normal Python interpreter with assertions enabled. Allow space for temporary databases and three full JSONL traces at the largest scale. The temporary files are deleted on normal exit. To include the legacy tests, install requirements.lock and run `python -m pytest -q`.

## Python API

```python
from reconciliation import Policy, reconcile, verify, read_records

policy = Policy("office", allow_invalid_history=True, break_ties=False)
receipt = reconcile("artifacts/inputs", "artifacts/office", policy)
verify("artifacts/inputs", "artifacts/office", policy)
for record in read_records("artifacts/office"):
    if record["status"] == "quarantined":
        print(record["key"], record["reason"])
```

The public v1 API also exposes `POLICIES`, a mapping keyed by CLI name. Both reconcile and verify default to strict and return a receipt dictionary. Verification reruns the caller's policy against trusted inputs, then compares both files byte for byte. This detects a trace edited alongside its receipt. Trust in the original inputs and installed implementation is required. read_records streams decoded dictionaries without running verification. Trace scans records in key order. Structural errors abort the run before directory publication. Use one writer per destination.

## Input contract

Supply two UTF-8 CSVs with the exact headers below. Headers count as record 1. A quoted multiline field occupies one logical record.

| File | Header in order | Amount syntax |
| --- | --- | --- |
| ledger.csv | invoice,entry,revision,state,usd,posted | USD with exactly two decimal places and 1–10 whole digits |
| portal.csv | event,ticket,version,decision,cents,timestamp | USD cents with 1–12 digits |

Invoice and ticket are the same key. Entry and event are the same ID namespace. Both use 1–64 ASCII alphanumeric characters, underscores or hyphens. Matching is case sensitive and preserves spaces for validation. Versions use up to twelve unsigned ASCII digits. Leading zeros are allowed. State is approved or pending. Timestamp parsing uses Python datetime.fromisoformat with an explicit offset. A group can contain up to 10,000 rows. Each field has a 256-character limit. Disk-backed indexing groups by key and identifies IDs reused across keys.

## Decision rules

All policies quarantine invalid keys, shared nonempty IDs, unorderable revisions and invalid or pending rows at the highest revision. Revision outranks clock time. Replays with equal ID, numeric revision, state, cents and instant collapse to one candidate. An approved historical row cannot replace a pending winner.

| CLI | Invalid older fields | Distinct latest candidates |
| --- | --- | --- |
| strict | Quarantine | Quarantine |
| review | Keep evidence and ignore the invalid history | Quarantine |
| latest | Keep evidence and ignore the invalid history | Choose lowest ID then lowest cents then earliest instant |

The selected coordinate among equivalent rows follows source name then record position. The first blocking row in source order supplies the reason when several row errors coexist. A permutation can change that diagnostic and the chosen duplicate coordinate. The reversal check compares reasons on the frozen scenarios.

## Explorer and bundle format

[example.json](../reports/admin/example.json) contains schema_version 1 and a policies list. Each item has name, summary, receipt and records. The receipt includes the policy flags, SHA-256 of each input, entity and row counts, plus the digest of the original compact records.jsonl file. Each line of that file is one record.

- Join policies on key. A released record has status accepted, selected ID and integer amount_cents. Both selection fields are null for quarantined records.
- Use reason to distinguish routine approvals, ignored history, broken ties and holds. A tie_broken decision can be wrong even when the amounts agree.
- Lineage includes the raw id, revision, state, amount, timestamp and collision flag. Use (source, line) as the physical coordinate within each policy. **ledger.csv amount is a USD decimal string. portal.csv amount is a cents string.** Preserve invalid strings for inspection.
- Selected marks the contributing coordinate. Duplicate marks an equivalent winner. Competing identifies discarded latest evidence. Invalid marks excluded history. Superseded marks older valid history. Every row of a held key has disposition quarantined.

## Measured trade-off

[Protocol](admin-protocol.md) · [Run data](../reports/admin/benchmark.json)

All three scales had the same case proportions. At one million input rows there were 250,000 invoices, of which 225,000 had eligible targets.

| Policy | Accepted | Wrong among accepted | Eligible targets missed | Run seconds | Peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| strict | 75,000 | 0 | 150,000 | 9.27 | 57.9 |
| review | 100,000 | 0 | 125,000 | 9.77 | 57.3 |
| latest | 150,000 | 50,000 | 125,000 | 11.54 | 57.3 |

Ignoring malformed history recovered 25,000 correct invoices. Breaking ties increased coverage from 40% to 60% with no additional correct releases. In one conflict the lower amount wins by one cent. In another the lower ID wins despite equal amounts. Both cases deliberately favor the distractor. The observed 33.3% error rate among latest releases depends on this construction. A missed eligible target includes a wrong release.

Every run checked all source coordinates exactly once, replayed both files and matched the scenario expectations. A separate handwritten fixture checks offset equivalence, numeric boundaries, pending revisions and portal precedence by revision. The generator and scorer share the seeded truth stream. The scorer computes expected decisions from scenario names independently of the reconciliation engine.

One Windows process per measurement ran Python 3.12.10 with SQLite 3.49.1. Seconds include indexing, writing and hashing. Peak working set includes verification. Filesystem cache, other workloads and temporary disk space can affect these results. Only one run per condition was measured. The workload uses four rows per invoice and a fixed balanced mix. It gives limited evidence for skewed groups or other error distributions.
