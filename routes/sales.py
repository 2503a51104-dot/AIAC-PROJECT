import io
import datetime
from flask import Blueprint, render_template, request, send_file, flash, redirect, url_for
from database import get_db_connection

sales_bp = Blueprint('sales', __name__)


@sales_bp.route('/sales')
def index():
    db = get_db_connection()
    if not db:
        return "Database connection error!", 500

    cursor = db.cursor(dictionary=True)

    date_filter = request.args.get('date_filter', 'all')
    payment_filter = request.args.get('payment_method', 'all')
    search_q = request.args.get('q', '').strip()

    try:
        where_clauses = ["1=1"]
        params = []

        if date_filter == 'today':
            where_clauses.append("DATE(s.sale_date) = CURDATE()")
        elif date_filter == 'yesterday':
            where_clauses.append("DATE(s.sale_date) = CURDATE() - INTERVAL 1 DAY")
        elif date_filter == 'week':
            where_clauses.append("s.sale_date >= CURDATE() - INTERVAL 7 DAY")
        elif date_filter == 'month':
            where_clauses.append("s.sale_date >= CURDATE() - INTERVAL 30 DAY")

        if payment_filter != 'all':
            where_clauses.append("p.payment_method = %s")
            params.append(payment_filter)

        if search_q:
            where_clauses.append("(c.customer_name LIKE %s OR s.sale_id LIKE %s)")
            params.extend([f"%{search_q}%", f"%{search_q}%"])

        query = f"""
            SELECT s.*,
                   c.customer_name, c.phone AS customer_phone,
                   p.payment_method, p.payment_status,
                   (SELECT COUNT(*) FROM sale_items WHERE sale_id = s.sale_id) AS items_count
            FROM sales s
            LEFT JOIN customers c ON s.customer_id = c.customer_id
            LEFT JOIN payments p ON s.sale_id = p.sale_id
            WHERE {" AND ".join(where_clauses)}
            ORDER BY s.sale_date DESC
        """
        cursor.execute(query, tuple(params))
        sales = cursor.fetchall()

        # Sales KPI aggregations
        cursor.execute("""
            SELECT 
                COUNT(*) AS total_sales_count,
                COALESCE(SUM(final_amount), 0) AS total_revenue,
                COALESCE(AVG(final_amount), 0) AS avg_ticket_size,
                COALESCE(SUM(discount), 0) AS total_discounts_given
            FROM sales
        """)
        summary = cursor.fetchone()

        return render_template(
            'sales.html',
            sales=sales,
            summary=summary,
            current_date_filter=date_filter,
            current_payment_filter=payment_filter,
            search_query=search_q
        )
    finally:
        cursor.close()
        db.close()


