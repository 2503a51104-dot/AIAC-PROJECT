import datetime
from flask import Blueprint, render_template, request, jsonify, session
from database import get_db_connection

billing_bp = Blueprint('billing', __name__)


@billing_bp.route('/billing')
def pos_index():
    db = get_db_connection()
    if not db:
        return "Database connection error!", 500

    cursor = db.cursor(dictionary=True)

    try:
        # Fetch all products with stock
        cursor.execute("""
            SELECT product_id, product_name, barcode, category, purchase_price,
                   selling_price, stock_quantity, minimum_stock, expiry_date
            FROM products
            ORDER BY product_name ASC
        """)
        products = cursor.fetchall()

        # Fetch distinct categories
        cursor.execute("SELECT category_name FROM categories ORDER BY category_name ASC")
        categories = [row['category_name'] for row in cursor.fetchall()]
        if not categories:
            cursor.execute("SELECT DISTINCT category FROM products WHERE category IS NOT NULL ORDER BY category ASC")
            categories = [row['category'] for row in cursor.fetchall()]

        # Fetch active customers
        cursor.execute("SELECT customer_id, customer_name, phone FROM customers ORDER BY customer_name ASC")
        customers = cursor.fetchall()

        # Generate next invoice preview
        cursor.execute("SELECT COALESCE(MAX(sale_id), 0) + 1 AS next_id FROM sales")
        next_sale_id = cursor.fetchone()["next_id"]
        today_str = datetime.date.today().strftime("%Y%m%d")
        invoice_preview = f"INV-{today_str}-{next_sale_id:04d}"

        return render_template(
            "billing.html",
            products=products,
            categories=categories,
            customers=customers,
            invoice_preview=invoice_preview
        )

    finally:
        cursor.close()
        db.close()


@billing_bp.route('/api/products/search')
def api_search_products():
    query = request.args.get('q', '').strip()
    db = get_db_connection()
    if not db:
        return jsonify({'error': 'DB Error'}), 500

    cursor = db.cursor(dictionary=True)
    try:
        if query:
            cursor.execute("""
                SELECT product_id, product_name, barcode, category, selling_price, stock_quantity
                FROM products
                WHERE product_name LIKE %s OR barcode LIKE %s
                LIMIT 20
            """, (f"%{query}%", f"%{query}%"))
        else:
            cursor.execute("""
                SELECT product_id, product_name, barcode, category, selling_price, stock_quantity
                FROM products
                ORDER BY product_name ASC
                LIMIT 20
            """)
        results = cursor.fetchall()
        for r in results:
            r['selling_price'] = float(r['selling_price'])
        return jsonify(results)
    finally:
        cursor.close()
        db.close()


