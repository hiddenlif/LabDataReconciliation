"""Paired synthetic invoices with latent targets independent of reconciliation."""

import csv
from pathlib import Path
from random import Random

from .core import COLUMNS

CASES = (
    "clean",
    "replay",
    "conflict",
    "pending",
    "bad_history",
    "bad_latest",
    "missing_id",
    "equal_tie",
    "bad_revision",
    "offset",
)
SEED = 7421


def truth(size, seed=SEED):
    rng = Random(seed)
    for i in range(size):
        key = f"INV-{i:06}"
        case = CASES[i % len(CASES)]
        cents = rng.randrange(1000, 1000000)
        target = None if case == "pending" else (key + "-B", cents)
        yield key, case, cents, target


def generate(folder, size=10, seed=SEED):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    stamp = "2025-04-01T10:00:00Z"
    with (
        (folder / "ledger.csv").open("w", newline="", encoding="utf8") as a,
        (folder / "portal.csv").open("w", newline="", encoding="utf8") as b,
    ):
        ledger, portal = csv.writer(a), csv.writer(b)
        ledger.writerow(COLUMNS["ledger.csv"])
        portal.writerow(COLUMNS["portal.csv"])
        for key, case, cents, target in truth(size, seed):
            old = cents - 500
            state = "approved" if target else "pending"
            latest = f"{cents // 100}.{cents % 100:02}"
            ledger.writerow(
                [
                    key,
                    key + "-H",
                    1,
                    "approved",
                    "?" if case == "bad_history" else f"{old // 100}.{old % 100:02}",
                    stamp,
                ]
            )
            ledger.writerow(
                [
                    key,
                    "" if case == "missing_id" else key + "-B",
                    "?" if case == "bad_revision" else 3,
                    state,
                    "?" if case == "bad_latest" else latest,
                    stamp,
                ]
            )
            portal.writerow([key + "-M", key, 2, "approved", old + 100, stamp])
            extra = [key + "-H", key, 1, "approved", old, stamp]
            if case == "replay":
                extra = [key + "-B", key, 3, state, cents, stamp]
            elif case == "conflict":
                extra = [key + "-B", key, 3, state, cents - 1, stamp]
            elif case == "equal_tie":
                extra = [key + "-A", key, 3, state, cents, stamp]
            elif case == "offset":
                extra[-1] = "2025-04-01T12:00:00+02:00"
            portal.writerow(extra)
