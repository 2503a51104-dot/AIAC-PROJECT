# AI Smart Retail Store Management System

A modern, enterprise-grade, full-stack Retail Store Management & POS System built with **Python Flask**, **MySQL 8.0**, **Chart.js**, and **scikit-learn Machine Learning**.

---

## 🌟 Key Modules & Features

### 1. Executive Dashboard (`/`)
- **Real-time KPI Metrics**: Gross Revenue, Completed Invoices, Catalog Products, Active Customers, Low Stock Alerts.
- **Interactive Visualizations**:
  - 7-Day Sales Trajectory (Line Chart with gradient area fill)
  - Category Revenue Share (Doughnut Chart)
  - Top-Selling Products by volume and revenue
  - Inventory Stock Health breakdown
- **Live Widgets**: Recent Transactions with receipt view, Critical low-stock warnings with 1-click restock, AI Insights Banner.

### 2. POS Billing Workstation (`/billing`)
- Dual-panel workstation inspired by modern commercial POS terminals.
- Instant search by product name, category pills, or barcode scanner.
- Dynamic cart with increment/decrement, subtotal, configurable GST tax rates (0%, 5%, 12%, 18%), and promotional discounts.
- Multi-tender payment support: **Cash**, **Card POS**, and **UPI Instant QR**.
- Atomic database checkout transactions: automatically updates `sales`, `sale_items`, `payments`, `inventory_transactions`, and decrements `products.stock_quantity`.

### 3. Mobile Camera Barcode & QR Scanner
- Integrated with `html5-qrcode`.
- Camera flip between Rear (Environment-facing) and Front cameras.
- Synthesized Web Audio API scan beeps and haptic vibration feedback.
- Instant barcode lookup via `/api/products/barcode/<code_or_sku>` with auto-add to POS cart.
- Manual barcode entry fallback.

### 4. Product & Category Management (`/products`, `/categories`)
- Complete CRUD operations for merchandise catalog.
- Barcodes, purchase/cost price, selling price, profit margin %, stock levels, minimum safety thresholds, and expiry dates.

### 5. Inventory & Stock Control Ledger (`/inventory`)
- Real-time inventory valuations (Cost Basis vs. Retail Valuation).
- Stock-In (Procurement), Stock-Out (Damage/Shrinkage/Returns), and Physical Audit Adjustments.
- Audited transaction ledger recording all stock movements.
- Expiry date monitoring (highlighting items expiring in ≤ 30 days).

### 6. Customer & Supplier Management (`/customers`, `/suppliers`)
- Shoppers directory with lifetime spend tracking and purchase history modal.
- Wholesale supplier directory with direct Restock Purchase Order (PO) creation.

### 7. Sales History & Auditing (`/sales`)
- Complete invoice ledger with filters for date ranges and payment methods.
- Dynamic thermal/A4 receipt modal with verifiable QR codes.
- 1-Click PDF invoice downloads generated via **ReportLab**.

### 8. Payments & Cash Drawer Reconciliation (`/payments`)
- Multi-channel tender breakdown: Cash, Card, and UPI.
- Settlement status tracking (Completed, Pending, Failed).

### 9. AI Analytics & Predictive Intelligence (`/ai/analytics`)
- **Demand Forecasting**: 7-day and 14-day sales projection curves using **scikit-learn Linear Regression**.
- **Stockout Runway Risk**: Calculates daily sales velocity and remaining days of inventory runway.
- **Smart Recommendations (EOQ)**: Calculates Economic Order Quantities, reorder triggers, and slow-moving clearance suggestions.
- Live model retrain trigger.

### 10. Reports & Data Export (`/reports`)
- Comprehensive reporting for Daily, Weekly, Monthly, and Custom date ranges.
- Export to **CSV** and styled **Excel (.xlsx)** via **openpyxl**.
- Print-ready reports via browser media queries.

---

## 🚀 How to Run the Application

### 1. Open Terminal in Project Directory
```powershell
cd "C:\Users\md nizamuddin\Documents\AI_Smart_Retail_Store"
```

### 2. Activate Virtual Environment & Start Server
```powershell
.\venv\Scripts\activate
python app.py
```

The web application will launch at: **http://127.0.0.1:5000**

---

## 🔑 Demo Login Credentials
- **Administrator**: `admin` / `admin123`
- **Cashier**: `cashier1` / `staff123`

---

## 🧪 Running Automated Tests
```powershell
python test_app.py
```
*(Runs 21 integration tests covering all endpoints, database queries, POS checkout, PDF generation, and Excel exports).*
