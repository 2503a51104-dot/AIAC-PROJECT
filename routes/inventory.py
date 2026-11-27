from flask import Blueprint, render_template, request, redirect, url_for, flash
from database import get_db_connection

inventory_bp = Blueprint('inventory', __name__)


@inventory_bp.route('/inventory')
def index():
    db = get_db_connection()
    if not db:
        return "Database connection error!", 500

    cursor = db.cursor(dictionary=True)
    try:
        # Inventory items
        cursor.execute("""
            SELECT p.*,
                   CASE 
                       WHEN p.stock_quantity = 0 THEN 'Out of Stock'
                       WHEN p.stock_quantity <= p.minimum_stock THEN 'Low Stock'
                       ELSE 'In Stock'
                   END AS stock_status,
                   CASE 
                       WHEN p.expiry_date IS NOT NULL AND p.expiry_date < CURDATE() THEN 'Expired'
                       WHEN p.expiry_date IS NOT NULL AND p.expiry_date <= CURDATE() + INTERVAL 30 DAY THEN 'Expiring Soon'
                       ELSE 'Fresh'
                   END AS expiry_status
            FROM products p
            ORDER BY p.stock_quantity ASC
        """)
        products = cursor.fetchall()

        # Summary KPIs
        cursor.execute("""
            SELECT 
                COALESCE(SUM(stock_quantity), 0) AS total_units,
                COALESCE(SUM(stock_quantity * purchase_price), 0) AS total_cost_value,
                COALESCE(SUM(stock_quantity * selling_price), 0) AS total_retail_value,
                SUM(CASE WHEN stock_quantity <= minimum_stock AND stock_quantity > 0 THEN 1 ELSE 0 END) AS low_stock_count,
                SUM(CASE WHEN stock_quantity = 0 THEN 1 ELSE 0 END) AS out_of_stock_count,
                SUM(CASE WHEN expiry_date IS NOT NULL AND expiry_date <= CURDATE() + INTERVAL 30 DAY THEN 1 ELSE 0 END) AS expiring_count
            FROM products
        """)
        stats = cursor.fetchone()

        # Recent Inventory Transactions
        cursor.execute("""
            SELECT it.*, p.product_name, p.barcode
            FROM inventory_transactions it
            JOIN products p ON it.product_id = p.product_id
            ORDER BY it.transaction_date DESC
            LIMIT 25
        """)
        transactions = cursor.fetchall()

        return render_template(
            'inventory.html',
            products=products,
            stats=stats,
            transactions=transactions
        )
    finally:
        cursor.close()
        db.close()


@inventory_bp.route('/inventory/stock-in', methods=['POST'])
def stock_in():
    product_id = request.form.get('product_id')
    quantity = request.form.get('quantity')
    notes = request.form.get('notes', 'Manual Stock-in / Restock').strip()

    if not product_id or not quantity or int(quantity) <= 0:
        flash("Invalid product or quantity for Stock-In!", "danger")
        return redirect(url_for('inventory.index'))

    qty = int(quantity)
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("UPDATE products SET stock_quantity = stock_quantity + %s WHERE product_id = %s", (qty, product_id))
        cursor.execute("""
            INSERT INTO inventory_transactions (product_id, transaction_type, quantity, transaction_date, notes)
            VALUES (%s, 'stock_in', %s, NOW(), %s)
        """, (product_id, qty, notes))
        db.commit()
        flash(f"Successfully added {qty} units to stock!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error processing stock-in: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('inventory.index'))


@inventory_bp.route('/inventory/stock-out', methods=['POST'])
def stock_out():
    product_id = request.form.get('product_id')
    quantity = request.form.get('quantity')
    notes = request.form.get('notes', 'Stock-out / Damage / Expired').strip()

    if not product_id or not quantity or int(quantity) <= 0:
        flash("Invalid product or quantity for Stock-Out!", "danger")
        return redirect(url_for('inventory.index'))

    qty = int(quantity)
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT stock_quantity, product_name FROM products WHERE product_id = %s", (product_id,))
        p = cursor.fetchone()
        if not p:
            flash("Product not found!", "danger")
            return redirect(url_for('inventory.index'))

        if p['stock_quantity'] < qty:
            flash(f"Cannot remove {qty} units! Current stock is only {p['stock_quantity']}.", "danger")
            return redirect(url_for('inventory.index'))

        cursor.execute("UPDATE products SET stock_quantity = stock_quantity - %s WHERE product_id = %s", (qty, product_id))
        cursor.execute("""
            INSERT INTO inventory_transactions (product_id, transaction_type, quantity, transaction_date, notes)
            VALUES (%s, 'stock_out', %s, NOW(), %s)
        """, (product_id, qty, notes))
        db.commit()
        flash(f"Successfully removed {qty} units from stock.", "warning")
    except Exception as e:
        db.rollback()
        flash(f"Error processing stock-out: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('inventory.index'))


@inventory_bp.route('/inventory/adjust', methods=['POST'])
def adjust_stock():
    product_id = request.form.get('product_id')
    new_quantity = request.form.get('new_quantity')
    notes = request.form.get('notes', 'Physical Audit Adjustment').strip()

    if not product_id or new_quantity is None or int(new_quantity) < 0:
        flash("Invalid quantity for stock adjustment!", "danger")
        return redirect(url_for('inventory.index'))

    new_qty = int(new_quantity)
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT stock_quantity FROM products WHERE product_id = %s", (product_id,))
        p = cursor.fetchone()
        old_qty = p['stock_quantity'] if p else 0
        diff = new_qty - old_qty

        cursor.execute("UPDATE products SET stock_quantity = %s WHERE product_id = %s", (new_qty, product_id))
        cursor.execute("""
            INSERT INTO inventory_transactions (product_id, transaction_type, quantity, transaction_date, notes)
            VALUES (%s, 'adjustment', %s, NOW(), %s)
        """, (product_id, abs(diff), f"{notes} (Was {old_qty}, Set to {new_qty})"))
        db.commit()
        flash(f"Stock adjusted to {new_qty} units successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error adjusting stock: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('inventory.index'))