@billing_bp.route('/api/products/barcode/<barcode>')
def api_product_by_barcode(barcode):
    barcode = barcode.strip()
    db = get_db_connection()
    if not db:
        return jsonify({'error': 'DB Error'}), 500

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT product_id, product_name, barcode, category, selling_price, stock_quantity, minimum_stock
            FROM products
            WHERE barcode = %s
            LIMIT 1
        """, (barcode,))
        product = cursor.fetchone()
        if not product:
            return jsonify({'success': False, 'message': f'No product found for barcode: {barcode}'}), 404

        product['selling_price'] = float(product['selling_price'])
        return jsonify({'success': True, 'product': product})
    finally:
        cursor.close()
        db.close()


@billing_bp.route('/api/sales/create', methods=['POST'])
def api_create_sale():
    data = request.get_json()
    if not data or not data.get('items'):
        return jsonify({'success': False, 'message': 'No items in cart to checkout'}), 400

    customer_id = data.get('customer_id') or None
    items = data.get('items', [])
    discount = float(data.get('discount', 0.0))
    tax_rate = float(data.get('tax_rate', 18.0))
    payment_method = data.get('payment_method', 'cash').lower()

    if payment_method not in ['cash', 'card', 'upi']:
        payment_method = 'cash'

    db = get_db_connection()
    if not db:
        return jsonify({'success': False, 'message': 'Database connection failed'}), 500

    cursor = db.cursor(dictionary=True)

    try:
        # 1. Validate items and compute subtotal
        subtotal = 0.0
        validated_items = []

        for it in items:
            p_id = int(it['product_id'])
            qty = int(it['quantity'])
            if qty <= 0:
                continue

            cursor.execute("SELECT product_id, product_name, selling_price, stock_quantity FROM products WHERE product_id = %s FOR UPDATE", (p_id,))
            p_row = cursor.fetchone()

            if not p_row:
                db.rollback()
                return jsonify({'success': False, 'message': f"Product ID {p_id} not found"}), 400

            if p_row['stock_quantity'] < qty:
                db.rollback()
                return jsonify({
                    'success': False,
                    'message': f"Insufficient stock for '{p_row['product_name']}'. In stock: {p_row['stock_quantity']}, requested: {qty}"
                }), 400

            unit_price = float(p_row['selling_price'])
            item_sub = round(unit_price * qty, 2)
            subtotal += item_sub

            validated_items.append({
                'product_id': p_id,
                'product_name': p_row['product_name'],
                'quantity': qty,
                'price': unit_price,
                'subtotal': item_sub
            })

        if not validated_items:
            db.rollback()
            return jsonify({'success': False, 'message': 'No valid items found'}), 400

        # Calculations
        subtotal = round(subtotal, 2)
        discount = min(discount, subtotal)
        taxable_amt = max(0.0, subtotal - discount)
        tax_amount = round(taxable_amt * (tax_rate / 100.0), 2)
        final_amount = round(taxable_amt + tax_amount, 2)

        # User ID from session or default admin
        user_id = session.get('user_id')
        if not user_id:
            cursor.execute("SELECT user_id FROM users WHERE role = 'admin' LIMIT 1")
            u_row = cursor.fetchone()
            user_id = u_row['user_id'] if u_row else None

        # 2. Insert Sale record
        cursor.execute("""
            INSERT INTO sales (customer_id, user_id, total_amount, discount, tax_amount, final_amount, sale_date)
            VALUES (%s, %s, %s, %s, %s, %s, NOW())
        """, (customer_id, user_id, subtotal, discount, tax_amount, final_amount))
        sale_id = cursor.lastrowid

        # Format invoice number
        today_str = datetime.date.today().strftime("%Y%m%d")
        invoice_no = f"INV-{today_str}-{sale_id:04d}"

        # 3. Insert sale items, decrement stock, and record inventory transaction
        for it in validated_items:
            cursor.execute("""
                INSERT INTO sale_items (sale_id, product_id, quantity, price, subtotal)
                VALUES (%s, %s, %s, %s, %s)
            """, (sale_id, it['product_id'], it['quantity'], it['price'], it['subtotal']))

            cursor.execute("""
                UPDATE products
                SET stock_quantity = stock_quantity - %s
                WHERE product_id = %s
            """, (it['quantity'], it['product_id']))

            cursor.execute("""
                INSERT INTO inventory_transactions (product_id, transaction_type, quantity, transaction_date, notes)
                VALUES (%s, 'stock_out', %s, NOW(), %s)
            """, (it['product_id'], it['quantity'], f"POS Sale {invoice_no}"))

        # 4. Insert Payment record
        cursor.execute("""
            INSERT INTO payments (sale_id, payment_method, amount, payment_status, payment_date)
            VALUES (%s, %s, %s, 'completed', NOW())
        """, (sale_id, payment_method, final_amount))

        # Commit entire transaction
        db.commit()

        # Customer name
        cust_name = "Walk-in Customer"
        cust_phone = "-"
        if customer_id:
            cursor.execute("SELECT customer_name, phone FROM customers WHERE customer_id = %s", (customer_id,))
            c_row = cursor.fetchone()
            if c_row:
                cust_name = c_row['customer_name']
                cust_phone = c_row['phone'] or "-"

        # Verification QR payload
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        qr_payload = f"SMARTRETAIL:{invoice_no}|AMT:{final_amount:.2f}|METHOD:{payment_method.upper()}|DATE:{now_str}|STATUS:VERIFIED"

        return jsonify({
            'success': True,
            'sale_id': sale_id,
            'invoice_no': invoice_no,
            'customer_name': cust_name,
            'customer_phone': cust_phone,
            'subtotal': subtotal,
            'discount': discount,
            'tax_rate': tax_rate,
            'tax_amount': tax_amount,
            'final_amount': final_amount,
            'payment_method': payment_method,
            'items': validated_items,
            'sale_date': now_str,
            'qr_payload': qr_payload
        })

    except Exception as e:
        db.rollback()
        print("POS Checkout Transaction Error:", e)
        return jsonify({'success': False, 'message': f"Checkout error: {str(e)}"}), 500
    finally:
        cursor.close()
        db.close()


@billing_bp.route('/api/sales/<int:sale_id>/invoice')
def api_get_invoice(sale_id):
    db = get_db_connection()
    if not db:
        return jsonify({'error': 'DB Error'}), 500

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT s.sale_id, s.total_amount, s.discount, s.tax_amount, s.final_amount, s.sale_date,
                   c.customer_name, c.phone AS customer_phone, c.address AS customer_address,
                   p.payment_method, p.payment_status
            FROM sales s
            LEFT JOIN customers c ON s.customer_id = c.customer_id
            LEFT JOIN payments p ON s.sale_id = p.sale_id
            WHERE s.sale_id = %s
        """, (sale_id,))
        sale = cursor.fetchone()
        if not sale:
            return jsonify({'success': False, 'message': 'Invoice not found'}), 404

        cursor.execute("""
            SELECT si.sale_item_id, si.product_id, si.quantity, si.price, si.subtotal,
                   p.product_name, p.barcode
            FROM sale_items si
            JOIN products p ON si.product_id = p.product_id
            WHERE si.sale_id = %s
        """, (sale_id,))
        items = cursor.fetchall()

        sale_date_str = sale['sale_date'].strftime("%Y-%m-%d %H:%M:%S") if sale['sale_date'] else ""
        date_prefix = sale['sale_date'].strftime("%Y%m%d") if sale['sale_date'] else "20261110"
        invoice_no = f"INV-{date_prefix}-{sale_id:04d}"

        qr_payload = f"SMARTRETAIL:{invoice_no}|AMT:{float(sale['final_amount']):.2f}|DATE:{sale_date_str}|STATUS:VERIFIED"

        return jsonify({
            'success': True,
            'sale_id': sale['sale_id'],
            'invoice_no': invoice_no,
            'customer_name': sale['customer_name'] or "Walk-in Customer",
            'customer_phone': sale['customer_phone'] or "-",
            'customer_address': sale['customer_address'] or "-",
            'total_amount': float(sale['total_amount']),
            'discount': float(sale['discount']),
            'tax_amount': float(sale['tax_amount']),
            'final_amount': float(sale['final_amount']),
            'payment_method': sale['payment_method'] or "cash",
            'payment_status': sale['payment_status'] or "completed",
            'sale_date': sale_date_str,
            'qr_payload': qr_payload,
            'items': [
                {
                    'product_name': it['product_name'],
                    'barcode': it['barcode'] or "-",
                    'quantity': it['quantity'],
                    'price': float(it['price']),
                    'subtotal': float(it['subtotal'])
                }
                for it in items
            ]
        })
    finally:
        cursor.close()
        db.close()
