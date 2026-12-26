# The cost of resolving invoice conflicts by record ID

## Abstract

Two exports can agree on the latest revision while naming different approved events. We compared three deterministic release policies against known targets in paired synthetic invoice exports. A balanced stress test made the ID rule choose the distractor on every tie. A second experiment randomized the relation between ID and truth across 30 workloads. In a routine mix, automatic tie resolution added 46 correct releases and 49 errors per 10,000 invoices. Under frequent disputes it added 2,203 correct releases and 2,269 errors. Tolerating a malformed historical amount recovered 2,963 correct releases in a backlog of 10,000 invoices with no observed release errors. The consequences depend on which defects occur and how often the tie rule agrees with the intended record.

## Design

We used only generated administrative invoices. A ledger records dollars with two decimal places. A portal records cents. The adapters retain raw fields and source coordinates. A disk-backed index groups evidence by invoice and detects reused event IDs across keys. Each policy emits one decision per invoice plus a disposition for every row. No policy can release an older revision in place of a pending or malformed latest candidate.

**Strict** holds any invoice with an invalid row or distinct competing winners. **Review** permits invalid nonordering fields on older revisions. **Latest** also selects the lowest event ID, then the lowest amount and earliest instant in a tie. Equivalent replays collapse before deciding whether candidates compete. The [input and decision contract](docs/admin.md) documents the remaining rules.

### Endpoints

A correct release matches both the target ID and integer cents. Pending invoices have no eligible target. A wrong selection counts as an error and a missed target. Coverage divides accepted invoices by all invoices. Release error divides errors by accepted invoices. Miss rate divides eligible targets without a correct release by all eligible targets. This scoring treats a wrong ID with equal cents as an error because the link to the approved event matters.

### Two workload designs

The [first protocol](docs/admin-protocol.md) assigned equal numbers to ten conditions. It used four rows per invoice at 400, 40,000 and 1,000,000 input rows. In both ambiguous conditions the tie rule always chose the distractor. One changed cents under the same ID. The other changed ID while preserving cents. This measures a specific adverse ordering.

The [second protocol](docs/sensitivity-protocol.md) used a separate generator and scorer. Each seed allocated 1,000 invoices to five conditions with probabilities below. Each invoice had zero to four earlier revisions, with at least one for invalid history. The generator randomized the exporting system, shuffled each file and replayed the latest row with probability 0.30. For ties it assigned the target to the lower ID with probability 0.50 and gave the competing ID a larger amount. These ties isolate ID choice. They make no claim about the amount tie breaker when IDs coincide.

| Design mix | Clean | Invalid history | Tie | Pending | Damaged latest |
| --- | ---: | ---: | ---: | ---: | ---: |
| Routine | 94% | 2% | 1% | 2% | 1% |
| Backlog | 55% | 30% | 5% | 5% | 5% |
| Disputes | 35% | 5% | 45% | 10% | 5% |

Ten seeds (910â€“919) per mix gave 30 paired input sets. Each policy used the same files within each pair. We checked each decision against the assigned condition and latent target, checked row totals and replayed all 90 bundles. The seeded draws describe a controlled simulation. The mix names are hypothetical. We compared policies within each mix and report observed ranges across seeds.

## Results

### Balanced stress test

At one million input rows, 225,000 of 250,000 invoices had eligible targets. All scales accounted for every source coordinate exactly once. Reversing both inputs at 400 rows preserved all 300 policy decisions.

| Policy | Accepted | Correct | Wrong | Missed eligible | Seconds | Peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Strict | 75,000 | 75,000 | 0 | 150,000 | 9.27 | 57.9 |
| Review | 100,000 | 100,000 | 0 | 125,000 | 9.77 | 57.3 |
| Latest | 150,000 | 100,000 | 50,000 | 125,000 | 11.54 | 57.3 |

### Randomized mixtures

Each row summarizes 10,000 invoices. Brackets give the lowest and highest percentage seen in an individual 1,000-key run. Counts outside brackets are pooled within mix and policy. Eligible denominators vary because pending invoices were sampled.

