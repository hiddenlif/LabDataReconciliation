"""Test evidence integrity independently of the full-scale run."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import benchmark
import sensitivity
from reconciliation import POLICIES, read_records, reconcile
from reconciliation.synthetic import generate


class ReplayAudit(unittest.TestCase):
    def test_balanced_rejects_duplicate_policy_and_ignores_resources(self):
        report = json.loads(Path("reports/admin/benchmark.json").read_bytes())
        expected = benchmark.deterministic(report)
        report["runs"][0]["seconds"] += 1
        report["runs"][0]["peak_bytes"] += 1000
        self.assertEqual(expected, benchmark.deterministic(report))
        report["runs"][1] = report["runs"][0]
        with self.assertRaises(ValueError):
            benchmark.deterministic(report)

    def test_sensitivity_requires_exact_grid(self):
        report = json.loads(Path("reports/admin/sensitivity.json").read_bytes())
        expected = sensitivity.deterministic(report)
        report["pairs"].reverse()
        self.assertEqual(expected, sensitivity.deterministic(report))
        report["pairs"][0] = report["pairs"][1]
        with self.assertRaises(ValueError):
            sensitivity.deterministic(report)

    def test_source_fields_and_winner_match(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "inputs"
            generate(folder, 10)
            out = folder / "latest"
            reconcile(folder, out, POLICIES["latest"])
            benchmark.score(out, 10, "latest", folder)
            record = next(read_records(out))
            sources = dict(benchmark.source_rows(folder, "ledger.csv"))
            sources.update(benchmark.source_rows(folder, "portal.csv"))
            pending = sources.copy()
            benchmark.audit_lineage(record, pending)
            self.assertEqual(len(pending), 36)
            old = record["lineage"][0]
            old["timestamp"] = "wrong"
            with self.assertRaises(AssertionError):
                benchmark.audit_lineage(record, sources.copy())
            old["timestamp"] = sources[old["source"], old["line"]][-1]
            old["disposition"] = "selected"
            with self.assertRaises(AssertionError):
                benchmark.audit_lineage(record, sources.copy())
