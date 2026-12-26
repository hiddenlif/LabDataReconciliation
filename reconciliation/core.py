"""Invoice export adapters and pure group decisions."""

import re
from dataclasses import dataclass
from datetime import datetime

COLUMNS = {
    "ledger.csv": ("invoice", "entry", "revision", "state", "usd", "posted"),
    "portal.csv": ("event", "ticket", "version", "decision", "cents", "timestamp"),
}


@dataclass(frozen=True)
class Policy:
    name: str
    allow_invalid_history: bool = False
    break_ties: bool = False

    def __post_init__(self):
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", self.name):
            raise ValueError("Invalid policy name")
        if (
            type(self.allow_invalid_history) is not bool
            or type(self.break_ties) is not bool
        ):
            raise ValueError("Policy flags must be booleans")


POLICIES = {
    p.name: p
    for p in (Policy("strict"), Policy("review", True), Policy("latest", True, True))
}


def ordinal(value):
    return int(value) if re.fullmatch(r"[0-9]{1,12}", value) else None


def identifier(value):
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value))


@dataclass(frozen=True)
class Entry:
    source: str
    line: int
    id: str
    revision: str
    state: str
    amount: str
    timestamp: str
    collision: bool = False

    def cents(self):
        if self.source == "portal.csv":
            return ordinal(self.amount)
        if re.fullmatch(r"[0-9]{1,10}\.[0-9]{2}", self.amount):
            return int(self.amount.replace(".", ""))

    def invalid(self):
        if not identifier(self.id):
            return "invalid_id"
        if self.cents() is None:
            return "invalid_amount"
        try:
            if datetime.fromisoformat(self.timestamp).tzinfo is None:
                return "missing_offset"
        except ValueError:
            return "invalid_timestamp"
        if self.state not in ("approved", "pending"):
            return "invalid_state"

    def identity(self):
        return (
            self.id,
            ordinal(self.revision),
            self.state,
            self.cents(),
            datetime.fromisoformat(self.timestamp),
        )


def decide(key, entries, policy):
    """Return one decision and every contributing source coordinate."""

    def result(reason, winner=None):
        lineage = []
        for entry in entries:
            disposition = "quarantined"
            if winner:
                if entry is winner:
                    disposition = "selected"
                elif entry.invalid():
                    disposition = "invalid"
                elif entry.identity() == winner.identity():
                    disposition = "duplicate"
                elif ordinal(entry.revision) == highest:
                    disposition = "competing"
                else:
                    disposition = "superseded"
            lineage.append(dict(vars(entry), disposition=disposition))
        return {
            "key": key,
            "status": "accepted" if winner else "quarantined",
            "reason": reason,
            "selected": winner.id if winner else None,
            "amount_cents": winner.cents() if winner else None,
            "lineage": lineage,
        }

    if not identifier(key):
        return result("invalid_key")
    if any(e.collision for e in entries):
        return result("shared_id")
    revisions = [ordinal(e.revision) for e in entries]
    if None in revisions:
        return result("invalid_revision")
    highest = max(revisions)
    candidates = []
    ignored = False
    for e, revision in zip(entries, revisions):
        issue = e.invalid()
        if issue:
            if revision == highest or not policy.allow_invalid_history:
                return result(issue)
            ignored = True
        if revision == highest:
            if e.state != "approved":
                return result("pending")
            candidates.append(e)
    if len({e.identity() for e in candidates}) > 1:
        if not policy.break_ties:
            return result("ambiguous_latest")
        return result(
            "tie_broken",
            min(
                candidates,
                key=lambda e: (e.id, e.cents(), e.identity(), e.source, e.line),
            ),
        )
    return result("invalid_history_ignored" if ignored else "approved", candidates[0])
