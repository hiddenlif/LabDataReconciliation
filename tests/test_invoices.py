import csv
import json
import random
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark import score
from reconciliation import POLICIES, Policy, read_records, reconcile, verify
from reconciliation.io import digest
from reconciliation.synthetic import generate


class Invoices(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "in"
        generate(self.folder)

    def edit(self, name, change):
        path = self.folder / name
        with path.open(newline="", encoding="utf8") as f:
            rows = list(csv.reader(f))
        change(rows)
        with path.open("w", newline="", encoding="utf8") as f:
            csv.writer(f).writerows(rows)

    def run_case(self, name="strict"):
        output = self.root / name
        reconcile(self.folder, output, POLICIES[name])
        return list(read_records(output))

    def test_example_replays_and_matches_frozen_trace(self):
        example = json.loads(Path("reports/admin/example.json").read_text())
        for p in example["policies"]:
            name = p["name"]
            records = self.run_case(name)
            self.assertEqual(records, p["records"])
            self.assertEqual(
                verify(self.folder, self.root / name, POLICIES[name]), p["receipt"]
            )
            score(self.root / name, 10, name, self.folder)
            for r in records:
                self.assertEqual(
                    sum(e["disposition"] == "selected" for e in r["lineage"]),
                    int(r["status"] == "accepted"),
                )
                for e in r["lineage"]:
                    with (self.folder / e["source"]).open(
                        newline="", encoding="utf8"
                    ) as f:
                        raw = list(csv.reader(f))[e["line"] - 1]
                    if e["source"] == "portal.csv":
                        raw[0], raw[1] = raw[1], raw[0]
                    self.assertEqual(
                        raw,
                        [
                            r["key"],
                            e["id"],
                            e["revision"],
                            e["state"],
                            e["amount"],
                            e["timestamp"],
                        ],
                    )

    def test_shared_event_blocks_both_invoices(self):
        self.edit("ledger.csv", lambda rows: rows[1].__setitem__(1, "INV-000001-H"))
        for name in POLICIES:
            records = self.run_case(name)
            self.assertEqual([r["reason"] for r in records[:2]], ["shared_id"] * 2)
            self.assertEqual(records[-1]["status"], "accepted")

    def test_adversarial_latest(self):
        for col, bad, reason in [
            (0, " ", "invalid_key"),
            (1, "=1+1", "invalid_id"),
            (2, "٣", "invalid_revision"),
            (2, "3.5", "invalid_revision"),
            (3, "Approved", "invalid_state"),
            (4, "1e3", "invalid_amount"),
            (4, "-5.00", "invalid_amount"),
            (4, "1.001", "invalid_amount"),
            (5, "2025-01-01T10:00", "missing_offset"),
            (5, "garbage", "invalid_timestamp"),
        ]:
            with self.subTest(value=bad), TemporaryDirectory(dir=self.root) as tmp:
                self.folder = Path(tmp) / "in"
                generate(self.folder, 1)
                self.edit(
                    "ledger.csv",
                    lambda rows, col=col, bad=bad: rows[2].__setitem__(col, bad),
                )
                out = Path(tmp) / "out"
                reconcile(self.folder, out, POLICIES["latest"])
                record = next(read_records(out))
                self.assertEqual(record["reason"], reason)
                self.assertIsNone(record["selected"])

    def test_malformed_file_has_no_partial_output(self):
        self.edit("portal.csv", lambda rows: rows[-1].pop())
        with self.assertRaises(ValueError):
            self.run_case()
        self.assertFalse((self.root / "strict").exists())

    def test_modified_trace_even_with_rehashed_receipt(self):
        self.run_case()
        out = self.root / "strict"
        path = out / "records.jsonl"
        path.write_bytes(path.read_bytes().replace(b"INV-000000", b"INV-900000"))
        receipt = out / "receipt.json"
        data = json.loads(receipt.read_text())
        data["records_sha256"] = digest(path)
        receipt.write_text(json.dumps(data, indent=2) + "\n", newline="\n")
        with self.assertRaisesRegex(ValueError, "Replay mismatch"):
            verify(self.folder, out)

    def test_changed_input_or_wrong_policy(self):
        self.run_case()
        with self.assertRaises(ValueError):
            verify(self.folder, self.root / "strict", POLICIES["latest"])
        self.edit("ledger.csv", lambda rows: rows[1].__setitem__(4, "0.00"))
        with self.assertRaises(ValueError):
            verify(self.folder, self.root / "strict")
        with self.assertRaises(FileExistsError):
            self.run_case()

    def test_random_order_and_replay(self):
        for seed in range(20):
            with self.subTest(seed=seed), TemporaryDirectory(dir=self.root) as tmp:
                self.folder = Path(tmp) / "in"
                generate(self.folder, 30, seed)
                rng = random.Random(seed)
                for name, p in POLICIES.items():
                    for src in ("ledger.csv", "portal.csv"):

                        def reorder(rows, rng=rng):
                            body = rows[1:]
                            body.append(list(rng.choice(body)))
                            rng.shuffle(body)
                            rows[1:] = body

                        self.edit(src, reorder)
                    out = Path(tmp) / name
                    reconcile(self.folder, out, p)
                    records = list(read_records(out))
                    baseline = Path(tmp) / (name + "-base")
                    clean = Path(tmp) / (name + "-clean")
                    generate(clean, 30, seed)
                    reconcile(clean, baseline, p)
                    for a, b in zip(records, read_records(baseline), strict=True):
                        for r in (a, b):
                            r.pop("lineage")
                        self.assertEqual(a, b)

    def test_custom_policy(self):
        with self.assertRaises(ValueError):
            Policy("custom", "false")
        custom = Policy("custom", break_ties=True)
        summary = reconcile(self.folder, self.root / "custom", custom)["summary"]
        self.assertEqual(summary["accepted"], 5)
