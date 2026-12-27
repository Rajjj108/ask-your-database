"""Creates train.jsonl for day 6. Every SQL is run once to prove that it works."""
import json
import random
from pathlib import Path

from ask import build_prompt, run_sql

HERE = Path(__file__).parent
CATEGORIES = ["Electronics", "Books", "Clothing", "Home"]
CITIES = ["Delhi", "Mumbai", "Bhopal", "Pune", "Jaipur", "Indore"]
STATUSES = ["completed", "cancelled", "returned"]
JOIN = ("FROM order_items oi JOIN orders o ON o.id = oi.order_id "
        "JOIN products p ON p.id = oi.product_id JOIN customers c ON c.id = o.customer_id "
        "WHERE o.status = 'completed'")
REVENUE = "SUM(oi.quantity * oi.unit_price)"

pairs = []
for cat in CATEGORIES:
    pairs += [
        (f"Show all {cat} products with their prices", f"SELECT name, price FROM products WHERE category = '{cat}'"),
        (f"How much money did we make from {cat}?", f"SELECT {REVENUE} {JOIN} AND p.category = '{cat}'"),
        (f"Best selling {cat} item by quantity", f"SELECT p.name {JOIN} AND p.category = '{cat}' GROUP BY p.id ORDER BY SUM(oi.quantity) DESC LIMIT 1"),
        (f"Count the items we offer in {cat}", f"SELECT COUNT(*) FROM products WHERE category = '{cat}'"),
    ]
    for city in CITIES:
        pairs.append((f"{cat} sales in {city}", f"SELECT {REVENUE} {JOIN} AND p.category = '{cat}' AND c.city = '{city}'"))
for city in CITIES:
    pairs += [
        (f"Give me everyone living in {city}", f"SELECT name FROM customers WHERE city = '{city}'"),
        (f"Orders placed by people in {city}", f"SELECT COUNT(*) FROM orders o JOIN customers c ON c.id = o.customer_id WHERE c.city = '{city}'"),
        (f"Who spent the most in {city}?", f"SELECT c.name {JOIN} AND c.city = '{city}' GROUP BY c.id ORDER BY {REVENUE} DESC LIMIT 1"),
    ]
for month in range(1, 13):
    m = f"2026-{month:02d}"
    name = ["January", "February", "March", "April", "May", "June", "July", "August",
            "September", "October", "November", "December"][month - 1]
    pairs.append((f"Earnings during {name} 2026", f"SELECT {REVENUE} {JOIN} AND strftime('%Y-%m', o.order_date) = '{m}'"))
    for status in STATUSES:
        pairs.append((f"Count of {status} orders in {name}", f"SELECT COUNT(*) FROM orders WHERE status = '{status}' AND strftime('%Y-%m', order_date) = '{m}'"))
for n in [2, 3, 4, 7, 10]:
    pairs += [
        (f"Our {n} biggest customers by spending", f"SELECT c.name, {REVENUE} AS spent {JOIN} GROUP BY c.id ORDER BY spent DESC LIMIT {n}"),
        (f"The {n} priciest products", f"SELECT name, price FROM products ORDER BY price DESC LIMIT {n}"),
        (f"{n} products that earn the most", f"SELECT p.name, {REVENUE} AS revenue {JOIN} GROUP BY p.id ORDER BY revenue DESC LIMIT {n}"),
    ]

tests = {c["question"].lower() for c in json.loads((HERE / "questions.json").read_text(encoding="utf-8"))}
pairs = [(q, s) for q, s in pairs if q.lower() not in tests]
random.seed(1)
random.shuffle(pairs)

with open(HERE / "train.jsonl", "w", encoding="utf-8") as f:
    for question, sql in pairs:
        run_sql(sql)
        f.write(json.dumps({"prompt": build_prompt(question), "sql": sql + ";"}) + "\n")
print(f"Wrote {len(pairs)} examples to train.jsonl")