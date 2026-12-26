import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from reconciliation import POLICIES, read_records, reconcile, verify
from reconciliation.io import digest
from reconciliation.synthetic import generate


class Stress(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "paired"
        generate(self.folder, 1)
        self.ledger = self.folder / "ledger.csv"
        self.output = self.folder / "result"

    def test_group_limit(self):
        header, row, *_ = self.ledger.read_bytes().splitlines(keepends=True)
        self.ledger.write_bytes(header + row * 9998)
        reconcile(self.folder, self.output)
        self.assertEqual(next(read_records(self.output))["reason"], "approved")
        self.ledger.write_bytes(header + row * 9999)
        with self.assertRaisesRegex(ValueError, "10000"):
            reconcile(self.folder, self.folder / "oversize")
        self.assertFalse((self.folder / "oversize").exists())

    def test_unclosed_quote(self):
        import csv

        with self.ledger.open("ab") as f:
            f.write(b'"unfinished')
        with self.assertRaises(csv.Error):
            reconcile(self.folder, self.output)
        self.assertFalse(self.output.exists())

    def test_extra_file_and_receipt_tamper(self):
        reconcile(self.folder, self.output)
        extra = self.output / "extra.csv"
        extra.write_text("ignored?")
        with self.assertRaisesRegex(ValueError, "exactly two"):
            verify(self.folder, self.output)
        extra.unlink()
        (self.output / "receipt.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "receipt"):
            verify(self.folder, self.output)

    def test_history_and_latest_faults_together(self):
        self.ledger.write_text("""invoice,entry,revision,state,usd,posted
A,B,2,approved,3.00,2026-03-02T10:00:00Z
A,H,1,approved,NaN,2026-03-02T10:00:00Z
A,A,2,approved,4.00,2026-03-02T10:00:00Z
B,C,1,approved,0.10,2026-03-02T10:00:00Z
B,D,2,approved,1.00,2026-03-02T10:00:00Z
B,E,2,pending,2.00,2026-03-02T10:00:00Z
""")
        for name, policy in POLICIES.items():
            out = self.folder / name
            reconcile(self.folder, out, policy)
            a, b, _ = read_records(out)
            self.assertEqual(a["selected"], "A" if name == "latest" else None)
            self.assertEqual(b["reason"], "pending")
            self.assertIsNone(b["selected"])

    def test_frozen_sensitivity_arithmetic(self):
        data = json.loads(Path("reports/admin/sensitivity.json").read_text())
        self.assertEqual(
            data["protocol_sha256"], digest(Path("docs/sensitivity-protocol.md"))
        )
        self.assertEqual(len(data["pairs"]), 30)
        for pair in data["pairs"]:
            strict, review, latest = (
                pair["policies"][p] for p in ("strict", "review", "latest")
            )
            self.assertLessEqual(strict["accepted"], review["accepted"])
            self.assertLessEqual(review["accepted"], latest["accepted"])
            for result in pair["policies"].values():
                self.assertEqual(
                    result["eligible"] - result["missed"],
                    result["accepted"] - result["errors"],
                )
        for trial in data["timings"]:
            self.assertEqual(len(trial["repetitions"]), 3)
            self.assertEqual(
                len({r["records_sha256"] for r in trial["repetitions"]}), 1
            )
