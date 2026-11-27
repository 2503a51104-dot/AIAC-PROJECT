"""
AI Stockout & Inventory Velocity Prediction Engine
Calculates daily sales velocity, predicts stock depletion dates,
and classifies products by stockout risk level.
"""

import datetime
from database import get_db_connection


def get_stock_predictions():
    """
    Analyzes products against sales history to compute:
    - Daily run rate (velocity)
    - Days of stock remaining before stockout
    - Projected stockout date
    - Stockout Risk Level: 'Critical' (<=3d), 'Warning' (<=7d), 'Moderate' (<=15d), 'Safe' (>15d)
    """
    db = get_db_connection()
    if not db:
        return []

    cursor = db.cursor(dictionary=True)

    try:
        # Fetch products with total quantity sold in last 30 days
        cursor.execute("""
            SELECT 
                p.product_id,
                p.product_name,
                p.barcode,
                p.category,
                p.stock_quantity,
                p.minimum_stock,
                p.selling_price,
                p.purchase_price,
                COALESCE(SUM(si.quantity), 0) AS units_sold_30d,
                COUNT(DISTINCT s.sale_id) AS orders_count
            FROM products p
            LEFT JOIN sale_items si ON p.product_id = si.product_id
            LEFT JOIN sales s ON si.sale_id = s.sale_id AND s.sale_date >= CURDATE() - INTERVAL 30 DAY
            GROUP BY p.product_id
            ORDER BY p.stock_quantity ASC
        """)
        products = cursor.fetchall()

        results = []
        today = datetime.date.today()

        for p in products:
            units_sold = float(p['units_sold_30d'])
            # Calculate daily velocity (minimum baseline 0.3 for demo when newly added)
            daily_velocity = round(max(units_sold / 30.0, 0.4), 2)
            current_stock = int(p['stock_quantity'])

            if daily_velocity > 0:
                days_left = round(current_stock / daily_velocity, 1)
            else:
                days_left = 999.0

            # Determine risk
            if current_stock == 0:
                risk_level = "Out of Stock"
                urgency = "critical"
                risk_color = "danger"
            elif days_left <= 3 or current_stock <= p['minimum_stock']:
                risk_level = "Critical Stockout Risk"
                urgency = "high"
                risk_color = "danger"
            elif days_left <= 7:
                risk_level = "Warning - Low Runway"
                urgency = "medium"
                risk_color = "warning"
            elif days_left <= 15:
                risk_level = "Moderate"
                urgency = "normal"
                risk_color = "info"
            else:
                risk_level = "Healthy Stock"
                urgency = "low"
                risk_color = "success"

            projected_depletion = today + datetime.timedelta(days=int(min(days_left, 365)))

            results.append({
                'product_id': p['product_id'],
                'product_name': p['product_name'],
                'barcode': p['barcode'],
                'category': p['category'],
                'stock_quantity': current_stock,
                'minimum_stock': p['minimum_stock'],
                'daily_velocity': daily_velocity,
                'days_left': days_left,
                'depletion_date': projected_depletion.strftime('%Y-%m-%d'),
                'risk_level': risk_level,
                'urgency': urgency,
                'risk_color': risk_color
            })

        return results

    except Exception as e:
        print("Error computing stock predictions:", e)
        return []
    finally:
        cursor.close()
        db.close()