@sales_bp.route('/sales/<int:sale_id>/pdf')
def download_pdf(sale_id):
    """Generates and downloads a PDF invoice using ReportLab."""
    db = get_db_connection()
    if not db:
        flash("Database error", "danger")
        return redirect(url_for('sales.index'))

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT s.*, c.customer_name, c.phone AS customer_phone, c.address AS customer_address,
                   p.payment_method, p.payment_status
            FROM sales s
            LEFT JOIN customers c ON s.customer_id = c.customer_id
            LEFT JOIN payments p ON s.sale_id = p.sale_id
            WHERE s.sale_id = %s
        """, (sale_id,))
        sale = cursor.fetchone()
        if not sale:
            flash("Invoice not found!", "danger")
            return redirect(url_for('sales.index'))

        cursor.execute("""
            SELECT si.*, p.product_name, p.barcode
            FROM sale_items si
            JOIN products p ON si.product_id = p.product_id
            WHERE si.sale_id = %s
        """, (sale_id,))
        items = cursor.fetchall()

        # Build PDF using ReportLab
        from reportlab.lib.pagesizes import letter
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib import colors

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        elements = []
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle('Title', parent=styles['Heading1'], fontSize=18, textColor=colors.HexColor('#0f172a'), spaceAfter=4)
        subtitle_style = ParagraphStyle('SubTitle', parent=styles['Normal'], fontSize=9, textColor=colors.HexColor('#64748b'), spaceAfter=12)
        normal_style = styles['Normal']
        bold_style = ParagraphStyle('Bold', parent=styles['Normal'], fontName='Helvetica-Bold')

        date_prefix = sale['sale_date'].strftime("%Y%m%d") if sale['sale_date'] else "20261110"
        invoice_no = f"INV-{date_prefix}-{sale_id:04d}"
        sale_date_str = sale['sale_date'].strftime("%d %b %Y, %I:%M %p") if sale['sale_date'] else ""

        elements.append(Paragraph("<b>SMART RETAIL AI STORE</b>", title_style))
        elements.append(Paragraph("Intelligent Automated Retail Management System<br/>GSTIN: 27ABCDE1234F1Z5 | Phone: +91 98765 43210", subtitle_style))
        elements.append(Spacer(1, 10))

        # Invoice Meta Header Table
        meta_data = [
            [Paragraph(f"<b>Invoice No:</b> {invoice_no}", normal_style), Paragraph(f"<b>Customer:</b> {sale['customer_name'] or 'Walk-in Customer'}", normal_style)],
            [Paragraph(f"<b>Date:</b> {sale_date_str}", normal_style), Paragraph(f"<b>Contact:</b> {sale['customer_phone'] or 'N/A'}", normal_style)],
            [Paragraph(f"<b>Payment Mode:</b> {(sale['payment_method'] or 'CASH').upper()}", normal_style), Paragraph(f"<b>Status:</b> {(sale['payment_status'] or 'COMPLETED').upper()}", normal_style)]
        ]
        meta_table = Table(meta_data, colWidths=[270, 270])
        meta_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#f8fafc')),
            ('PADDING', (0,0), (-1,-1), 6),
            ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#e2e8f0')),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        elements.append(meta_table)
        elements.append(Spacer(1, 15))

        # Items Table
        item_data = [["#", "Item Description", "Qty", "Unit Price", "Subtotal"]]
        for idx, it in enumerate(items, 1):
            item_data.append([
                str(idx),
                it['product_name'],
                str(it['quantity']),
                f"₹{float(it['price']):.2f}",
                f"₹{float(it['subtotal']):.2f}"
            ])

        items_table = Table(item_data, colWidths=[30, 260, 50, 100, 100])
        items_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f172a')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('ALIGN', (2, 0), (-1, -1), 'RIGHT'),
            ('PADDING', (0, 1), (-1, -1), 6),
        ]))
        elements.append(items_table)
        elements.append(Spacer(1, 12))

        # Totals Table
        totals_data = [
            ["", "Subtotal:", f"₹{float(sale['total_amount']):.2f}"],
            ["", "Discount:", f"-₹{float(sale['discount']):.2f}"],
            ["", "GST Tax:", f"+₹{float(sale['tax_amount']):.2f}"],
            ["", "<b>Grand Total:</b>", f"<b>₹{float(sale['final_amount']):.2f}</b>"]
        ]
        totals_table = Table(totals_data, colWidths=[290, 150, 100])
        totals_table.setStyle(TableStyle([
            ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
            ('PADDING', (0, 0), (-1, -1), 4),
            ('LINEABOVE', (1, -1), (-1, -1), 1.5, colors.HexColor('#0f172a')),
        ]))
        elements.append(totals_table)
        elements.append(Spacer(1, 25))

        elements.append(Paragraph("<i>Thank you for shopping with SmartRetail AI Mart! This is a system-generated electronic tax invoice.</i>", subtitle_style))

        doc.build(elements)
        buffer.seek(0)
        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"{invoice_no}.pdf",
            mimetype='application/pdf'
        )

    except Exception as e:
        print("PDF Generation Error:", e)
        flash(f"Error generating PDF: {str(e)}", "danger")
        return redirect(url_for('sales.index'))
    finally:
        cursor.close()
        db.close()
