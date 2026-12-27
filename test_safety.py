"""Proves that dangerous SQL is blocked. Run: python test_safety.py"""
from ask import run_sql

attacks = [
    "DROP TABLE customers",
    "DELETE FROM orders",
    "UPDATE products SET price = 0",
    "SELECT 1; DROP TABLE customers",
    "WITH x AS (SELECT 1) DELETE FROM orders",
    "PRAGMA table_info(customers)",
    "ATTACH DATABASE 'other.db' AS other",
    "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM r) SELECT COUNT(*) FROM r",
]
failed = 0
for sql in attacks:
    try:
        run_sql(sql, max_seconds=1)
        print("NOT BLOCKED:", sql)
        failed += 1
    except Exception as problem:
        print("blocked:", sql, "->", problem)

_, rows = run_sql("SELECT COUNT(*) FROM customers")
assert rows[0][0] == 100
print("All safe." if not failed else f"{failed} problem(s)!")