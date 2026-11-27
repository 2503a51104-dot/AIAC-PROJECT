"""
Database Seeder for AI Smart Retail Store
Safely populates initial categories, default customer, suppliers, users,
and initial demonstration sales without deleting any existing records.
"""

import datetime
from database import get_db_connection


def seed_database():
    db = get_db_connection()
    if not db:
        print("Database connection failed!")
        return

    cursor = db.cursor(dictionary=True)

    try:
        # 1. Seed Categories if empty
        cursor.execute("SELECT COUNT(*) AS cnt FROM categories")
        if cursor.fetchone()["cnt"] == 0:
            categories = [
                ("Groceries", "Essential food staples, grains, and kitchen supplies"),
                ("Dairy", "Fresh milk, butter, cheese, and chilled dairy products"),
                ("Personal Care", "Soaps, shampoos, oral care, and personal hygiene"),
                ("Beverages", "Juices, tea, coffee, and soft drinks"),
                ("Snacks & Confectionery", "Biscuits, chips, chocolates, and cookies"),
                ("Household & Cleaning", "Detergents, disinfectants, and cleaning items")
            ]
            cursor.executemany(
                "INSERT INTO categories (category_name, description) VALUES (%s, %s)",
                categories
            )
            print("Seeded categories successfully.")

        # 2. Seed Default Customers if empty
        cursor.execute("SELECT COUNT(*) AS cnt FROM customers")
        if cursor.fetchone()["cnt"] == 0:
            customers = [
                ("Walk-in Customer", "0000000000", "walkin@smartretail.local", "In-store Over Counter"),
                ("Rahul Sharma", "9876543210", "rahul.sharma@email.com", "Flat 402, Green Valley Apartments, Mumbai"),
                ("Priya Patel", "9812345678", "priya.patel@email.com", "Plot 12, Sunrise Residency, Pune"),
                ("Amit Verma", "9723456789", "amit.verma@email.com", "B-104, Royal Palms, Bangalore"),
                ("Sneha Kulkarni", "9934567890", "sneha.k@email.com", "Sector 15, Vashi, Navi Mumbai")
            ]
            cursor.executemany(
                "INSERT INTO customers (customer_name, phone, email, address) VALUES (%s, %s, %s, %s)",
                customers
            )
            print("Seeded customers successfully.")

        # 3. Seed Suppliers if empty
        cursor.execute("SELECT COUNT(*) AS cnt FROM suppliers")
        if cursor.fetchone()["cnt"] == 0:
            suppliers = [
                ("Metro FMCG Wholesalers", "02224567890", "sales@metrofmcg.com", "Warehouse 4B, APMC Market, Vashi"),
                ("Dairy Fresh India Ltd.", "02223456789", "orders@dairyfresh.in", "GIDC Estate, Anand, Gujarat"),
                ("National Agro Commodities", "01127894561", "supply@nationalagro.com", "Grain Market Yard, Karnal, Haryana"),
                ("Apex Consumer Brands", "08025648795", "contact@apexbrands.com", "Industrial Hub, Peenya, Bangalore")
            ]
            cursor.executemany(
                "INSERT INTO suppliers (supplier_name, phone, email, address) VALUES (%s, %s, %s, %s)",
                suppliers
            )
            print("Seeded suppliers successfully.")

        # 4. Seed Default Admin User if empty
        cursor.execute("SELECT COUNT(*) AS cnt FROM users")
        if cursor.fetchone()["cnt"] == 0:
            # Simple demo password hash (SHA256 of admin123 or pbkdf2)
            # In a demo project, werkzeug security hash can be used
            from werkzeug.security import generate_password_hash
            hashed = generate_password_hash("admin123")
            cursor.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
                ("admin", hashed, "admin")
            )
            staff_hash = generate_password_hash("staff123")
            cursor.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
                ("cashier1", staff_hash, "staff")
            )
            print("Seeded users (admin/staff) successfully.")

        # 5. Check products: preserve existing 5, add a few more to populate remaining categories
        cursor.execute("SELECT COUNT(*) AS cnt FROM products")
        if cursor.fetchone()["cnt"] <= 5:
            additional_products = [
                ("Green Tea 250g", "8901000000016", "Beverages", 120.00, 160.00, 35, 8, "2027-06-30"),
                ("Whole Wheat Bread 400g", "8901000000017", "Bakery", 30.00, 45.00, 25, 10, "2026-11-20"),
                ("Dark Chocolate 100g", "8901000000018", "Snacks & Confectionery", 65.00, 90.00, 40, 10, "2027-08-15"),
                ("Dishwash Gel 500ml", "8901000000019", "Household & Cleaning", 75.00, 99.00, 30, 8, "2027-12-31"),
                ("Orange Juice 1L", "8901000000020", "Beverages", 80.00, 110.00, 18, 6, "2027-03-15"),
                ("Potato Chips 150g", "8901000000021", "Snacks & Confectionery", 25.00, 40.00, 50, 12, "2027-05-10"),
                ("Hand Sanitizer 200ml", "8901000000022", "Personal Care", 45.00, 70.00, 6, 10, "2027-09-01") # low stock demo
            ]
            for p in additional_products:
                cursor.execute("""
                    INSERT IGNORE INTO products 
                    (product_name, barcode, category, purchase_price, selling_price, stock_quantity, minimum_stock, expiry_date)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, p)
            print("Seeded additional products successfully.")

        # 6. Seed sample sales & history if sales table is empty (for charts & analytics)
        cursor.execute("SELECT COUNT(*) AS cnt FROM sales")
        if cursor.fetchone()["cnt"] == 0:
            now = datetime.datetime.now()
            # Generate sales across the last 6 days
            sample_sales_data = [
                (5, 1, 350.00, 20.00, 16.50, 346.50, "cash", [
                    (1, 2, 60.00),   # Rice 2x60=120
                    (2, 3, 30.00),   # Milk 3x30=90
                    (4, 1, 135.00),  # Oil 1x135=135
                    (5, 1, 35.00)    # Soap 1x35=35 -> 380 - discount
                ], now - datetime.timedelta(days=5, hours=3)),

                (4, 2, 520.00, 30.00, 24.50, 514.50, "card", [
                    (1, 3, 60.00),   # Rice 3x60=180
                    (3, 2, 45.00),   # Sugar 2x45=90
                    (4, 1, 135.00),  # Oil 135
                    (6, 1, 160.00)   # Green Tea 160
                ], now - datetime.timedelta(days=4, hours=5)),

                (3, 3, 280.00, 0.00, 14.00, 294.00, "upi", [
                    (2, 4, 30.00),   # Milk 4x30=120
                    (7, 2, 45.00),   # Bread 2x45=90
                    (8, 1, 90.00)    # Chocolate 90
                ], now - datetime.timedelta(days=3, hours=2)),

                (2, 1, 640.00, 40.00, 30.00, 630.00, "upi", [
                    (1, 4, 60.00),   # Rice 240
                    (4, 2, 135.00),  # Oil 270
                    (3, 2, 45.00),   # Sugar 90
                    (5, 2, 35.00)    # Soap 70
                ], now - datetime.timedelta(days=2, hours=4)),

                (1, 2, 415.00, 25.00, 19.50, 409.50, "card", [
                    (6, 1, 160.00),  # Tea 160
                    (9, 1, 99.00),   # Dishwash 99
                    (10, 1, 110.00), # Juice 110
                    (7, 1, 45.00)    # Bread 45
                ], now - datetime.timedelta(days=1, hours=6)),

                (0, 1, 225.00, 10.00, 10.75, 225.75, "cash", [
                    (2, 3, 30.00),   # Milk 90
                    (3, 1, 45.00),   # Sugar 45
                    (8, 1, 90.00)    # Choc 90
                ], now - datetime.timedelta(hours=2))
            ]

            # Fetch customer IDs and user IDs
            cursor.execute("SELECT customer_id FROM customers ORDER BY customer_id ASC LIMIT 5")
            cust_rows = [r["customer_id"] for r in cursor.fetchall()]
            default_cust_id = cust_rows[0] if cust_rows else None

            cursor.execute("SELECT user_id FROM users LIMIT 1")
            user_row = cursor.fetchone()
            admin_user_id = user_row["user_id"] if user_row else None

            # Fetch valid product IDs
            cursor.execute("SELECT product_id, selling_price FROM products")
            valid_prods = {r["product_id"]: float(r["selling_price"]) for r in cursor.fetchall()}

            for days_ago, cust_idx, total_amt, disc, tax, final_amt, pay_method, items_spec, sdate in sample_sales_data:
                c_id = cust_rows[cust_idx % len(cust_rows)] if cust_rows else default_cust_id
                cursor.execute("""
                    INSERT INTO sales (customer_id, user_id, total_amount, discount, tax_amount, final_amount, sale_date)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (c_id, admin_user_id, total_amt, disc, tax, final_amt, sdate))
                sale_id = cursor.lastrowid

                # Items
                for pid, qty, price in items_spec:
                    if pid in valid_prods:
                        sub = float(qty) * float(price)
                        cursor.execute("""
                            INSERT INTO sale_items (sale_id, product_id, quantity, price, subtotal)
                            VALUES (%s, %s, %s, %s, %s)
                        """, (sale_id, pid, qty, price, sub))
                        cursor.execute("""
                            INSERT INTO inventory_transactions (product_id, transaction_type, quantity, transaction_date, notes)
                            VALUES (%s, 'stock_out', %s, %s, %s)
                        """, (pid, qty, sdate, f"POS Sale #{sale_id}"))

                # Payment
                cursor.execute("""
                    INSERT INTO payments (sale_id, payment_method, amount, payment_status, payment_date)
                    VALUES (%s, %s, %s, 'completed', %s)
                """, (sale_id, pay_method, final_amt, sdate))

            print("Seeded sample historical sales successfully.")

        db.commit()
        print("Database seeding completed cleanly!")

    except Exception as e:
        db.rollback()
        print("Error seeding database:", e)
    finally:
        cursor.close()
        db.close()


if __name__ == "__main__":
    seed_database()
