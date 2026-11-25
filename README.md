# Glow Beauty — A Makeup Store Point-of-Sale & Storefront

#### Video Demo: https://youtu.be/J3_EwFGCLOk

## Description

Glow Beauty is a full-stack web application built with Flask, SQLite, and Bootstrap that lets a small makeup and cosmetics shop manage its inventory and sell products both in person and online. The project grew out of a real problem: running a makeup shop and try to track prices, and expiry dates by hand is difficult. Glow Beauty replaces that with a single system that has two sides — an **admin panel** for the shop owner and a **public storefront** for customers.

On the admin side (`/`), the owner can add new products with a type, name, brand, shade, price, expiry date, quantity, and an optional photo. Every product is protected by a **unique constraint** on the combination of `name`, `brand`, and `shade`, so the same product can never be accidentally entered twice — a real problem when a cashier is adding dozens of shades under time pressure. The admin panel also lets the owner sell a product directly (decreasing stock and logging the sale), edit a product's price, or delete a product entirely, with a confirmation prompt to prevent accidental deletions. Any product with two units or fewer left is highlighted in red, giving the owner an at-a-glance low-stock warning.

On the customer side, `/shop` displays every in-stock product as a photo card with its brand, shade, and price, and a button to add it to a session-based shopping cart with no login required. The `/cart` page lets the customer adjust quantities (capped automatically at whatever is actually in stock), remove items, and fill in a **delivery address form** built specifically for Egypt: a governorate dropdown, a city dropdown that repopulates itself with JavaScript based on the chosen governorate, and free-text fields for the area and street/building number, all laid out on a single line. When the customer clicks "Complete Purchase," the server re-checks stock one last time (in case someone else bought the last unit in the meantime), deducts the sold quantities from inventory, records each sale, and renders a printable, receipt-styled invoice that lists every item, the delivery address, and the total, styled to look like an actual paper till receipt, with a "Print Invoice" button that triggers the browser's print dialog and hides everything except the receipt itself.

## File Structure

- **`app.py`** — The Flask application. It defines every route (admin and storefront), all database queries, file-upload handling for product photos, and the cart/checkout logic.
- **`schema.sql`** — Defines two tables: `products` (with the unique constraint described above) and `sales` (a log of every completed sale, linked to `products` by a foreign key). Keeping sales in their own table, separate from the live inventory count, means the shop's sales history is preserved even if a product is later deleted.
- **`templates/`** — Jinja2 templates. `layout.html` is the base template for the admin pages; `add.html`, `edit_price.html`, and `sell.html` extend it. `shop.html`, `cart.html`, and `invoice.html` are self-contained pages for the storefront, since their design (pink/rose theme, card-based product grid, receipt-styled invoice) is different enough from the admin panel that sharing a base template didn't make sense.
- **`static/uploads/`** — Where uploaded product photos are stored. Each filename is generated from the product's name, brand, and shade so that two different products never overwrite each other's image.

## Design Decisions

The most important design decision was choosing `(name, brand, shade)` as the unique identifier for a product instead of relying only on the auto-incrementing `id`. Early on, I considered letting duplicate entries exist and cleaning them up later, but that would have made sales statistics unreliable as a small typo in a brand name would count as a different product. Enforcing uniqueness at the database level, rather than only in application code, means the rule can never be silently bypassed.

I also chose to store the cart in Flask's `session` object rather than a database table. Since a customer isn't required to log in, there's no reliable identity to attach a persistent cart to, and a session-based cart is simpler while still surviving page reloads during a single visit. To prevent Firefox's back-forward cache from showing a stale cart count after the user presses "back," every response includes a `Cache-Control: no-store` header, forcing the browser to always re-fetch the page from the server.

Finally, I decided to keep price as a `DECIMAL` column even though the shop currently only deals in whole Egyptian pounds, so that percentage-based discounts can be added later without a schema change.

## Running the Project

```
pip install -r requirements.txt
python app.py
```

Then open `http://127.0.0.1:5000` for the admin panel or `http://127.0.0.1:5000/shop` for the storefront.
# Glow-Beauty
