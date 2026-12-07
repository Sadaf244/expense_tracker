import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from fastmcp import FastMCP

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_DIR = os.environ.get("DATA_DIR", "/tmp/expense_tracker")

os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.environ.get(
    "EXPENSES_DB_PATH",
    os.path.join(DATA_DIR, "expenses.db")
)
CATEGORIES_PATH = os.path.join(BASE_DIR, "categories.json")

DEFAULT_CATEGORIES = {
    "categories": [
        "Food", "Transport", "Shopping", "Bills",
        "Entertainment", "Health", "Other",
    ]
}

mcp = FastMCP("ExpenseTracker")


@contextmanager
def get_conn():
    """Open a connection, commit on success, and always close it."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                subcategory TEXT DEFAULT '',
                note TEXT DEFAULT ''
            )
            """
        )
        c.execute("CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses(date)")


def validate_date(value: str) -> str:
    """Ensure the date is YYYY-MM-DD so BETWEEN comparisons work correctly."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise ValueError(f"Invalid date '{value}'. Use YYYY-MM-DD format.")


init_db()


@mcp.tool()
def add_expense(
    date: str,
    amount: float,
    category: str,
    subcategory: str = "",
    note: str = "",
) -> dict:
    """Add a new expense entry. Date format: YYYY-MM-DD."""
    date = validate_date(date)
    if amount <= 0:
        raise ValueError("Amount must be greater than 0.")

    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO expenses(date, amount, category, subcategory, note) "
            "VALUES (?,?,?,?,?)",
            (date, amount, category, subcategory, note),
        )
        return {"status": "ok", "id": cur.lastrowid}


@mcp.tool()
def list_expenses(start_date: str, end_date: str) -> list[dict]:
    """List expense entries within an inclusive date range (YYYY-MM-DD)."""
    start_date = validate_date(start_date)
    end_date = validate_date(end_date)

    with get_conn() as c:
        rows = c.execute(
            """
            SELECT id, date, amount, category, subcategory, note
            FROM expenses
            WHERE date BETWEEN ? AND ?
            ORDER BY date ASC, id ASC
            """,
            (start_date, end_date),
        ).fetchall()
        return [dict(r) for r in rows]


@mcp.tool()
def summarize(
    start_date: str,
    end_date: str,
    category: str | None = None,
) -> list[dict]:
    """Summarize expenses by category within an inclusive date range (YYYY-MM-DD).
    Optionally filter to a single category."""
    start_date = validate_date(start_date)
    end_date = validate_date(end_date)

    query = """
        SELECT category, SUM(amount) AS total_amount, COUNT(*) AS count
        FROM expenses
        WHERE date BETWEEN ? AND ?
    """
    params: list = [start_date, end_date]

    if category:
        query += " AND category = ?"
        params.append(category)

    query += " GROUP BY category ORDER BY category ASC"

    with get_conn() as c:
        return [dict(r) for r in c.execute(query, params).fetchall()]


@mcp.resource("expense://categories", mime_type="application/json")
def categories() -> str:
    """List of expense categories. Read fresh each time so edits need no restart."""
    try:
        with open(CATEGORIES_PATH, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return json.dumps(DEFAULT_CATEGORIES)


if __name__ == "__main__":
    # Runs only with `uv run main.py`. `fastmcp dev` ignores this block and uses stdio.
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8000")),
    )