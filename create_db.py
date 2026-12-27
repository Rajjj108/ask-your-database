"""Creates shop.db with fake data. Run it again any time to reset the database."""
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "shop.db"


def main():
    random.seed(42)  # same "random" data on every computer
    DB_PATH.unlink(missing_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
    CREATE TABLE customers (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL,
        city TEXT NOT NULL, signup_date TEXT NOT NULL);
    CREATE TABLE products (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL,
        category TEXT NOT NULL, price REAL NOT NULL);
    CREATE TABLE orders (
        id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(id),
        order_date TEXT NOT NULL, status TEXT NOT NULL);
    CREATE TABLE order_items (
        id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id),
        product_id INTEGER NOT NULL REFERENCES products(id),
        quantity INTEGER NOT NULL, unit_price REAL NOT NULL);
    """)

    first_names = ["Aarav", "Diya", "Rohan", "Isha", "Kabir", "Meera", "Arjun", "Sana", "Vikram", "Neha"]
    last_names = ["Sharma", "Verma", "Patel", "Singh", "Gupta", "Khan", "Iyer", "Das"]
    cities = ["Delhi", "Mumbai", "Bhopal", "Pune", "Jaipur", "Indore"]

    def random_day(start, end):
        return start + timedelta(days=random.randint(0, (end - start).days))

    customers = []
    for i in range(1, 101):
        name = f"{random.choice(first_names)} {random.choice(last_names)}"
        signup = random_day(date(2024, 1, 1), date(2025, 12, 31))
        customers.append((i, name, random.choice(cities), signup.isoformat()))
    conn.executemany("INSERT INTO customers VALUES (?,?,?,?)", customers)

    catalog = {
        "Electronics": [("Headphones", 1499), ("Keyboard", 899), ("Mouse", 499), ("Webcam", 1999), ("Speaker", 2499)],
        "Books": [("Python Basics", 450), ("SQL Guide", 399), ("Novel", 299), ("Cookbook", 550)],
        "Clothing": [("T-Shirt", 399), ("Jeans", 1299), ("Jacket", 2199), ("Cap", 249)],
        "Home": [("Lamp", 799), ("Mug", 199), ("Cushion", 349), ("Clock", 649)],
    }
    products = []
    for category, items in catalog.items():
        for name, price in items:
            products.append((len(products) + 1, name, category, float(price)))
    conn.executemany("INSERT INTO products VALUES (?,?,?,?)", products)

    item_id = 1
    for order_id in range(1, 1001):
        status = random.choices(["completed", "cancelled", "returned"], weights=[85, 10, 5])[0]
        day = random_day(date(2026, 1, 1), date(2026, 12, 26))
        conn.execute("INSERT INTO orders VALUES (?,?,?,?)",
                     (order_id, random.randint(1, 95), day.isoformat(), status))  # 96-100 never order
        for product in random.sample(products, random.randint(1, 4)):
            conn.execute("INSERT INTO order_items VALUES (?,?,?,?,?)",
                         (item_id, order_id, product[0], random.randint(1, 3), product[3]))
            item_id += 1

    conn.commit()
    conn.close()
    print(f"Created {DB_PATH.name}: 100 customers, {len(products)} products, 1000 orders, {item_id - 1} order items")


if __name__ == "__main__":
    main()