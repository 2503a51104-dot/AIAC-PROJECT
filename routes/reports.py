import io
import csv
import datetime
from flask import Blueprint, render_template, request, send_file, flash, redirect, url_for
from database import get_db_connection

reports_bp = Blueprint('reports', __name__)


@reports_bp.route('/reports')
def index():
    db = get_db_connection()
    if not db:
        return "Database error!", 500

    cursor = db.cursor(dictionary=True)
    report_type = request.args.get('type', 'monthly')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')

    try:
        # Date condition
        if report_type == 'daily':
            date_cond = "s.sale_date >= CURDATE()"
        elif report_type == 'weekly':
            date_cond = "s.sale_date >= CURDATE() - INTERVAL 7 DAY"
        elif report_type == 'custom' and start_date and end_date:
            date_cond = f"DATE(s.sale_date) BETWEEN '{start_date}' AND '{end_date}'"
        else: # monthly
            date_cond = "s.sale_date >= CURDATE() - INTERVAL 30 DAY"

        # 1. Performance Overview
        cursor.execute(f"""
            SELECT 
                COUNT(*) AS total_transactions,
                COALESCE(SUM(final_amount), 0) AS gross_revenue,
                COALESCE(SUM(discount), 0) AS total_discount,
                COALESCE(SUM(tax_amount), 0) AS total_tax,
                COALESCE(AVG(final_amount), 0) AS avg_basket_size
            FROM sales s
            WHERE {date_cond}
        """)
        summary = cursor.fetchone()

        # 2. Sales by Category
        cursor.execute(f"""
            SELECT p.category, 
                   COUNT(si.sale_item_id) AS items_sold_count,
                   COALESCE(SUM(si.quantity), 0) AS total_quantity,
                   COALESCE(SUM(si.subtotal), 0) AS category_revenue
            FROM sale_items si
            JOIN products p ON si.product_id = p.product_id
            JOIN sales s ON si.sale_id = s.sale_id
            WHERE {date_cond}
            GROUP BY p.category
            ORDER BY category_revenue DESC
        """)
        category_report = cursor.fetchall()

        # 3. Top Products Sold
        cursor.execute(f"""
            SELECT p.product_name, p.barcode, p.category,
                   COALESCE(SUM(si.quantity), 0) AS total_qty_sold,
                   COALESCE(SUM(si.subtotal), 0) AS total_revenue
            FROM sale_items si
            JOIN products p ON si.product_id = p.product_id
            JOIN sales s ON si.sale_id = s.sale_id
            WHERE {date_cond}
            GROUP BY p.product_id
            ORDER BY total_qty_sold DESC
            LIMIT 10
        """)
        top_products = cursor.fetchall()

        # 4. Customer Purchase Breakdown
        cursor.execute(f"""
            SELECT c.customer_name, c.phone,
                   COUNT(s.sale_id) AS orders_count,
                   COALESCE(SUM(s.final_amount), 0) AS total_spent
            FROM sales s
            LEFT JOIN customers c ON s.customer_id = c.customer_id
            WHERE {date_cond}
            GROUP BY s.customer_id
            ORDER BY total_spent DESC
            LIMIT 10
        """)
        customer_report = cursor.fetchall()

        # 5. Day-by-day sales breakdown
        cursor.execute(f"""
            SELECT DATE(s.sale_date) AS sdate,
                   COUNT(s.sale_id) AS orders,
                   COALESCE(SUM(s.total_amount), 0) AS gross,
                   COALESCE(SUM(s.discount), 0) AS discounts,
                   COALESCE(SUM(s.tax_amount), 0) AS tax,
                   COALESCE(SUM(s.final_amount), 0) AS net
            FROM sales s
            WHERE {date_cond}
            GROUP BY DATE(s.sale_date)
            ORDER BY sdate DESC
        """)
        daily_breakdown = cursor.fetchall()

        return render_template(
            'reports.html',
            summary=summary,
            category_report=category_report,
            top_products=top_products,
            customer_report=customer_report,
            daily_breakdown=daily_breakdown,
            report_type=report_type,
            start_date=start_date or '',
            end_date=end_date or ''
        )
    finally:
        cursor.close()
        db.close()


