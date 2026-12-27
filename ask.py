"""The brain: question -> SQL (from Ollama) -> safety check -> run -> retry once."""
import re
import sqlite3
import time
from pathlib import Path

import requests

DB_PATH = Path(__file__).parent / "shop.db"
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "qwen2.5-coder:3b"
TODAY = "2026-12-27"  # fixed, so that test answers never change
MAX_ROWS = 200

SCHEMA = """
customers(id, name, city, signup_date)
products(id, name, category, price)
orders(id, customer_id -> customers.id, order_date, status)
order_items(id, order_id -> orders.id, product_id -> products.id, quantity, unit_price)
"""

EXTRA_HELP = """
Rules:
- status is one of 'completed', 'cancelled', 'returned'.
- Revenue (sales) = SUM(order_items.quantity * order_items.unit_price), only for orders with status 'completed'.
- category is one of 'Electronics', 'Books', 'Clothing', 'Home'.
- Dates are text 'YYYY-MM-DD'. Use strftime for months.
- Return only the columns the question asks for.
- "Product price" means products.price. Use order_items.unit_price only for money from sales.

Example question: Total revenue from Books
Example SQL: SELECT SUM(oi.quantity * oi.unit_price) FROM order_items oi JOIN orders o ON o.id = oi.order_id JOIN products p ON p.id = oi.product_id WHERE o.status = 'completed' AND p.category = 'Books';
"""


def build_prompt(question, improved=True, error=None, bad_sql=None, schema=None):
    prompt = f"You write SQLite queries. Today is {TODAY}.\nTables:\n{schema or SCHEMA}"
    if improved and not schema:  # shop rules make no sense for uploaded files
        prompt += EXTRA_HELP
    prompt += f"\nQuestion: {question}\n"
    if error:
        prompt += f"Your previous SQL was:\n{bad_sql}\nIt failed with: {error}\nFix it.\n"
    prompt += "Reply with one SELECT statement only. No explanation."
    return prompt


def call_model(prompt, model=MODEL):
    response = requests.post(
        OLLAMA_URL,
        json={"model": model, "prompt": prompt, "stream": False,
              "options": {"temperature": 0, "num_ctx": 2048, "num_predict": 300}},
        timeout=300,
    )
    response.raise_for_status()
    return response.json()["response"]


def clean_sql(text):
    """Models often wrap SQL in ``` fences. Keep only the SQL."""
    match = re.search(r"```(?:sql|sqlite)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if match:
        text = match.group(1)
    return text.strip().rstrip(";").strip()


def check_sql(sql):
    """Safety layer 1: a quick look at the text."""
    if not sql:
        raise ValueError("The model returned no SQL.")
    if not re.match(r"(select|with)\b", sql, re.IGNORECASE):
        raise ValueError("Only SELECT queries are allowed.")


def _only_reading(action, *args):
    """Safety layer 2: SQLite asks this function before doing anything."""
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ,
               sqlite3.SQLITE_FUNCTION, 33}  # 33 = recursive query
    return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY


def run_sql(sql, max_seconds=5, db_path=DB_PATH):
    check_sql(sql)
    # Safety layer 3: the file itself is opened read-only.
    conn = sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        conn.set_authorizer(_only_reading)
        # Safety layer 4: stop queries that run too long.
        deadline = time.monotonic() + max_seconds
        conn.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
        cursor = conn.execute(sql)  # refuses more than one statement
        columns = [c[0] for c in cursor.description]
        return columns, cursor.fetchmany(MAX_ROWS)  # layer 5: row limit
    finally:
        conn.close()


def ask(question, model=MODEL, improved=True, db_path=DB_PATH, schema=None):
    """Returns a dict with sql, columns, rows, error, retried."""
    sql, error = None, None
    for attempt in range(2):  # first try + one retry
        prompt = build_prompt(question, improved, error, sql, schema)
        sql = clean_sql(call_model(prompt, model))
        try:
            columns, rows = run_sql(sql, db_path=db_path)
            return {"sql": sql, "columns": columns, "rows": rows, "error": None, "retried": attempt == 1}
        except (ValueError, sqlite3.Error, sqlite3.Warning) as problem:
            error = str(problem)
    return {"sql": sql, "columns": [], "rows": [], "error": error, "retried": True}


if __name__ == "__main__":
    result = ask(input("Ask a question: "))
    print(result["sql"])
    print(result["error"] or result["rows"])