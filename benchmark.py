"""Run from repository root. All CSVs and full traces are temporary."""

import csv
import json
import platform
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from reconciliation import POLICIES, read_records, reconcile, verify
from reconciliation.io import digest
from reconciliation.synthetic import SEED, generate, truth

REPORT = Path("reports/admin")
PLAN = Path("docs/admin-protocol.md")


def peak():
    if sys.platform == "win32":
        import ctypes as c

        class Counters(c.Structure):
            _fields_ = [
                ("size", c.c_uint32),
                ("faults", c.c_uint32),
                ("peak", c.c_size_t),
                ("rest", c.c_size_t * 8),
            ]

        counters = Counters()
        handle = c.c_void_p(c.windll.kernel32.GetCurrentProcess())
        if not c.windll.psapi.GetProcessMemoryInfo(
            handle, c.byref(counters), c.sizeof(counters)
        ):
            raise c.WinError()
        return counters.peak
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
        1 if sys.platform == "darwin" else 1024
    )


def source_rows(folder, source):
    """Read exported logical records without using the package adapters."""
    with (folder / source).open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        next(rows)
        for line, row in enumerate(rows, 2):
            if source == "portal.csv":
                row[0], row[1] = row[1], row[0]
            yield (source, line), tuple(row)


def audit_lineage(record, pending):
    selected = []
    for item in record["lineage"]:
        coordinate = item["source"], item["line"]
        fields = pending.pop(coordinate)
        assert fields == (
            record["key"], item["id"], item["revision"], item["state"],
            item["amount"], item["timestamp"],
        ), coordinate
        if item["disposition"] == "selected":
            assert item["state"] == "approved"
            amount = item["amount"]
            if item["source"] == "ledger.csv":
                amount = amount.replace(".", "")
            selected.append((item["id"], int(amount)))
    expected = []
    if record["status"] == "accepted":
        expected.append((record["selected"], record["amount_cents"]))
    assert selected == expected, record["key"]


def score(output, size, name, folder):
    # Balanced inputs are already in key order, with two records per source.
    streams = [source_rows(folder, src) for src in ("ledger.csv", "portal.csv")]
    accepted = errors = eligible = missed = accounted = 0
    for record, (key, case, cents, target) in zip(
        read_records(output), truth(size), strict=True
    ):
        assert record["key"] == key
        pending = dict(next(stream) for stream in streams for _ in range(2))
        audit_lineage(record, pending)
        assert not pending
        accounted += len(record["lineage"])
        release = record["status"] == "accepted"
        selection = (record["selected"], record["amount_cents"])
        expected = None
        if case in ("clean", "replay", "offset") or (
            case == "bad_history" and name != "strict"
        ):
            expected = target
        if name == "latest":
            if case == "conflict":
                expected = (key + "-B", cents - 1)
            if case == "equal_tie":
                expected = (key + "-A", cents)
        assert release == (expected is not None)
        assert selection == (expected or (None, None))
        accepted += release
        errors += release and selection != target
        eligible += target is not None
        missed += target is not None and target != selection
    assert all(next(stream, None) is None for stream in streams)
    assert accounted == size * 4
    return {
        "accounted": accounted,
        "coverage": accepted / size,
        "errors": errors,
        "error_rate": errors / accepted,
        "eligible": eligible,
        "missed": missed,
        "miss_rate": missed / eligible,
        "completeness": accounted / (4 * size),
    }


def worker(folder, size, name):
    folder = Path(folder)
    output = folder / name
    policy = POLICIES[name]
    start = time.perf_counter()
    receipt = reconcile(folder, output, policy)
    seconds = time.perf_counter() - start
    verify(folder, output, policy)
    memory = peak()
    metrics = score(output, size, name, folder)
    print(
        json.dumps(
            dict(
                policy=name,
                **receipt["summary"],
                seconds=seconds,
                peak_bytes=memory,
                records_sha256=receipt["records_sha256"],
                inputs=receipt["inputs"],
                **metrics,
            )
        )
    )


def decisions(path):
    return [
        (r["key"], r["status"], r["reason"], r["selected"], r["amount_cents"])
        for r in read_records(path)
    ]


def deterministic(report):
    rows = {}
    for run in report["runs"]:
        key = run["entities"], run["policy"]
        if key in rows:
            raise ValueError(f"Duplicate balanced run {key}")
        rows[key] = {k: v for k, v in run.items() if k not in ("seconds", "peak_bytes")}
    if set(rows) != {(n, p) for n in (100, 10000, 250000) for p in POLICIES}:
        raise ValueError("Incomplete balanced grid")
    return report["protocol_sha256"], report["seed"], report["reversed_decisions_checked"], rows


def run(check=False):
    results = {
        "protocol_sha256": digest(PLAN),
        "seed": SEED,
        "python": platform.python_version(),
        "os": platform.system(),
        "sqlite": sqlite3.sqlite_version,
        "runs": [],
    }
    for size in (100, 10000, 250000):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "inputs"
            generate(folder, size)
            for name in POLICIES:
                raw = subprocess.check_output(
                    [sys.executable, __file__, str(folder), str(size), name]
                )
                row = json.loads(raw)
                results["runs"].append(row)
                print(name, size, row["seconds"], flush=True, file=sys.stderr)
            if size == 100:
                for src in folder.glob("*.csv"):
                    lines = src.read_bytes().splitlines(keepends=True)
                    src.write_bytes(lines[0] + b"".join(reversed(lines[1:])))
                for name, policy in POLICIES.items():
                    reverse = folder / (name + "-reverse")
                    reconcile(folder, reverse, policy)
                    assert decisions(reverse) == decisions(folder / name)
                results["reversed_decisions_checked"] = size * len(POLICIES)
    if check:
        saved = json.loads((REPORT / "benchmark.json").read_bytes())
        if deterministic(saved) != deterministic(results):
            raise ValueError("Balanced counts, input hashes or traces differ")
        print("All nine balanced runs matched.")
    else:
        print(json.dumps(results, indent=2))


def example():
    data = {"schema_version": 1, "policies": []}
    with TemporaryDirectory() as tmp:
        folder = Path(tmp) / "inputs"
        generate(folder)
        for name, policy in POLICIES.items():
            out = folder / name
            reconcile(folder, out, policy)
            receipt = verify(folder, out, policy)
            score(out, 10, name, folder)
            data["policies"].append(
                {
                    "name": name,
                    "summary": receipt["summary"],
                    "records": list(read_records(out)),
                    "receipt": receipt,
                }
            )
    (REPORT / "example.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    if len(sys.argv) == 4:
        worker(sys.argv[1], int(sys.argv[2]), sys.argv[3])
    elif sys.argv[1:] == ["example"]:
        example()
    elif sys.argv[1:] in ([], ["--check"]):
        run(check=bool(sys.argv[1:]))
    else:
        raise SystemExit("usage: python benchmark.py [example | --check]")
