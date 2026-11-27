from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from database import get_db_connection

customers_bp = Blueprint('customers', __name__)


@customers_bp.route('/customers')
def index():
    db = get_db_connection()
    if not db:
        return "Database connection error!", 500

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT c.*,
                   COUNT(s.sale_id) AS total_orders,
                   COALESCE(SUM(s.final_amount), 0) AS total_spent,
                   MAX(s.sale_date) AS last_order_date
            FROM customers c
            LEFT JOIN sales s ON c.customer_id = s.customer_id
            GROUP BY c.customer_id
            ORDER BY total_spent DESC, c.customer_id DESC
        """)
        customers = cursor.fetchall()
        return render_template('customers.html', customers=customers)
    finally:
        cursor.close()
        db.close()


@customers_bp.route('/customers/add', methods=['POST'])
def add_customer():
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json
    if request.is_json:
        data = request.get_json()
        name = data.get('customer_name', '').strip()
        phone = data.get('phone', '').strip() or None
        email = data.get('email', '').strip() or None
        address = data.get('address', '').strip() or None
    else:
        name = request.form.get('customer_name', '').strip()
        phone = request.form.get('phone', '').strip() or None
        email = request.form.get('email', '').strip() or None
        address = request.form.get('address', '').strip() or None

    if not name:
        if is_ajax:
            return jsonify({'success': False, 'message': 'Customer name is required'}), 400
        flash("Customer name is required!", "danger")
        return redirect(url_for('customers.index'))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    try:
        if phone:
            cursor.execute("SELECT customer_id FROM customers WHERE phone = %s", (phone,))
            if cursor.fetchone():
                if is_ajax:
                    return jsonify({'success': False, 'message': 'Phone number already registered'}), 400
                flash("Customer phone number is already registered!", "danger")
                return redirect(url_for('customers.index'))

        cursor.execute("""
            INSERT INTO customers (customer_name, phone, email, address)
            VALUES (%s, %s, %s, %s)
        """, (name, phone, email, address))
        db.commit()
        new_id = cursor.lastrowid

        if is_ajax:
            return jsonify({
                'success': True,
                'customer_id': new_id,
                'customer_name': name,
                'phone': phone
            })

        flash(f"Customer '{name}' added successfully!", "success")
    except Exception as e:
        db.rollback()
        if is_ajax:
            return jsonify({'success': False, 'message': str(e)}), 500
        flash(f"Error adding customer: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('customers.index'))


@customers_bp.route('/customers/edit/<int:customer_id>', methods=['POST'])
def edit_customer(customer_id):
    name = request.form.get('customer_name', '').strip()
    phone = request.form.get('phone', '').strip() or None
    email = request.form.get('email', '').strip() or None
    address = request.form.get('address', '').strip() or None

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            UPDATE customers
            SET customer_name = %s, phone = %s, email = %s, address = %s
            WHERE customer_id = %s
        """, (name, phone, email, address, customer_id))
        db.commit()
        flash(f"Customer '{name}' updated successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error updating customer: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('customers.index'))


@customers_bp.route('/customers/delete/<int:customer_id>', methods=['POST'])
def delete_customer(customer_id):
    db = get_db_connection()
    cursor = db.cursor()
    try:
        # Check sales
        cursor.execute("SELECT COUNT(*) FROM sales WHERE customer_id = %s", (customer_id,))
        if cursor.fetchone()[0] > 0:
            flash("Cannot delete customer: Order history exists for this customer.", "warning")
            return redirect(url_for('customers.index'))

        cursor.execute("DELETE FROM customers WHERE customer_id = %s", (customer_id,))
        db.commit()
        flash("Customer deleted successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error deleting customer: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('customers.index'))


@customers_bp.route('/api/customers/<int:customer_id>/history')
def api_customer_history(customer_id):
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT s.sale_id, s.final_amount, s.sale_date, p.payment_method,
                   (SELECT COUNT(*) FROM sale_items WHERE sale_id = s.sale_id) AS items_count
            FROM sales s
            LEFT JOIN payments p ON s.sale_id = p.sale_id
            WHERE s.customer_id = %s
            ORDER BY s.sale_date DESC
        """, (customer_id,))
        sales = cursor.fetchall()
        for s in sales:
            s['final_amount'] = float(s['final_amount'])
            s['sale_date'] = s['sale_date'].strftime('%Y-%m-%d %H:%M') if s['sale_date'] else ''
        return jsonify({'success': True, 'sales': sales})
    finally:
        cursor.close()
        db.close()
