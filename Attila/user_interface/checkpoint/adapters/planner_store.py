"""Local SQLite Financial Planner store for Warren.

Stores monthly income, monthly savings goal, category budgets, and recurring
fixed bills keyed by ``profile_id`` (``"guest"`` or signed-in user ID).
Defaults to ``Attila/user_interface/warren_local.db`` and supports ``:memory:``
for unit tests.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .._paths import get_local_db_path

DEFAULT_MONTHLY_INCOME_HUF = 320_000
DEFAULT_MONTHLY_SAVINGS_GOAL_HUF = 50_000
DEFAULT_CATEGORY_BUDGETS_HUF: dict[str, int] = {
    "groceries": 55_000,
    "treats": 18_000,
    "delivery": 15_000,
    "coffee": 12_000,
    "transport": 14_000,
}
DEFAULT_FIXED_BILLS: list[tuple[str, int, int]] = [
    ("Rent", 110_000, 1),
    ("Utilities", 18_000, 10),
    ("Transit Pass", 9_500, 1),
    ("Phone & Internet", 8_500, 15),
]


@dataclass
class FixedBill:
    """A recurring monthly fixed expense."""

    id: int
    name: str
    amount_huf: int
    due_day: int = 1


@dataclass
class FinancialPlan:
    """User's monthly financial plan and derived Safe-to-Spend metrics."""

    profile_id: str
    monthly_income_huf: int
    monthly_savings_goal_huf: int
    category_budgets_huf: dict[str, int] = field(default_factory=dict)
    fixed_bills: list[FixedBill] = field(default_factory=list)

    @property
    def total_fixed_bills_huf(self) -> int:
        return sum(max(0, b.amount_huf) for b in self.fixed_bills)

    @property
    def disposable_income_huf(self) -> int:
        return self.monthly_income_huf - self.total_fixed_bills_huf - self.monthly_savings_goal_huf

    @property
    def daily_safe_spend_huf(self) -> int:
        return max(0, self.disposable_income_huf // 30)


class PlannerStore:
    """SQLite-backed Financial Planner store keyed by ``profile_id``."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self._is_memory = str(db_path) == ":memory:"
        self.db_path = ":memory:" if self._is_memory else str(db_path or get_local_db_path())
        self._mem_conn: Optional[sqlite3.Connection] = None
        if self._is_memory:
            self._mem_conn = sqlite3.connect(":memory:")
            self._mem_conn.row_factory = sqlite3.Row
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        if self._mem_conn is not None:
            return self._mem_conn
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _close_if_needed(self, conn: sqlite3.Connection) -> None:
        if self._mem_conn is None:
            conn.close()

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS budget_plans (
                    profile_id TEXT PRIMARY KEY,
                    monthly_income_huf INTEGER NOT NULL,
                    monthly_savings_goal_huf INTEGER NOT NULL,
                    category_budgets_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS fixed_bills (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    amount_huf INTEGER NOT NULL,
                    due_day INTEGER NOT NULL DEFAULT 1
                )
                """
            )
            conn.commit()
        finally:
            self._close_if_needed(conn)

    def _seed_default_plan(self, conn: sqlite3.Connection, profile_id: str) -> None:
        conn.execute(
            """
            INSERT INTO budget_plans (
                profile_id, monthly_income_huf, monthly_savings_goal_huf, category_budgets_json
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                profile_id,
                DEFAULT_MONTHLY_INCOME_HUF,
                DEFAULT_MONTHLY_SAVINGS_GOAL_HUF,
                json.dumps(DEFAULT_CATEGORY_BUDGETS_HUF),
            ),
        )
        for name, amount, due_day in DEFAULT_FIXED_BILLS:
            conn.execute(
                """
                INSERT INTO fixed_bills (profile_id, name, amount_huf, due_day)
                VALUES (?, ?, ?, ?)
                """,
                (profile_id, name, amount, due_day),
            )
        conn.commit()

    def load_plan(self, profile_id: str = "guest") -> FinancialPlan:
        """Load the ``FinancialPlan`` for ``profile_id`` (seeding starter defaults if new)."""
        pid = (profile_id or "guest").strip() or "guest"
        conn = self._connect()
        try:
            row = conn.execute(
                """
                SELECT profile_id, monthly_income_huf, monthly_savings_goal_huf, category_budgets_json
                FROM budget_plans
                WHERE profile_id = ?
                """,
                (pid,),
            ).fetchone()
            if row is None:
                self._seed_default_plan(conn, pid)
                row = conn.execute(
                    """
                    SELECT profile_id, monthly_income_huf, monthly_savings_goal_huf, category_budgets_json
                    FROM budget_plans
                    WHERE profile_id = ?
                    """,
                    (pid,),
                ).fetchone()

            bill_rows = conn.execute(
                """
                SELECT id, name, amount_huf, due_day
                FROM fixed_bills
                WHERE profile_id = ?
                ORDER BY due_day ASC, id ASC
                """,
                (pid,),
            ).fetchall()
        finally:
            self._close_if_needed(conn)

        assert row is not None
        try:
            cat_budgets = {
                str(k): int(v)
                for k, v in json.loads(str(row["category_budgets_json"])).items()
            }
        except (ValueError, TypeError):
            cat_budgets = dict(DEFAULT_CATEGORY_BUDGETS_HUF)

        bills = [
            FixedBill(
                id=int(b["id"]),
                name=str(b["name"]),
                amount_huf=int(b["amount_huf"]),
                due_day=int(b["due_day"]),
            )
            for b in bill_rows
        ]
        return FinancialPlan(
            profile_id=str(row["profile_id"]),
            monthly_income_huf=int(row["monthly_income_huf"]),
            monthly_savings_goal_huf=int(row["monthly_savings_goal_huf"]),
            category_budgets_huf=cat_budgets,
            fixed_bills=bills,
        )

    def save_plan(self, plan: FinancialPlan) -> FinancialPlan:
        """Persist income, savings goal, and category budgets for ``plan.profile_id``."""
        pid = (plan.profile_id or "guest").strip() or "guest"
        income = max(0, int(plan.monthly_income_huf))
        savings = max(0, int(plan.monthly_savings_goal_huf))
        cats = {str(k).lower(): max(0, int(v)) for k, v in plan.category_budgets_huf.items()}

        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO budget_plans (
                    profile_id, monthly_income_huf, monthly_savings_goal_huf, category_budgets_json
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(profile_id) DO UPDATE SET
                    monthly_income_huf = excluded.monthly_income_huf,
                    monthly_savings_goal_huf = excluded.monthly_savings_goal_huf,
                    category_budgets_json = excluded.category_budgets_json
                """,
                (pid, income, savings, json.dumps(cats)),
            )
            conn.commit()
        finally:
            self._close_if_needed(conn)
        return self.load_plan(pid)

    def add_fixed_bill(
        self,
        profile_id: str,
        name: str,
        amount_huf: int,
        due_day: int = 1,
    ) -> FixedBill:
        """Add a recurring fixed bill for ``profile_id``."""
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValueError("Please enter a bill name.")
        amt = int(amount_huf)
        if amt <= 0:
            raise ValueError("Bill amount must be greater than 0 Ft.")
        day = max(1, min(31, int(due_day)))
        pid = (profile_id or "guest").strip() or "guest"

        # Ensure plan exists first so starter bills are not re-seeded later
        self.load_plan(pid)

        conn = self._connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO fixed_bills (profile_id, name, amount_huf, due_day)
                VALUES (?, ?, ?, ?)
                """,
                (pid, clean_name, amt, day),
            )
            conn.commit()
            bill_id = int(cur.lastrowid or 0)
        finally:
            self._close_if_needed(conn)

        return FixedBill(id=bill_id, name=clean_name, amount_huf=amt, due_day=day)

    def delete_fixed_bill(self, bill_id: int) -> None:
        """Delete a fixed bill by ID."""
        conn = self._connect()
        try:
            conn.execute("DELETE FROM fixed_bills WHERE id = ?", (int(bill_id),))
            conn.commit()
        finally:
            self._close_if_needed(conn)

    def update_category_budget(
        self,
        profile_id: str,
        category: str,
        amount_huf: int,
    ) -> FinancialPlan:
        """Update a single category budget and persist."""
        plan = self.load_plan(profile_id)
        plan.category_budgets_huf[category.strip().lower()] = max(0, int(amount_huf))
        return self.save_plan(plan)
