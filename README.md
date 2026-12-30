<h1>

**Live interactive report:** https://hiddenlif.github.io/LabDataReconciliation/

<picture>
  <source media="(max-width: 560px) and (prefers-color-scheme: dark)" srcset="docs/repository/cover-phone-dark.svg">
  <source media="(max-width: 560px)" srcset="docs/repository/cover-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/repository/cover-dark.svg">
  <img src="docs/repository/cover.svg" width="100%" alt="Scientific Analysis: Laboratory Data Reconciliation. Schematic. Two ledger columns start at different heights and line up at one shared record. A circle marks the mismatch between the tallies.">
</picture>
</h1>

## What does a tie-break cost?

In a simulated dispute-heavy workload, breaking ties by record ID released **2,203 correct invoices and 2,269 incorrect ones** per 10,000 on average beyond the review policy. The risk changed with the workload. Every decision retains its source rows.

**[Read the paper](PAPER.pdf)** · [Text version](PAPER.md) · [Reader files](explorer/index.html) · [Changes](CHANGELOG.md)

**Try it offline.** Extract the full ZIP and open `explorer/index.html` in a browser. Compare policies on a disputed invoice. Follow the winning event back to its source. The [installation guide](docs/admin.md) walks through the command line.

**Verify the result.** From the extracted folder, run `python sensitivity.py --check`.

[Million-row results](reports/admin/benchmark.json) · [Sensitivity plan](docs/sensitivity-protocol.md)

## Original laboratory example

<p align="center"><a href="#results"><b>Results</b></a> · <a href="#run-it"><b>Run</b></a> · <a href="data/"><b>Data</b></a> · <a href="#interpretation-limits"><b>Limits</b></a></p>

**Which result should survive a correction?** This example reconciles conflicting laboratory records while keeping a trace of every source row.

<picture>
  <source media="(max-width: 560px) and (prefers-color-scheme: dark)" srcset="docs/repository/guide-phone-dark.svg">
  <source media="(max-width: 560px)" srcset="docs/repository/guide-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/repository/guide-dark.svg">
  <img src="docs/repository/guide.svg" width="100%" alt="Of 18 synthetic source rows, 4 were selected, 12 quarantined, 1 duplicated and 1 superseded.">
</picture>

The export, sample metadata and independently prepared reference output are synthetic.

![Reconciliation report for the synthetic export](reports/reference/reconciliation.png)

## Analysis

1. Define one canonical result per sample and give every original row a stable audit position.
2. Deduplicate only identical payloads. Quarantine conflicting record identities and sample metadata.
3. Resolve the latest revision before filtering approval or measurement validity. Never fall back to an older approved result.
4. Require a unique approved latest revision, known units, finite viability within [0,1] and a timezone-aware timestamp.
5. Join metadata with one-to-one validation and reconcile every input row to exactly one disposition.

## Results

18 source rows resolve to 4 selected, 1 exact duplicate, 1 superseded and 12 quarantined rows. Canonical viability values are S01 = 0.91, S02 = 0.88, S06 = 0.92 and S10 = 0.94.

| Mean | Value | What it averages |
|---|---:|---|
| Canonical | 0.9125 | The four selected rows, one per sample |
| Naive approved-row | 0.92267 | Approved rows before reconciliation, with a different population and record weights |

The two means differ in both inclusion and weighting, so the gap is not a general estimate of bias. The decisions follow an example policy for synthetic records. The policy has no standing as a laboratory procedure.

### Audit trace

Two synthetic rows show how the audit reads:

| Source row | Record | Sample | Decision | Recorded reason |
|---:|---|---|---|---|
| 1 | r02 | S01 | selected | latest unique approved valid revision |
| 11 | r11 | S08 | quarantined | ambiguous latest revision |

Follow either row from the [synthetic export](data/lab_export.csv) (source rows count from 0) to the [row audit](reports/reference/row_audit.csv). Only selected rows reach the [canonical table](reports/reference/canonical.csv).

## What the tests protect

Golden-output comparison, exact duplicate accounting, shuffle invariance, tied/conflicting identities, invalid and unapproved latest revisions, normalized numeric revision strings, boolean revision rejection, unit bounds, missing schemas and invalid timestamps. A differential suite compares the disposition and reason of every source row with an independent plain-Python formulation of the policy on 200 seeded messy exports (checked against deliberately broken versions of the reconciler), and checks row-order invariance, that reconciling the canonical output changes nothing, UTC storage of offset timestamps, record identifiers shared across samples, conflicting or duplicated metadata, and the command-line round trip.

## Libraries actually used

pandas for typed joins, grouping and audit tables; NumPy for numerical checks; Matplotlib and seaborn for disposition and sample-level plots.

## Interpretation limits

This is an explicit example policy, not a universal laboratory SOP or a validated regulated system. Real workflows require an authorized record hierarchy, audit-trail retention and controlled exception resolution. Quarantine preserves uncertainty; it does not establish that a sample failed. The illustrative 0.90 threshold is not a clinical or product-release specification. The mean comparison is not a treatment effect.

## Use it on your own export

```bash
python analysis.py reconcile EXPORT.csv METADATA.csv OUTPUT_DIR
```

The export needs the columns `record_id, sample_id, revision, status, value, unit, measured_at`; the metadata needs `sample_id, donor_id, condition`. The command writes `canonical.csv` (one row per sample), `row_audit.csv` (one disposition and reason per source row) and `dispositions.json` (counts). The policy is the explicit example policy described above, not a universal laboratory SOP.

## Run it

Python 3.13 is the tested runtime. Dependencies, including notebook execution, are pinned in `requirements.lock` (version pins, not a hash-locked supply-chain guarantee).

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python scripts/validate.py
```

The validation command runs pytest, regenerates results and executes every notebook cell. Outputs go to ignored `artifacts/run/`. The executed notebook is saved separately so the source notebook stays clean. `reports/reference/` retains checked outputs and the validation receipt from the delivered revision.

```bash
# Equivalent isolated run, without local Python setup
docker build -t lab-data-reconciliation:local .
docker run --rm --cpus=1 --memory=3g lab-data-reconciliation:local
```

The container runs as an unprivileged user. GitHub Actions uses the same Python validation entrypoint. Validation uses the supplied synthetic fixtures and runs offline after dependency installation.

## Navigate

- [Source notebook](notebooks/analysis.ipynb) and [executed notebook](notebooks/analysis.executed.ipynb)
- [Implementation](analysis.py)
- Tests: [hand-authored cases](tests/test_analysis.py) and [differential suite](tests/test_differential.py)
- [Actual findings and limitations](reports/reference/FINDINGS.md)
- [Machine-readable reference results](reports/reference/summary.json)
- [Analysis plan](docs/ANALYSIS_PLAN.json), a local design record rather than an externally registered protocol

## License and data

Code is MIT licensed. The supplied export, metadata and golden output are synthetic, as described above. Any external source data remain subject to their own terms and attribution requirements.
