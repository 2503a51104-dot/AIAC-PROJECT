import os
from flask import Flask, render_template
from config import Config
from routes.dashboard import dashboard_bp
from routes.billing import billing_bp
from routes.products import products_bp
from routes.inventory import inventory_bp
from routes.customers import customers_bp
from routes.suppliers import suppliers_bp
from routes.sales import sales_bp
from routes.payments import payments_bp
from routes.ai_analytics import ai_bp
from routes.reports import reports_bp
from routes.settings import settings_bp

app = Flask(__name__)
app.config.from_object(Config)

# Register Blueprints
app.register_blueprint(dashboard_bp)
app.register_blueprint(billing_bp)
app.register_blueprint(products_bp)
app.register_blueprint(inventory_bp)
app.register_blueprint(customers_bp)
app.register_blueprint(suppliers_bp)
app.register_blueprint(sales_bp)
app.register_blueprint(payments_bp)
app.register_blueprint(ai_bp)
app.register_blueprint(reports_bp)
app.register_blueprint(settings_bp)


# Inject global variables into all Jinja2 templates
@app.context_processor
def inject_global_settings():
    return {
        'store_name': Config.STORE_NAME,
        'store_tagline': Config.STORE_TAGLINE,
        'store_address': Config.STORE_ADDRESS,
        'store_phone': Config.STORE_PHONE,
        'store_email': Config.STORE_EMAIL,
        'store_gstin': Config.STORE_GSTIN,
        'currency_symbol': Config.CURRENCY_SYMBOL,
        'default_tax_rate': Config.DEFAULT_TAX_RATE
    }


# Custom Jinja2 Filters
@app.template_filter('currency')
def currency_filter(value):
    try:
        val = float(value)
        return f"{Config.CURRENCY_SYMBOL}{val:,.2f}"
    except (ValueError, TypeError):
        return f"{Config.CURRENCY_SYMBOL}0.00"


@app.template_filter('datetime_format')
def datetime_format_filter(value, fmt='%d %b %Y, %I:%M %p'):
    if not value:
        return '-'
    if hasattr(value, 'strftime'):
        return value.strftime(fmt)
    return str(value)


# Error Handlers
@app.errorhandler(404)
def not_found_error(error):
    return render_template('base.html', not_found=True), 404


@app.errorhandler(500)
def internal_error(error):
    return render_template('base.html', internal_error=True), 500


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
