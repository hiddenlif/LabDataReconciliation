"""Disk-backed grouping, atomic publication and replay."""

import csv
import hashlib
import json
import sqlite3
from dataclasses import asdict
from itertools import groupby
from pathlib import Path
from tempfile import TemporaryDirectory

from .core import COLUMNS, POLICIES, Entry, decide


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def ingest(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        if tuple(next(reader, ())) != COLUMNS[path.name]:
            raise ValueError(f"Unexpected header in {path.name}")
        for line, row in enumerate(reader, 2):
            if len(row) != 6 or any(len(field) > 256 for field in row):
                raise ValueError(f"Malformed record {line} in {path.name}")
            if path.name == "portal.csv":
                row[0], row[1] = row[1], row[0]
            yield (*row, path.name, line)


def groups(db, folder):
    db.executescript("""
        PRAGMA cache_size=-16384;
        PRAGMA temp_store=FILE;
        CREATE TABLE entries(k TEXT,id TEXT,rev TEXT,state TEXT,amount TEXT,stamp TEXT,src TEXT,n INTEGER);
    """)
    for name in COLUMNS:
        db.executemany(
            "INSERT INTO entries VALUES (?,?,?,?,?,?,?,?)", ingest(folder / name)
        )
    db.executescript("""
        CREATE INDEX ids ON entries(id,k);
        CREATE TABLE collisions(id TEXT PRIMARY KEY);
        INSERT INTO collisions SELECT id FROM entries WHERE id != '' GROUP BY id HAVING min(k)!=max(k);
        CREATE INDEX invoices ON entries(k,src,n);
    """)
    rows = db.execute("""
        SELECT k,src,n,id,rev,state,amount,stamp,id IN (SELECT id FROM collisions)
        FROM entries ORDER BY k,src,n
    """)
    for key, batch in groupby(rows, lambda row: row[0]):
        entries = []
        for _, source, line, event, rev, state, amount, stamp, shared in batch:
            if len(entries) >= 10000:
                raise ValueError("Invoice exceeds 10000 records")
            entries.append(
                Entry(source, line, event, rev, state, amount, stamp, bool(shared))
            )
        yield key, entries


def reconcile(folder, output, policy=POLICIES["strict"]):
    folder, output = Path(folder), Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    inputs = {name: digest(folder / name) for name in COLUMNS}
    summary = {"rows": 0, "entities": 0, "accepted": 0, "quarantined": 0}
    with TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "bundle"
        stage.mkdir()
        path = stage / "records.jsonl"
        db = sqlite3.connect(Path(tmp) / "scratch.db")
        try:
            with path.open("w", encoding="utf8", newline="\n") as f:
                for key, entries in groups(db, folder):
                    record = decide(key, entries, policy)
                    summary["entities"] += 1
                    summary["rows"] += len(entries)
                    summary[record["status"]] += 1
                    f.write(json.dumps(record, separators=(",", ":")) + "\n")
        finally:
            db.close()
        if inputs != {name: digest(folder / name) for name in COLUMNS}:
            raise ValueError("Input changed during run")
        receipt = {
            "schema_version": 1,
            "policy": asdict(policy),
            "inputs": inputs,
            "summary": summary,
            "records_sha256": digest(path),
        }
        (stage / "receipt.json").write_text(
            json.dumps(receipt, indent=2) + "\n", encoding="utf8", newline="\n"
        )
        stage.rename(output)
    return receipt


def read_records(output):
    with (Path(output) / "records.jsonl").open(encoding="utf8") as f:
        for line in f:
            yield json.loads(line)


def verify(folder, output, policy=POLICIES["strict"]):
    """Rebuild from trusted inputs and a caller-specified policy."""
    output = Path(output)
    names = ("receipt.json", "records.jsonl")
    if output.is_symlink() or {p.name for p in output.iterdir()} != set(names):
        raise ValueError("Expected exactly two files in a local bundle")
    for name in names:
        path = output / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected regular file {name}")
    with TemporaryDirectory(dir=output.parent) as tmp:
        rebuilt = Path(tmp) / "replay"
        receipt = reconcile(folder, rebuilt, policy)
        for name in names:
            if digest(output / name) != digest(rebuilt / name):
                raise ValueError(f"Replay mismatch in {name}")
    return receipt
