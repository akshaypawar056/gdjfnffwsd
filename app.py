import os
import time
from decimal import Decimal
from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from mysql.connector import Error

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-secret-key")

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "mysql"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "shopuser"),
    "password": os.getenv("DB_PASSWORD", "shoppass"),
    "database": os.getenv("DB_NAME", "shopdb"),
}

def get_connection():
    return mysql.connector.connect(**DB_CONFIG)

def initialize_database():
    # Retry while MySQL starts, which is useful in Docker/Kubernetes.
    for attempt in range(30):
        try:
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS products (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(150) NOT NULL,
                    description TEXT,
                    price DECIMAL(10,2) NOT NULL,
                    stock INT NOT NULL DEFAULT 0
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    customer_name VARCHAR(150) NOT NULL,
                    customer_email VARCHAR(190) NOT NULL,
                    total DECIMAL(10,2) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS order_items (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    order_id INT NOT NULL,
                    product_id INT NOT NULL,
                    quantity INT NOT NULL,
                    unit_price DECIMAL(10,2) NOT NULL,
                    FOREIGN KEY (order_id) REFERENCES orders(id),
                    FOREIGN KEY (product_id) REFERENCES products(id)
                )
            """)
            cur.execute("SELECT COUNT(*) FROM products")
            if cur.fetchone()[0] == 0:
                cur.executemany(
                    "INSERT INTO products (name, description, price, stock) VALUES (%s,%s,%s,%s)",
                    [
                        ("Wireless Mouse", "Ergonomic USB wireless mouse", 599.00, 25),
                        ("Mechanical Keyboard", "Compact mechanical keyboard", 2499.00, 12),
                        ("USB-C Hub", "6-in-1 USB-C adapter", 1499.00, 18),
                        ("Bluetooth Headphones", "Over-ear wireless headphones", 3299.00, 10),
                    ],
                )
            conn.commit()
            cur.close()
            conn.close()
            print("Database initialized.")
            return
        except Error as exc:
            print(f"MySQL not ready ({attempt + 1}/30): {exc}")
            time.sleep(3)
    raise RuntimeError("Could not connect to MySQL after retries")

@app.route("/")
def index():
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM products ORDER BY id")
    products = cur.fetchall()
    cur.close()
    conn.close()
    return render_template("index.html", products=products, cart=session.get("cart", {}))

@app.post("/add/<int:product_id>")
def add_to_cart(product_id):
    cart = session.get("cart", {})
    key = str(product_id)
    cart[key] = int(cart.get(key, 0)) + 1
    session["cart"] = cart
    flash("Product added to cart.")
    return redirect(url_for("index"))

@app.route("/cart")
def view_cart():
    cart = session.get("cart", {})
    items, total = [], Decimal("0.00")
    if cart:
        conn = get_connection()
        cur = conn.cursor(dictionary=True)
        ids = [int(x) for x in cart.keys()]
        placeholders = ",".join(["%s"] * len(ids))
        cur.execute(f"SELECT * FROM products WHERE id IN ({placeholders})", ids)
        for product in cur.fetchall():
            qty = int(cart[str(product["id"])])
            subtotal = Decimal(str(product["price"])) * qty
            total += subtotal
            items.append({"product": product, "quantity": qty, "subtotal": subtotal})
        cur.close()
        conn.close()
    return render_template("cart.html", items=items, total=total)

@app.post("/checkout")
def checkout():
    cart = session.get("cart", {})
    if not cart:
        flash("Your cart is empty.")
        return redirect(url_for("view_cart"))
    name = request.form.get("customer_name", "").strip()
    email = request.form.get("customer_email", "").strip()
    if not name or not email:
        flash("Please enter your name and email.")
        return redirect(url_for("view_cart"))

    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        ids = [int(x) for x in cart.keys()]
        placeholders = ",".join(["%s"] * len(ids))
        cur.execute(f"SELECT * FROM products WHERE id IN ({placeholders}) FOR UPDATE", ids)
        products = {str(p["id"]): p for p in cur.fetchall()}
        total = Decimal("0.00")
        for pid, qty in cart.items():
            if pid not in products or int(qty) > products[pid]["stock"]:
                raise ValueError("A product is unavailable or has insufficient stock.")
            total += Decimal(str(products[pid]["price"])) * int(qty)

        cur.execute(
            "INSERT INTO orders (customer_name, customer_email, total) VALUES (%s,%s,%s)",
            (name, email, total),
        )
        order_id = cur.lastrowid
        for pid, qty in cart.items():
            product = products[pid]
            cur.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (%s,%s,%s,%s)",
                (order_id, int(pid), int(qty), product["price"]),
            )
            cur.execute("UPDATE products SET stock = stock - %s WHERE id = %s", (int(qty), int(pid)))
        conn.commit()
        session["cart"] = {}
        return render_template("success.html", order_id=order_id, total=total)
    except (ValueError, Error) as exc:
        conn.rollback()
        flash(str(exc))
        return redirect(url_for("view_cart"))
    finally:
        cur.close()
        conn.close()

@app.get("/health")
def health():
    try:
        conn = get_connection()
        conn.close()
        return {"status": "ok", "database": "connected"}, 200
    except Error as exc:
        return {"status": "error", "database": str(exc)}, 503

if __name__ == "__main__":
    initialize_database()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
