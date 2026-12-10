import os
import sqlite3
from werkzeug.utils import secure_filename
from flask import Flask, render_template, request, redirect, url_for, session
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")

DATABASE = "makeup.db"

UPLOAD_FOLDER = os.path.join(app.static_folder, "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# to prevent the browser from storing these pages in the bfcache so that the "Back" button
# requests a fresh copy from the server instead of displaying stale data (like the cart count)
@app.after_request
def add_no_cache_headers(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    return response


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row  #to reach the columns by name instead of index
    return conn


def init_db():
    conn = get_db()
    with open("schema.sql") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


# ======== Admin ========

@app.route("/")
def index():
    conn = get_db()
    products = conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("index.html", products=products)


@app.route("/add", methods=["GET", "POST"])
def add():
    if request.method == "POST":
        type_ = request.form.get("type", "").strip()
        name = request.form.get("name", "").strip()
        brand = request.form.get("brand", "").strip()
        shade = request.form.get("shade", "").strip()
        price = request.form.get("price", "").strip()
        expiry_date = request.form.get("expiry_date", "").strip()
        quantity = request.form.get("quantity", "").strip()

        if not all([type_, name, brand, shade, price, expiry_date, quantity]):
            return render_template("add.html", error="Please fill in all fields")

        # handling the image upload
        image_filename = None
        image_file = request.files.get("image")
        if image_file and image_file.filename:
            if not allowed_file(image_file.filename):
                return render_template("add.html", error="Image must be png, jpg, jpeg or webp")
            # unique name for the image to avoid overwriting
            safe_name = secure_filename(image_file.filename)
            image_filename = f"{name}_{brand}_{shade}_{safe_name}".replace(" ", "_")
            image_file.save(os.path.join(UPLOAD_FOLDER, image_filename))

        conn = get_db()
        try:
            conn.execute(
                """INSERT INTO products (type, name, brand, shade, price, expiry_date, quantity, image_filename)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (type_, name, brand, shade, price, expiry_date, quantity, image_filename),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            return render_template(
                "add.html", error="This product already exists (same name, brand and shade)"
            )
        conn.close()
        return redirect(url_for("index"))

    return render_template("add.html")


@app.route("/sell/<int:product_id>", methods=["GET", "POST"])
def sell(product_id):
    conn = get_db()
    product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()

    if product is None:
        conn.close()
        return "Product not found", 404

    if request.method == "POST":
        quantity_sold = request.form.get("quantity_sold", "").strip()

        if not quantity_sold.isdigit() or int(quantity_sold) <= 0:
            conn.close()
            return render_template("sell.html", product=product, error="Please enter a valid quantity")

        quantity_sold = int(quantity_sold)

        if quantity_sold > product["quantity"]:
            return render_template(
                "sell.html", product=product,
                error=f"Only {product['quantity']} left in stock"
            )

        total_price = quantity_sold * product["price"]

        conn.execute(
            "UPDATE products SET quantity = quantity - ? WHERE id = ?",
            (quantity_sold, product_id),
        )
        conn.execute(
            "INSERT INTO sales (product_id, quantity_sold, total_price) VALUES (?, ?, ?)",
            (product_id, quantity_sold, total_price),
        )
        conn.commit()
        conn.close()
        return redirect(url_for("index"))

    conn.close()
    return render_template("sell.html", product=product)


@app.route("/edit_price/<int:product_id>", methods=["GET", "POST"])
def edit_price(product_id):
    conn = get_db()
    product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()

    if product is None:
        conn.close()
        return "Product not found", 404

    if request.method == "POST":
        new_price = request.form.get("price", "").strip()
        try:
            new_price = float(new_price)
            if new_price < 0:
                raise ValueError
        except ValueError:
            conn.close()
            return render_template("edit_price.html", product=product, error="Please enter a valid price")

        conn.execute("UPDATE products SET price = ? WHERE id = ?", (new_price, product_id))
        conn.commit()
        conn.close()
        return redirect(url_for("index"))

    conn.close()
    return render_template("edit_price.html", product=product)


@app.route("/delete/<int:product_id>", methods=["POST"])
def delete(product_id):
    conn = get_db()
    conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("index"))


# ============ Storefront ============

@app.route("/shop")
def shop():
    conn = get_db()
    products = conn.execute(
        "SELECT * FROM products WHERE quantity > 0 ORDER BY type, name"
    ).fetchall()
    conn.close()
    cart = session.get("cart", {})
    cart_count = sum(cart.values())
    return render_template("shop.html", products=products, cart_count=cart_count)


@app.route("/cart/add/<int:product_id>", methods=["POST"])
def cart_add(product_id):
    cart = session.get("cart", {})
    key = str(product_id)
    cart[key] = cart.get(key, 0) + 1
    session["cart"] = cart
    return redirect(url_for("shop"))


@app.route("/cart")
def cart_view():
    cart = session.get("cart", {})
    conn = get_db()
    items = []
    total = 0
    for product_id, qty in cart.items():
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if product is None:
            continue
        # don't allow the user to buy more than what's available in stock
        qty = min(qty, product["quantity"])
        subtotal = qty * product["price"]
        total += subtotal
        items.append({"product": product, "qty": qty, "subtotal": subtotal})
    conn.close()
    return render_template("cart.html", items=items, total=total)


@app.route("/cart/update/<int:product_id>", methods=["POST"])
def cart_update(product_id):
    cart = session.get("cart", {})
    key = str(product_id)
    new_qty = request.form.get("quantity", "").strip()

    if new_qty.isdigit() and int(new_qty) > 0:
        cart[key] = int(new_qty)
    else:
        cart.pop(key, None)  #if the quantity is invalid or zero, remove the item from the cart

    session["cart"] = cart
    return redirect(url_for("cart_view"))


@app.route("/cart/remove/<int:product_id>", methods=["POST"])
def cart_remove(product_id):
    cart = session.get("cart", {})
    cart.pop(str(product_id), None)
    session["cart"] = cart
    return redirect(url_for("cart_view"))


@app.route("/checkout", methods=["POST"])
def checkout():
    cart = session.get("cart", {})
    if not cart:
        return redirect(url_for("shop"))

    # shipping address details Egypt only
    governorate = request.form.get("governorate", "").strip()
    city = request.form.get("city", "").strip()
    area = request.form.get("area", "").strip()
    street_building = request.form.get("street_building", "").strip()

    conn = get_db()
    invoice_items = []
    total = 0

    for product_id, qty in cart.items():
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if product is None:
            continue

        # final protection: don't sell more than what's available in stock at the time of checkout
        actual_qty = min(qty, product["quantity"])
        if actual_qty <= 0:
            continue

        subtotal = actual_qty * product["price"]
        total += subtotal

        conn.execute(
            "UPDATE products SET quantity = quantity - ? WHERE id = ?",
            (actual_qty, product["id"]),
        )
        conn.execute(
            "INSERT INTO sales (product_id, quantity_sold, total_price) VALUES (?, ?, ?)",
            (product["id"], actual_qty, subtotal),
        )
        invoice_items.append({
            "name": product["name"], "brand": product["brand"], "shade": product["shade"],
            "price": product["price"], "qty": actual_qty, "subtotal": subtotal,
            "image_filename": product["image_filename"],
        })

    conn.commit()
    conn.close()

    from datetime import datetime
    order_time = datetime.now().strftime("%Y-%m-%d %H:%M")

    session["cart"] = {}  # clear the cart after checkout
    return render_template(
        "invoice.html", items=invoice_items, total=total, order_time=order_time,
        governorate=governorate, city=city, area=area, street_building=street_building,
    )


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
