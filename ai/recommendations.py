"""
AI Smart Recommendations & Inventory Optimization Engine
Computes Economic Order Quantity (EOQ), re-order points,
and identifies slow-moving or high-potential products.
"""

import math
from database import get_db_connection


def get_smart_recommendations():
    """
    Returns AI actionable recommendations:
    1. Restock Recommendations (EOQ and Reorder Points)
    2. Slow-Moving / Dead Stock Markdown Suggestions
    3. High-Velocity Bundle Opportunities
    """
    db = get_db_connection()
    if not db:
        return []

    cursor = db.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT 
                p.product_id,
                p.product_name,
                p.category,
                p.stock_quantity,
                p.minimum_stock,
                p.purchase_price,
                p.selling_price,
                COALESCE(SUM(si.quantity), 0) AS total_sold
            FROM products p
            LEFT JOIN sale_items si ON p.product_id = si.product_id
            GROUP BY p.product_id
            ORDER BY total_sold DESC
        """)
        products = cursor.fetchall()

        recommendations = []

        for p in products:
            stock = int(p['stock_quantity'])
            min_stock = int(p['minimum_stock'])
            sold = int(p['total_sold'])
            p_price = float(p['purchase_price'] or 20.0)
            s_price = float(p['selling_price'])
            margin = round(((s_price - p_price) / s_price) * 100, 1) if s_price > 0 else 0

            # 1. Restock Urgent Recommendation
            if stock <= min_stock or stock <= 10:
                # EOQ Formula: sqrt((2 * Annual_Demand * Order_Cost) / Holding_Cost)
                annual_demand = max(sold * 12, 120)
                order_cost = 50.0  # Fixed order processing cost
                holding_cost = max(p_price * 0.15, 5.0)  # 15% holding cost
                eoq = int(round(math.sqrt((2 * annual_demand * order_cost) / holding_cost)))
                suggested_order = max(eoq, min_stock * 2)

                recommendations.append({
                    'type': 'RESTOCK',
                    'badge': 'Restock Alert',
                    'badge_class': 'badge-danger',
                    'product_id': p['product_id'],
                    'product_name': p['product_name'],
                    'category': p['category'],
                    'title': f"Restock {p['product_name']} immediately",
                    'detail': f"Current stock ({stock} units) has fallen to or below the safety threshold ({min_stock} units).",
                    'action_text': f"Order {suggested_order} Units (EOQ)",
                    'suggested_quantity': suggested_order,
                    'estimated_cost': round(suggested_order * p_price, 2),
                    'metric': f"EOQ: {suggested_order} units",
                    'priority': 'High'
                })

            # 2. Slow-Moving Stock Suggestion
            elif stock > 30 and sold <= 2:
                discount_pct = 15
                new_price = round(s_price * (1 - (discount_pct / 100)), 2)
                recommendations.append({
                    'type': 'DISCOUNT',
                    'badge': 'Slow Moving',
                    'badge_class': 'badge-warning',
                    'product_id': p['product_id'],
                    'product_name': p['product_name'],
                    'category': p['category'],
                    'title': f"Run clearance promo on {p['product_name']}",
                    'detail': f"Holding high inventory ({stock} units) with low turnover. Apply a {discount_pct}% limited discount.",
                    'action_text': f"Apply {discount_pct}% Discount (₹{new_price})",
                    'suggested_quantity': stock,
                    'estimated_cost': 0,
                    'metric': f"Margin remains {max(margin - 15, 5):.1f}%",
                    'priority': 'Medium'
                })

            # 3. High Performing Star Product
            elif sold >= 5 and stock > min_stock:
                recommendations.append({
                    'type': 'PROMOTION',
                    'badge': 'Top Seller',
                    'badge_class': 'badge-success',
                    'product_id': p['product_id'],
                    'product_name': p['product_name'],
                    'category': p['category'],
                    'title': f"Feature {p['product_name']} at Checkout",
                    'detail': f"High velocity item ({sold} units sold). Place near billing counter to drive impulse upsells.",
                    'action_text': "Promote at Counter",
                    'suggested_quantity': 0,
                    'estimated_cost': 0,
                    'metric': f"{margin}% Profit Margin",
                    'priority': 'Growth'
                })

        return recommendations

    except Exception as e:
        print("Error computing recommendations:", e)
        return []
    finally:
        cursor.close()
        db.close()
