from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from database import get_db_connection

products_bp = Blueprint('products', __name__)


@products_bp.route('/products')
def index():
    db = get_db_connection()
    if not db:
        return "Database connection error!", 500

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT p.*,
                   CASE 
                       WHEN p.stock_quantity = 0 THEN 'Out of Stock'
                       WHEN p.stock_quantity <= p.minimum_stock THEN 'Low Stock'
                       ELSE 'In Stock'
                   END AS stock_status,
                   CASE 
                       WHEN p.selling_price > 0 AND p.purchase_price > 0 
                       THEN ROUND(((p.selling_price - p.purchase_price) / p.selling_price) * 100, 1)
                       ELSE 0.0
                   END AS margin_percent
            FROM products p
            ORDER BY p.product_id DESC
        """)
        products = cursor.fetchall()

        cursor.execute("SELECT * FROM categories ORDER BY category_name ASC")
        categories = cursor.fetchall()

        return render_template('products.html', products=products, categories=categories)
    finally:
        cursor.close()
        db.close()


@products_bp.route('/products/add', methods=['POST'])
def add_product():
    product_name = request.form.get('product_name', '').strip()
    barcode = request.form.get('barcode', '').strip() or None
    category = request.form.get('category', '').strip() or None
    purchase_price = request.form.get('purchase_price') or 0.0
    selling_price = request.form.get('selling_price') or 0.0
    stock_quantity = request.form.get('stock_quantity') or 0
    minimum_stock = request.form.get('minimum_stock') or 5
    expiry_date = request.form.get('expiry_date') or None

    if not product_name:
        flash("Product name is required!", "danger")
        return redirect(url_for('products.index'))

    db = get_db_connection()
    if not db:
        flash("Database connection failed!", "danger")
        return redirect(url_for('products.index'))

    cursor = db.cursor(dictionary=True)
    try:
        # Check duplicate barcode if provided
        if barcode:
            cursor.execute("SELECT product_id FROM products WHERE barcode = %s", (barcode,))
            if cursor.fetchone():
                flash(f"Barcode '{barcode}' is already in use by another product!", "danger")
                return redirect(url_for('products.index'))

        cursor.execute("""
            INSERT INTO products 
            (product_name, barcode, category, purchase_price, selling_price, stock_quantity, minimum_stock, expiry_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (product_name, barcode, category, purchase_price, selling_price, stock_quantity, minimum_stock, expiry_date))
        prod_id = cursor.lastrowid

        # Record initial stock in inventory transactions if stock > 0
        if int(stock_quantity) > 0:
            cursor.execute("""
                INSERT INTO inventory_transactions (product_id, transaction_type, quantity, transaction_date, notes)
                VALUES (%s, 'stock_in', %s, NOW(), 'Initial inventory stock')
            """, (prod_id, stock_quantity))

        db.commit()
        flash(f"Product '{product_name}' successfully added!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error adding product: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('products.index'))


@products_bp.route('/products/edit/<int:product_id>', methods=['POST'])
def edit_product(product_id):
    product_name = request.form.get('product_name', '').strip()
    barcode = request.form.get('barcode', '').strip() or None
    category = request.form.get('category', '').strip() or None
    purchase_price = request.form.get('purchase_price') or 0.0
    selling_price = request.form.get('selling_price') or 0.0
    stock_quantity = request.form.get('stock_quantity') or 0
    minimum_stock = request.form.get('minimum_stock') or 5
    expiry_date = request.form.get('expiry_date') or None

    db = get_db_connection()
    if not db:
        flash("Database connection failed!", "danger")
        return redirect(url_for('products.index'))

    cursor = db.cursor(dictionary=True)
    try:
        # Check barcode uniqueness
        if barcode:
            cursor.execute("SELECT product_id FROM products WHERE barcode = %s AND product_id != %s", (barcode, product_id))
            if cursor.fetchone():
                flash(f"Barcode '{barcode}' is already in use by another product!", "danger")
                return redirect(url_for('products.index'))

        cursor.execute("""
            UPDATE products
            SET product_name = %s, barcode = %s, category = %s, purchase_price = %s,
                selling_price = %s, stock_quantity = %s, minimum_stock = %s, expiry_date = %s
            WHERE product_id = %s
        """, (product_name, barcode, category, purchase_price, selling_price, stock_quantity, minimum_stock, expiry_date, product_id))
        db.commit()
        flash(f"Product '{product_name}' updated successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error updating product: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('products.index'))


@products_bp.route('/products/delete/<int:product_id>', methods=['POST'])
def delete_product(product_id):
    db = get_db_connection()
    if not db:
        flash("Database connection failed!", "danger")
        return redirect(url_for('products.index'))

    cursor = db.cursor(dictionary=True)
    try:
        # Check if product is in sales or purchase history
        cursor.execute("SELECT COUNT(*) AS cnt FROM sale_items WHERE product_id = %s", (product_id,))
        if cursor.fetchone()["cnt"] > 0:
            flash("Cannot delete product: Historical sales records are linked to this product. You can update stock to 0 instead.", "warning")
            return redirect(url_for('products.index'))

        cursor.execute("DELETE FROM products WHERE product_id = %s", (product_id,))
        db.commit()
        flash("Product deleted successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error deleting product: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('products.index'))


# --- Category Management Routes ---

@products_bp.route('/categories')
def categories_index():
    db = get_db_connection()
    if not db:
        return "Database connection error!", 500

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT c.*,
                   (SELECT COUNT(*) FROM products p WHERE p.category = c.category_name) AS product_count
            FROM categories c
            ORDER BY c.category_name ASC
        """)
        categories = cursor.fetchall()
        return render_template('categories.html', categories=categories)
    finally:
        cursor.close()
        db.close()


@products_bp.route('/categories/add', methods=['POST'])
def add_category():
    category_name = request.form.get('category_name', '').strip()
    description = request.form.get('description', '').strip()

    if not category_name:
        flash("Category name is required!", "danger")
        return redirect(url_for('products.categories_index'))

    db = get_db_connection()
    cursor = db.cursor()
    try:
        cursor.execute("INSERT INTO categories (category_name, description) VALUES (%s, %s)", (category_name, description))
        db.commit()
        flash(f"Category '{category_name}' created successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error adding category: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('products.categories_index'))


@products_bp.route('/categories/edit/<int:category_id>', methods=['POST'])
def edit_category(category_id):
    category_name = request.form.get('category_name', '').strip()
    description = request.form.get('description', '').strip()

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    try:
        # Get old category name to update products
        cursor.execute("SELECT category_name FROM categories WHERE category_id = %s", (category_id,))
        old_row = cursor.fetchone()
        old_name = old_row['category_name'] if old_row else None

        cursor.execute("""
            UPDATE categories
            SET category_name = %s, description = %s
            WHERE category_id = %s
        """, (category_name, description, category_id))

        if old_name and old_name != category_name:
            cursor.execute("UPDATE products SET category = %s WHERE category = %s", (category_name, old_name))

        db.commit()
        flash("Category updated successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error updating category: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('products.categories_index'))


@products_bp.route('/categories/delete/<int:category_id>', methods=['POST'])
def delete_category(category_id):
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT category_name FROM categories WHERE category_id = %s", (category_id,))
        cat_row = cursor.fetchone()
        if cat_row:
            cursor.execute("UPDATE products SET category = NULL WHERE category = %s", (cat_row['category_name'],))
            cursor.execute("DELETE FROM categories WHERE category_id = %s", (category_id,))
            db.commit()
            flash("Category deleted successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error deleting category: {str(e)}", "danger")
    finally:
        cursor.close()
        db.close()

    return redirect(url_for('products.categories_index'))
