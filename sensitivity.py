"""Reproduce the prespecified heterogeneous workload study."""

import csv
import json
import platform
import random
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark import audit_lineage, peak, source_rows
from reconciliation import POLICIES, read_records, reconcile, verify
from reconciliation.io import digest

MIXES = {
    "routine": (94, 2, 1, 2, 1),
    "backlog": (55, 30, 5, 5, 5),
    "disputes": (35, 5, 45, 10, 5),
}
CASES = ("clean", "history", "tie", "pending", "damaged")


def workload(folder, mix, seed, size):
    rng = random.Random(seed)
    ledger = []
    portal = []
    targets = {}
    stamp = "2026-02-03T09:00:00+00:00"

    def emit(key, event, revision, state, value):
        if rng.randrange(2):
            usd = "bad" if value is None else f"{value // 100}.{value % 100:02}"
            ledger.append([key, event, revision, state, usd, stamp])
        else:
            portal.append(
                [event, key, revision, state, "bad" if value is None else value, stamp]
            )

    for n in range(size):
        key = f"Q{n:06}"
        case = rng.choices(CASES, MIXES[mix])[0]
        history = rng.randint(int(case == "history"), 4)
        cents = rng.randint(50, 900000)
        event = key + rng.choice(("A", "Z"))
        targets[key] = (case, event, cents)
        for j in range(history):
            value = None if case == "history" and j == 0 else rng.randint(1, 999999)
            emit(key, key + "H" + str(j), j, "approved", value)
        state = "pending" if case == "pending" else "approved"
        value = None if case == "damaged" else cents
        emit(key, event, history, state, value)
        if rng.random() < 0.3:
            emit(key, event, history, state, value)
        if case == "tie":
            other = key + ("A" if event.endswith("Z") else "Z")
            emit(key, other, history, state, cents + rng.randint(1, 500))
    for name, header, rows in (
        ("ledger.csv", "invoice,entry,revision,state,usd,posted", ledger),
        ("portal.csv", "event,ticket,version,decision,cents,timestamp", portal),
    ):
        rng.shuffle(rows)
        with (folder / name).open("w", encoding="utf8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header.split(","))
            writer.writerows(rows)
    return targets, len(ledger) + len(portal)


def assess(bundle, targets, name):
    accepted = errors = eligible = 0
    remaining = targets.copy()
    pending = dict(source_rows(bundle.parent, "ledger.csv"))
    pending.update(source_rows(bundle.parent, "portal.csv"))
    for record in read_records(bundle):
        audit_lineage(record, pending)
        key = record["key"]
        case, event, cents = remaining.pop(key)
        expected = (
            case == "clean"
            or (case == "history" and name != "strict")
            or (case == "tie" and name == "latest")
        )
        assert (record["status"] == "accepted") == expected
        eligible += case != "pending"
        if expected:
            accepted += 1
            correct = (record["selected"], record["amount_cents"]) == (event, cents)
            assert correct == (case != "tie" or event.endswith("A"))
            errors += not correct
    assert not remaining and not pending
    return {
        "accepted": accepted,
        "errors": errors,
        "eligible": eligible,
        "missed": eligible - accepted + errors,
    }


def measure(folder):
    start = time.perf_counter()
    receipt = reconcile(folder, folder / "review", POLICIES["review"])
    elapsed = time.perf_counter() - start
    verify(folder, folder / "review", POLICIES["review"])
    print(
        json.dumps(
            {
                "seconds": elapsed,
                "peak_bytes": peak(),
                "rows": receipt["summary"]["rows"],
                "records_sha256": receipt["records_sha256"],
            }
        )
    )


def deterministic(report):
    pairs = {}
    for pair in report["pairs"]:
        key = pair["mix"], pair["seed"]
        if key in pairs or pair["keys"] != 1000 or set(pair["policies"]) != set(POLICIES):
            raise ValueError(f"Invalid or duplicate sensitivity pair {key}")
        pairs[key] = pair
    if set(pairs) != {(mix, seed) for mix in MIXES for seed in range(910, 920)}:
        raise ValueError("Incomplete mixture and seed grid")
    hashes = {}
    for trial in report["timings"]:
        size = trial["keys"]
        runs = trial["repetitions"]
        if size in hashes or len(runs) != 3:
            raise ValueError("Invalid repetition schedule")
        hashes[size] = [(row["rows"], row["records_sha256"]) for row in runs]
        if len(set(hashes[size])) != 1:
            raise ValueError("Repeated inputs gave inconsistent traces")
    if set(hashes) != {5000, 50000}:
        raise ValueError("Missing timed workload")
    return report["protocol_sha256"], pairs, hashes


def run(check=False):
    results = {
        "protocol_sha256": digest(Path("docs/sensitivity-protocol.md")),
        "python": platform.python_version(),
        "platform": platform.system(),
        "pairs": [],
        "timings": [],
    }
    for mix in MIXES:
        for seed in range(910, 920):
            with TemporaryDirectory() as tmp:
                folder = Path(tmp)
                targets, rows = workload(folder, mix, seed, 1000)
                pair = {
                    "mix": mix,
                    "seed": seed,
                    "rows": rows,
                    "keys": len(targets),
                    "policies": {},
                }
                for name, policy in POLICIES.items():
                    receipt = reconcile(folder, folder / name, policy)
                    verify(folder, folder / name, policy)
                    assert rows == receipt["summary"]["rows"]
                    pair["policies"][name] = assess(folder / name, targets, name)
                results["pairs"].append(pair)
        print("Verified", mix, flush=True, file=sys.stderr)
    for size in (5000, 50000):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            workload(folder, "routine", 910, size)
            repetitions = []
            for _ in range(3):
                with TemporaryDirectory() as dest:
                    for name in ("ledger.csv", "portal.csv"):
                        (Path(dest) / name).write_bytes((folder / name).read_bytes())
                    raw = subprocess.check_output([sys.executable, __file__, dest])
                    repetitions.append(json.loads(raw))
            assert len({r["records_sha256"] for r in repetitions}) == 1
            results["timings"].append({"keys": size, "repetitions": repetitions})
    if check:
        saved = json.loads(Path("reports/admin/sensitivity.json").read_bytes())
        if deterministic(saved) != deterministic(results):
            raise ValueError("Sensitivity study differs from saved results")
        print("All 90 policy comparisons and six trace hashes matched.")
    else:
        print(json.dumps(results, indent=2))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    if sys.argv[1:] in ([], ["--check"]):
        run(check=bool(sys.argv[1:]))
    elif len(sys.argv) == 2 and Path(sys.argv[1]).is_dir():
        measure(Path(sys.argv[1]))
    else:
        raise SystemExit("usage: python sensitivity.py [--check]")
