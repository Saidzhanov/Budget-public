"""Preview and atomically confirm a monthly distribution from Gross."""

import json
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import date

from ledger import Ledger, Operation


SCHEMA = """
CREATE TABLE IF NOT EXISTS budget_batches (
    id TEXT PRIMARY KEY NOT NULL,
    request TEXT NOT NULL
) STRICT;

CREATE TABLE IF NOT EXISTS budget_batch_entries (
    batch_id TEXT NOT NULL REFERENCES budget_batches(id),
    position INTEGER NOT NULL,
    entry_id TEXT NOT NULL UNIQUE REFERENCES entries(id),
    PRIMARY KEY (batch_id, position)
) STRICT;
"""


class BudgetChanged(ValueError):
    """The balances in the preview changed before confirmation."""


@dataclass(frozen=True)
class BudgetTarget:
    account: str
    monthly_norm: int
    kind: str = "budget"


@dataclass(frozen=True)
class BudgetLine:
    target: BudgetTarget
    carried: int

    @property
    def suggested(self) -> int:
        if self.target.kind == "reserve":
            return self.target.monthly_norm
        return max(0, self.target.monthly_norm - self.carried)

    @property
    def deficit(self) -> int:
        return max(0, -self.carried)


@dataclass(frozen=True)
class BudgetDraft:
    booked_on: date
    gross: str
    carried_gross: int
    income: tuple[tuple[str, int], ...]
    lines: tuple[BudgetLine, ...]

    @property
    def available(self) -> int:
        return self.carried_gross + sum(amount for _, amount in self.income)

    def remaining(self, allocations: dict[str, int]) -> int:
        return self.available - sum(allocations.values())


class MonthlyBudget:
    def __init__(self, ledger: Ledger):
        self.ledger = ledger
        with closing(ledger._connect()) as db:
            db.executescript(SCHEMA)

    @staticmethod
    def _preview(db, booked_on, gross, targets):
        if type(booked_on) is not date:
            raise ValueError("A calendar date is required")
        selected = {target.account for target in targets}
        if len(selected) != len(targets):
            raise ValueError("Budget targets must be unique")
        balances = {account: (kind, -amount) for account, kind, amount in db.execute("""
            SELECT a.id, a.kind, COALESCE(SUM(CASE WHEN e.booked_on <= ? THEN p.cad_minor END), 0)
            FROM accounts a LEFT JOIN postings p ON p.account_id = a.id
            LEFT JOIN entries e ON e.id = p.entry_id
            GROUP BY a.id ORDER BY a.id
        """, (booked_on.isoformat(),))}
        if gross not in balances or balances[gross][0] != "gross":
            raise ValueError("Gross account is required")
        lines = []
        for target in targets:
            if target.account not in balances or balances[target.account][0] != "budget":
                raise ValueError("Unknown budget target")
            if target.kind not in {"budget", "reserve"}:
                raise ValueError("Unknown allocation type")
            if type(target.monthly_norm) is not int or target.monthly_norm < 0:
                raise ValueError("Monthly norms must be nonnegative integers in book minor units")
            lines.append(BudgetLine(target, balances[target.account][1]))
        income = tuple(
            (account, amount) for account, (kind, amount) in balances.items()
            if kind == "income" and amount
        )
        return BudgetDraft(booked_on, gross, balances[gross][1], income, tuple(lines))

    def preview(self, booked_on: date, gross: str, targets: tuple[BudgetTarget, ...]) -> BudgetDraft:
        with closing(self.ledger._connect()) as db:
            return self._preview(db, booked_on, gross, targets)

    def confirm(self, batch_id: str, draft: BudgetDraft, allocations: dict[str, int], *, check_targets=None) -> tuple[str, ...]:
        if not batch_id.strip():
            raise ValueError("Batch ID is required")
        if set(allocations) != {line.target.account for line in draft.lines}:
            raise ValueError("Provide one amount for each budget target")
        if any(type(value) is not int or value < 0 for value in allocations.values()):
            raise ValueError("Allocations must be nonnegative integers in book minor units")
        if draft.remaining(allocations) != 0:
            raise ValueError("Gross must be zero after distribution")

        request = json.dumps({"draft": asdict(draft), "allocations": allocations},
                             sort_keys=True, default=date.isoformat)
        with closing(self.ledger._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            stored = db.execute("SELECT request FROM budget_batches WHERE id = ?", (batch_id,)).fetchone()
            if stored is not None:
                if stored[0] != request:
                    raise ValueError("Batch ID already used for a different plan")
                return tuple(row[0] for row in db.execute("""
                    SELECT entry_id FROM budget_batch_entries WHERE batch_id = ? ORDER BY position
                """, (batch_id,)))

            if check_targets is not None:
                check_targets(db, draft)
            fresh = self._preview(db, draft.booked_on, draft.gross,
                                  tuple(line.target for line in draft.lines))
            if fresh != draft:
                raise BudgetChanged("Balances changed; review the updated budget")
            if db.execute("SELECT 1 FROM entries WHERE kind = 'grossing' AND booked_on > ? LIMIT 1",
                          (draft.booked_on.isoformat(),)).fetchone():
                raise ValueError("A later Grossing exists; confirm the budget on a later date")

            operations = [
                ("grossing", draft.gross, account, abs(amount), amount < 0)
                for account, amount in draft.income
            ]
            operations.extend(
                (line.target.kind, line.target.account, draft.gross, allocations[line.target.account], False)
                for line in draft.lines if allocations[line.target.account]
            )
            if not operations:
                raise ValueError("There are no budget operations to post")
            db.execute("INSERT INTO budget_batches VALUES (?, ?)", (batch_id, request))
            ids = []
            for position, (kind, sender, recipient, amount, reverse) in enumerate(operations, 1):
                entry_id = f"monthly:{batch_id}:{position}"
                self.ledger._insert_operation(db, Operation(
                    entry_id, draft.booked_on, kind, sender, recipient, amount, reversal=reverse,
                ))
                db.execute("INSERT INTO budget_batch_entries VALUES (?, ?, ?)",
                           (batch_id, position, entry_id))
                ids.append(entry_id)
            return tuple(ids)
