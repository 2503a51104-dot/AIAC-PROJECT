from flask import Blueprint, render_template, jsonify
from database import get_db_connection

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/')
def index():
    db = get_db_connection()
    if not db:
        return "Database connection error! Please verify MySQL service is running.", 500

    cursor = db.cursor(dictionary=True)

    try:
        # 1. Total Products
        cursor.execute("SELECT COUNT(*) AS total FROM products")
        total_products = cursor.fetchone()["total"]

        # 2. Total Customers
        cursor.execute("SELECT COUNT(*) AS total FROM customers")
        total_customers = cursor.fetchone()["total"]

        # 3. Total Sales Count
        cursor.execute("SELECT COUNT(*) AS total FROM sales")
        total_sales = cursor.fetchone()["total"]

        # 4. Total Revenue
        cursor.execute("SELECT COALESCE(SUM(final_amount), 0) AS revenue FROM sales")
        total_revenue = float(cursor.fetchone()["revenue"])

        # 5. Low Stock Count & Items
        cursor.execute("""
            SELECT product_id, product_name, stock_quantity, minimum_stock, category, selling_price
            FROM products
            WHERE stock_quantity <= minimum_stock
            ORDER BY stock_quantity ASC
            LIMIT 6
        """)
        low_stock = cursor.fetchall()
        low_stock_count = len(low_stock)

        # 6. Recent Sales Transactions
        cursor.execute("""
            SELECT s.sale_id, s.final_amount, s.sale_date, p.payment_method,
                   c.customer_name,
                   (SELECT COUNT(*) FROM sale_items WHERE sale_id = s.sale_id) AS items_count
            FROM sales s
            LEFT JOIN customers c ON s.customer_id = c.customer_id
            LEFT JOIN payments p ON s.sale_id = p.sale_id
            ORDER BY s.sale_date DESC
            LIMIT 5
        """)
        recent_sales = cursor.fetchall()

        # 7. Last 7 Days Sales for Chart
        cursor.execute("""
            SELECT DATE(sale_date) AS sale_day,
                   COALESCE(SUM(final_amount), 0) AS revenue,
                   COUNT(*) AS order_count
            FROM sales
            WHERE sale_date >= CURDATE() - INTERVAL 6 DAY
            GROUP BY DATE(sale_date)
            ORDER BY sale_day ASC
        """)
        weekly_sales = cursor.fetchall()

        # 8. Sales by Category for Doughnut Chart
        cursor.execute("""
            SELECT p.category, COALESCE(SUM(si.subtotal), 0) AS category_revenue
            FROM sale_items si
            JOIN products p ON si.product_id = p.product_id
            GROUP BY p.category
            ORDER BY category_revenue DESC
            LIMIT 6
        """)
        category_sales = cursor.fetchall()

        # 9. Top Selling Products
        cursor.execute("""
            SELECT p.product_id, p.product_name, p.category, p.selling_price,
                   COALESCE(SUM(si.quantity), 0) AS total_sold,
                   COALESCE(SUM(si.subtotal), 0) AS total_revenue
            FROM products p
            JOIN sale_items si ON p.product_id = si.product_id
            GROUP BY p.product_id
            ORDER BY total_sold DESC
            LIMIT 5
        """)
        top_products = cursor.fetchall()

        # 10. Inventory Health Breakdown
        cursor.execute("""
            SELECT 
                SUM(CASE WHEN stock_quantity = 0 THEN 1 ELSE 0 END) AS out_of_stock,
                SUM(CASE WHEN stock_quantity > 0 AND stock_quantity <= minimum_stock THEN 1 ELSE 0 END) AS low_stock,
                SUM(CASE WHEN stock_quantity > minimum_stock THEN 1 ELSE 0 END) AS healthy_stock
            FROM products
        """)
        inventory_health = cursor.fetchone() or {'out_of_stock': 0, 'low_stock': 0, 'healthy_stock': 0}

        return render_template(
            "dashboard.html",
            total_products=total_products,
            total_customers=total_customers,
            total_sales=total_sales,
            total_revenue=total_revenue,
            low_stock=low_stock,
            low_stock_count=low_stock_count,
            recent_sales=recent_sales,
            weekly_sales=weekly_sales,
            category_sales=category_sales,
            top_products=top_products,
            inventory_health=inventory_health
        )

    except Exception as e:
        print("Dashboard query error:", e)
        return f"Error loading dashboard: {str(e)}", 500
    finally:
        cursor.close()
        db.close()


@dashboard_bp.route('/api/dashboard/stats')
def api_stats():
    """Provides real-time JSON statistics for dashboard live polling / chart reload"""
    db = get_db_connection()
    if not db:
        return jsonify({'error': 'DB connection failed'}), 500

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT COUNT(*) AS total FROM products")
        total_products = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM customers")
        total_customers = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM sales")
        total_sales = cursor.fetchone()["total"]

        cursor.execute("SELECT COALESCE(SUM(final_amount), 0) AS revenue FROM sales")
        total_revenue = float(cursor.fetchone()["revenue"])

        return jsonify({
            'total_products': total_products,
            'total_customers': total_customers,
            'total_sales': total_sales,
            'total_revenue': total_revenue
        })
    finally:
        cursor.close()
        db.close()
