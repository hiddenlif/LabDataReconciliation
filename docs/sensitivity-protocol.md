# Invoice sensitivity study v2

Freeze before measuring. Keep the v1 series separate. Generate fresh paired exports with variable history (zero to four earlier revisions), optional exact replays, randomly assigned winning source, and shuffled order. The generator uses an independent implementation. Assign one condition per key by random draw. The probabilities below are design choices.

| Mix | Clean | Invalid history | Tie | Pending | Damaged latest |
| --- | ---: | ---: | ---: | ---: | ---: |
| routine | 94% | 2% | 1% | 2% | 1% |
| backlog | 55% | 30% | 5% | 5% | 5% |
| disputes | 35% | 5% | 45% | 10% | 5% |

Use ten paired seeds 910 through 919 with 1,000 keys per mixture per seed. For each mixture evaluate strict, review and latest on the same files. In ties assign the true candidate to the lower ID with probability one half independently of amount and source. Draw a distinct amount for the distractor. Track coverage, errors among releases, and missed eligible targets as defined in v1. Report pooled counts and the minimum and maximum per-seed rates, plus paired gains in correct releases. Check decisions against the independent target and case expectations. Replay the bundles. Use a separate handwritten test set for simultaneous faults, malformed CSV, large groups and tampered bundles.

For resource variation use routine at seed 910 with 5,000 and 50,000 keys. Repeat review three times in fresh sequential processes on identical files at each scale. Measure elapsed reconciliation and peak working set through verification as in v1. Report all readings and medians. Record any failures and reruns. The ranges describe generated workloads and local timing variation. They do not estimate real incidence.
