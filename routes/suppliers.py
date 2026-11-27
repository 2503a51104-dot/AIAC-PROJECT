from flask import Blueprint, render_template, request, redirect, url_for, flash
from database import get_db_connection

suppliers_bp = Blueprint('suppliers', __name__)


@suppliers_bp.route('/suppliers')
def index():
    db = get_db_connection()
    if not db:
        return "Database connection error!", 500

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT s.*,
                   COUNT(p.purchase_id) AS total_purchases,
                   COALESCE(SUM(p.total_amount), 0) AS total_purchase_amount,
                   MAX(p.purchase_date) AS last_purchase_date
            FROM suppliers s
            LEFT JOIN purchases p ON s.supplier_id = p.supplier_id
            GROUP BY s.supplier_id
            ORDER BY s.supplier_name ASC
        """)
        suppliers = cursor.fetchall()

        cursor.execute("SELECT product_id, product_name, purchase_price FROM products ORDER BY product_name ASC")
        products = cursor.fetchall()

        return render_template('suppliers.html', suppliers=suppliers, products=products)
    finally:
        cursor.close()
        db.close()


@suppliers_bp.route('/suppliers/add', methods=['POST'])
def add_supplier():
    name = request.form.get('supplier_name', '').strip()
    phone = request.form.get('phone', '').strip() or None
    email = request.form.get('email', '').strip() or None
    address = request.form.get('address', '').strip() or None

    if not name:
        flash("Supplier name is required!", "danger")
        return redirect(url_for('suppliers.index'))

    db = get_db_connection()
    cursor = db.cursor()
    try:
        cursor.execute("""
            INSERT INTO suppliers (supplier_name, phone, email, address)
            VALUES (%s, %s, %s, %s)
        """, (name, phone, email, address))
        db.commit()
        flash(f"Supplier '{name}' added successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error adding supplier: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('suppliers.index'))


@suppliers_bp.route('/suppliers/edit/<int:supplier_id>', methods=['POST'])
def edit_supplier(supplier_id):
    name = request.form.get('supplier_name', '').strip()
    phone = request.form.get('phone', '').strip() or None
    email = request.form.get('email', '').strip() or None
    address = request.form.get('address', '').strip() or None

    db = get_db_connection()
    cursor = db.cursor()
    try:
        cursor.execute("""
            UPDATE suppliers
            SET supplier_name = %s, phone = %s, email = %s, address = %s
            WHERE supplier_id = %s
        """, (name, phone, email, address, supplier_id))
        db.commit()
        flash(f"Supplier '{name}' updated successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error updating supplier: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('suppliers.index'))


@suppliers_bp.route('/suppliers/delete/<int:supplier_id>', methods=['POST'])
def delete_supplier(supplier_id):
    db = get_db_connection()
    cursor = db.cursor()
    try:
        cursor.execute("SELECT COUNT(*) FROM purchases WHERE supplier_id = %s", (supplier_id,))
        if cursor.fetchone()[0] > 0:
            flash("Cannot delete supplier: Purchase order history is associated with this supplier.", "warning")
            return redirect(url_for('suppliers.index'))

        cursor.execute("DELETE FROM suppliers WHERE supplier_id = %s", (supplier_id,))
        db.commit()
        flash("Supplier deleted successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error deleting supplier: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('suppliers.index'))


@suppliers_bp.route('/suppliers/purchase', methods=['POST'])
def create_purchase():
    supplier_id = request.form.get('supplier_id')
    product_id = request.form.get('product_id')
    quantity = request.form.get('quantity')
    unit_cost = request.form.get('unit_cost')

    if not product_id or not quantity or int(quantity) <= 0:
        flash("Please provide valid product and quantity!", "danger")
        return redirect(url_for('suppliers.index'))

    qty = int(quantity)
    cost = float(unit_cost or 0.0)
    total_amount = round(qty * cost, 2)

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    try:
        # Create Purchase
        cursor.execute("""
            INSERT INTO purchases (supplier_id, total_amount, purchase_date)
            VALUES (%s, %s, NOW())
        """, (supplier_id or None, total_amount))
        purchase_id = cursor.lastrowid

        # Insert Purchase Item
        cursor.execute("""
            INSERT INTO purchase_items (purchase_id, product_id, quantity, purchase_price)
            VALUES (%s, %s, %s, %s)
        """, (purchase_id, product_id, qty, cost))

        # Update Product Stock & Purchase Price
        cursor.execute("""
            UPDATE products
            SET stock_quantity = stock_quantity + %s,
                purchase_price = CASE WHEN %s > 0 THEN %s ELSE purchase_price END
            WHERE product_id = %s
        """, (qty, cost, cost, product_id))

        # Inventory transaction
        cursor.execute("""
            INSERT INTO inventory_transactions (product_id, transaction_type, quantity, transaction_date, notes)
            VALUES (%s, 'stock_in', %s, NOW(), %s)
        """, (product_id, qty, f"Supplier Purchase #{purchase_id}"))

        db.commit()
        flash(f"Purchase recorded successfully! Restocked {qty} units (PO #{purchase_id}).", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error creating purchase: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('suppliers.index'))