@reports_bp.route('/reports/export/csv')
def export_csv():
    db = get_db_connection()
    if not db:
        return "Database error", 500

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT s.sale_id, s.sale_date, c.customer_name, c.phone,
                   s.total_amount, s.discount, s.tax_amount, s.final_amount,
                   p.payment_method, p.payment_status
            FROM sales s
            LEFT JOIN customers c ON s.customer_id = c.customer_id
            LEFT JOIN payments p ON s.sale_id = p.sale_id
            ORDER BY s.sale_date DESC
        """)
        rows = cursor.fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Invoice ID', 'Date & Time', 'Customer Name', 'Phone', 'Subtotal (INR)', 'Discount (INR)', 'GST Tax (INR)', 'Final Amount (INR)', 'Payment Method', 'Payment Status'])

        for r in rows:
            date_str = r['sale_date'].strftime("%Y-%m-%d %H:%M:%S") if r['sale_date'] else ""
            inv_no = f"INV-{r['sale_id']:05d}"
            writer.writerow([
                inv_no,
                date_str,
                r['customer_name'] or 'Walk-in Customer',
                r['phone'] or 'N/A',
                float(r['total_amount']),
                float(r['discount']),
                float(r['tax_amount']),
                float(r['final_amount']),
                (r['payment_method'] or 'CASH').upper(),
                (r['payment_status'] or 'COMPLETED').upper()
            ])

        output.seek(0)
        return send_file(
            io.BytesIO(output.getvalue().encode('utf-8')),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f"SmartRetail_Sales_Report_{datetime.date.today().strftime('%Y%m%d')}.csv"
        )
    finally:
        cursor.close()
        db.close()


@reports_bp.route('/reports/export/excel')
def export_excel():
    db = get_db_connection()
    if not db:
        return "Database error", 500

    cursor = db.cursor(dictionary=True)
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Sales Report"

        # Headers
        headers = ['Invoice ID', 'Date & Time', 'Customer Name', 'Phone', 'Subtotal (₹)', 'Discount (₹)', 'Tax (₹)', 'Total Amount (₹)', 'Payment Method', 'Status']
        ws.append(headers)

        header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

        for col_num in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_num)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")

        cursor.execute("""
            SELECT s.sale_id, s.sale_date, c.customer_name, c.phone,
                   s.total_amount, s.discount, s.tax_amount, s.final_amount,
                   p.payment_method, p.payment_status
            FROM sales s
            LEFT JOIN customers c ON s.customer_id = c.customer_id
            LEFT JOIN payments p ON s.sale_id = p.sale_id
            ORDER BY s.sale_date DESC
        """)
        rows = cursor.fetchall()

        for idx, r in enumerate(rows, start=2):
            inv_no = f"INV-{r['sale_id']:05d}"
            date_str = r['sale_date'].strftime("%Y-%m-%d %H:%M") if r['sale_date'] else ""
            ws.append([
                inv_no,
                date_str,
                r['customer_name'] or 'Walk-in Customer',
                r['phone'] or 'N/A',
                float(r['total_amount']),
                float(r['discount']),
                float(r['tax_amount']),
                float(r['final_amount']),
                (r['payment_method'] or 'CASH').upper(),
                (r['payment_status'] or 'COMPLETED').upper()
            ])

        # Adjust column widths
        for col in ws.columns:
            max_len = max(len(str(cell.value or '')) for cell in col)
            col_letter = openpyxl.utils.get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)

        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"SmartRetail_Report_{datetime.date.today().strftime('%Y%m%d')}.xlsx",
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
    finally:
        cursor.close()
        db.close()
