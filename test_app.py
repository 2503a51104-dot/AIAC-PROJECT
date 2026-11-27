"""
Automated Test Suite for AI Smart Retail Store
Tests all endpoints, database queries, POS checkout transaction,
AI predictive analytics, PDF & Excel generation.
"""

import sys
from app import app


def run_tests():
    client = app.test_client()
    passed = 0
    failed = 0

    endpoints_to_test = [
        ('/', 'Dashboard'),
        ('/billing', 'POS Billing Workstation'),
        ('/products', 'Product Management'),
        ('/categories', 'Category Management'),
        ('/inventory', 'Inventory & Ledger'),
        ('/customers', 'Customer Directory'),
        ('/suppliers', 'Supplier Directory'),
        ('/sales', 'Sales History'),
        ('/payments', 'Payments Reconciliation'),
        ('/ai/analytics', 'AI Analytics Center'),
        ('/ai/forecast', 'AI Demand Forecasting'),
        ('/ai/recommendations', 'Smart Recommendations'),
        ('/reports', 'Reports Dashboard'),
        ('/reports/export/csv', 'CSV Report Export'),
        ('/reports/export/excel', 'Excel Report Export'),
        ('/users', 'User Accounts'),
        ('/settings', 'Store Settings'),
        ('/login', 'Login Authentication')
    ]

    print("==================================================")
    print("RUNNING AUTOMATED ENDPOINT TESTS")
    print("==================================================")

    for route, name in endpoints_to_test:
        try:
            res = client.get(route)
            if res.status_code == 200:
                print(f"  [PASS] {name} ({route}) -> HTTP 200 OK")
                passed += 1
            else:
                print(f"  [FAIL] {name} ({route}) -> HTTP {res.status_code}")
                failed += 1
        except Exception as e:
            print(f"  [ERROR] {name} ({route}) -> Exception: {e}")
            failed += 1

    print("\n--- Testing Barcode Lookup API ---")
    try:
        res = client.get('/api/products/barcode/8901000000011')
        data = res.get_json()
        if res.status_code == 200 and data.get('success'):
            print(f"  [PASS] Barcode API returned product: {data['product']['product_name']}")
            passed += 1
        else:
            print(f"  [FAIL] Barcode API returned: {data}")
            failed += 1
    except Exception as e:
        print(f"  [ERROR] Barcode API Exception: {e}")
        failed += 1

    print("\n--- Testing POS Checkout Transaction API ---")
    try:
        payload = {
            'customer_id': 1,
            'items': [{'product_id': 1, 'quantity': 1, 'price': 60.0}],
            'discount': 5.0,
            'tax_rate': 18.0,
            'payment_method': 'upi'
        }
        res = client.post('/api/sales/create', json=payload)
        data = res.get_json()
        if res.status_code == 200 and data.get('success'):
            sale_id = data['sale_id']
            print(f"  [PASS] POS Sale created #{sale_id}: Invoice {data['invoice_no']}, Total ₹{data['final_amount']}")
            passed += 1

            # Test PDF download for this newly created sale
            pdf_res = client.get(f'/sales/{sale_id}/pdf')
            if pdf_res.status_code == 200 and pdf_res.mimetype == 'application/pdf':
                print(f"  [PASS] ReportLab PDF Invoice generated successfully ({len(pdf_res.data)} bytes)")
                passed += 1
            else:
                print(f"  [FAIL] PDF generation returned HTTP {pdf_res.status_code}")
                failed += 1
        else:
            print(f"  [FAIL] POS Sale checkout returned: {data}")
            failed += 1
    except Exception as e:
        print(f"  [ERROR] POS Sale checkout Exception: {e}")
        failed += 1

    print("\n==================================================")
    print(f"TEST SUMMARY: {passed} PASSED, {failed} FAILED")
    print("==================================================")

    if failed > 0:
        sys.exit(1)


if __name__ == '__main__':
    run_tests()
