import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from reconciliation import POLICIES, read_records, reconcile


class HandwrittenCases(unittest.TestCase):
    def test_boundary_values_and_equal_instants(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (
                folder / "ledger.csv"
            ).write_text("""invoice,entry,revision,state,usd,posted
A,x,009,approved,0.00,2026-01-01T23:30:00-02:00
B,y,11,pending,1.01,2026-01-01T12:00:00Z
C,z,001,approved,9999999999.99,2026-01-01T12:00:00Z
D,w,1,approved,0.01,2026-01-01T12:00:00Z
""")
            (
                folder / "portal.csv"
            ).write_text("""event,ticket,version,decision,cents,timestamp
x,A,9,approved,0,2026-01-02T01:30:00Z
y2,B,10,approved,101,2026-01-01T13:00:00Z
w2,D,2,approved,00002,2026-01-01T11:00:00Z
""")
            for name, policy in POLICIES.items():
                reconcile(folder, folder / name, policy)
                records = list(read_records(folder / name))
                self.assertEqual(
                    [(r["selected"], r["amount_cents"]) for r in records],
                    [("x", 0), (None, None), ("z", 999999999999), ("w2", 2)],
                )
                self.assertEqual(records[0]["lineage"][1]["disposition"], "duplicate")
                self.assertEqual(records[1]["reason"], "pending")

    def test_stored_report_arithmetic(self):
        results = json.loads(Path("reports/admin/benchmark.json").read_text())
        self.assertEqual(len(results["runs"]), 9)
        for run in results["runs"]:
            self.assertEqual(run["accounted"], run["rows"])
            self.assertEqual(run["entities"], run["accepted"] + run["quarantined"])
            self.assertEqual(
                run["eligible"] - run["missed"], run["accepted"] - run["errors"]
            )
            self.assertEqual(run["error_rate"], run["errors"] / run["accepted"])