| Mix | Policy | Accepted [coverage %] | Wrong [release error %] | Missed / eligible [miss %] |
| --- | --- | ---: | ---: | ---: |
| Routine | Strict | 9,409 [92.4â€“95.0] | 0 [0â€“0] | 388 / 9,797 [2.98â€“5.33] |
| Routine | Review | 9,609 [94.7â€“96.8] | 0 [0â€“0] | 188 / 9,797 [1.34â€“2.87] |
| Routine | Latest | 9,704 [96.3â€“97.6] | 49 [0.21â€“0.83] | 142 / 9,797 [0.82â€“2.05] |
| Backlog | Strict | 5,496 [52.6â€“57.7] | 0 [0â€“0] | 3,997 / 9,493 [38.94â€“44.40] |
| Backlog | Review | 8,459 [83.1â€“85.9] | 0 [0â€“0] | 1,034 / 9,493 [9.21â€“12.80] |
| Backlog | Latest | 8,969 [88.1â€“91.3] | 246 [2.01â€“3.70] | 770 / 9,493 [6.99â€“10.49] |
| Disputes | Strict | 3,428 [32.7â€“36.3] | 0 [0â€“0] | 5,523 / 8,951 [59.89â€“63.26] |
| Disputes | Review | 3,941 [37.3â€“41.1] | 0 [0â€“0] | 5,010 / 8,951 [54.30â€“58.09] |
| Disputes | Latest | 8,413 [82.7â€“86.1] | 2,269 [25.33â€“29.39] | 2,807 / 8,951 [29.28â€“33.71] |

Relative to strict, review recovered 13â€“33 correct invoices per 1,000 routine keys, 281â€“312 in backlog and 43â€“65 in disputes. Relative to review, latest recovered another 1â€“8, 20â€“38 and 200â€“240 respectively. Under randomized ID order, 46 of 95 routine ties, 264 of 510 backlog ties and 2,203 of 4,472 dispute ties selected the intended record. The first experiment's zero gain from breaking ties depended on how its distractors were constructed.

Let T denote the number of disputed invoices and q the probability the first candidate is correct. With two valid candidates, automatic release adds Tq correct records and T(1âˆ’q) incorrect records in expectation relative to holding all ties. The two studies set q to 0 and 0.5 respectively. A higher dispute fraction increases both quantities at q = 0.5. Deciding whether those releases are worthwhile also requires the cost of a wrong selection and the cost of manual review. Neither was measured.

### Repeated resource measurements

Review ran three times in separate processes on identical routine files at seed 910. Each replicate produced the same trace digest at a given scale. The timer included source hashing, indexing, reconciliation and publication. Process peak working set included verification. Generation and scoring were outside the measured interval.

| Keys | Rows | Elapsed seconds in run order | Median s | Peak working set MiB in run order | Median MiB |
| ---: | ---: | --- | ---: | --- | ---: |
| 5,000 | 16,652 | 0.213, 0.217, 0.209 | 0.213 | 25.50, 25.55, 25.94 | 25.55 |
| 50,000 | 165,883 | 1.891, 2.020, 2.141 | 2.020 | 49.33, 49.24, 49.32 | 49.32 |

## Checks and limitations

Handwritten cases test cross-file ID reuse, inconsistent approvals at a tied revision, simultaneous invalid history and competing winners, timestamp offsets, malformed quoting and the 10,000-row group boundary. Other tests mutate the input, receipt or trace, including a recomputed digest for edited evidence. Replay now rejects unexpected bundle members and linked files. Verification depends on trusted inputs and the implementation used for replay. It cannot establish the original business intent.

The study measures exact ID and amount agreement under constructed faults. It has no real invoices or observed error prevalence. The historical corruption leaves the latest target intact by design. Zero observed review errors therefore gives little evidence about correlated faults. Per-seed ranges describe simulation variability. They do not supply population confidence bounds. Relative speeds can change with cache state, concurrent work, disk performance and group size. The million-row measurements are single observations. Only review was repeated at two intermediate scales.

## Reproduction

On Windows with Python 3.12.10 and SQLite 3.49.1, run these commands from the checkout with assertions enabled. The wheel test uses a temporary environment and installs the newly built wheel offline. Building the wheel may require fetching setuptools. The larger experiments require temporary disk space. Only compact results are retained.

```sh
python wheel_smoke.py
python -m unittest discover -s tests -p "test_invoice*.py"
python benchmark.py --check
python sensitivity.py --check
```

Both checks rebuild workloads in temporary directories. An independent CSV reader compares every input field and source coordinate with the trace and verifies that the selected row carries the released ID and amount. The balanced replay compares all nine sets of counts, source hashes and trace hashes. The sensitivity replay requires the complete mixture and seed grid, compares every policy count and checks the six timed trace hashes. Its original 30 workload summaries lack individual trace hashes, so those comparisons use saved counts. Hardware and timing readings vary. To save fresh readings separately, omit each --check flag and redirect standard output to a new JSON file.

[Balanced run data](reports/admin/benchmark.json) and [paired run data](reports/admin/sensitivity.json) include protocol digests. The latter stores each seed's counts and all six timing readings. Both measurement series finished on their first full run. The second series followed stricter bundle validation. Inspect the [example decision evidence](reports/admin/example.json) to trace single records across policies.
