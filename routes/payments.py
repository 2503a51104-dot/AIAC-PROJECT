from flask import Blueprint, render_template, request, flash, redirect, url_for
from database import get_db_connection

payments_bp = Blueprint('payments', __name__)


@payments_bp.route('/payments')
def index():
    db = get_db_connection()
    if not db:
        return "Database connection error!", 500

    cursor = db.cursor(dictionary=True)
    method_filter = request.args.get('method', 'all')
    status_filter = request.args.get('status', 'all')

    try:
        where_clauses = ["1=1"]
        params = []

        if method_filter != 'all':
            where_clauses.append("p.payment_method = %s")
            params.append(method_filter)

        if status_filter != 'all':
            where_clauses.append("p.payment_status = %s")
            params.append(status_filter)

        query = f"""
            SELECT p.*, s.customer_id, s.final_amount,
                   c.customer_name, c.phone AS customer_phone
            FROM payments p
            JOIN sales s ON p.sale_id = s.sale_id
            LEFT JOIN customers c ON s.customer_id = c.customer_id
            WHERE {" AND ".join(where_clauses)}
            ORDER BY p.payment_date DESC
        """
        cursor.execute(query, tuple(params))
        payments = cursor.fetchall()

        # Breakdown stats
        cursor.execute("""
            SELECT 
                COALESCE(SUM(amount), 0) AS total_collected,
                COALESCE(SUM(CASE WHEN payment_method = 'cash' THEN amount ELSE 0 END), 0) AS cash_total,
                COALESCE(SUM(CASE WHEN payment_method = 'card' THEN amount ELSE 0 END), 0) AS card_total,
                COALESCE(SUM(CASE WHEN payment_method = 'upi' THEN amount ELSE 0 END), 0) AS upi_total,
                COUNT(CASE WHEN payment_status = 'completed' THEN 1 END) AS completed_count,
                COUNT(CASE WHEN payment_status = 'pending' THEN 1 END) AS pending_count
            FROM payments
        """)
        stats = cursor.fetchone()

        return render_template(
            'payments.html',
            payments=payments,
            stats=stats,
            current_method=method_filter,
            current_status=status_filter
        )
    finally:
        cursor.close()
        db.close()


@payments_bp.route('/payments/update-status/<int:payment_id>', methods=['POST'])
def update_payment_status(payment_id):
    new_status = request.form.get('payment_status', 'completed')
    if new_status not in ['completed', 'pending', 'failed']:
        new_status = 'completed'

    db = get_db_connection()
    cursor = db.cursor()
    try:
        cursor.execute("UPDATE payments SET payment_status = %s WHERE payment_id = %s", (new_status, payment_id))
        db.commit()
        flash(f"Payment #{payment_id} status updated to {new_status}!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error updating payment: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('payments.index'))
