import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "smartretail-ai-store-secret-key-2026")
    STORE_NAME = "SmartRetail AI Mart"
    STORE_TAGLINE = "Intelligent Retail & Automated POS"
    STORE_ADDRESS = "Plot 42, Silicon Square, Tech Park Road, Mumbai, Maharashtra"
    STORE_PHONE = "+91 98765 43210"
    STORE_EMAIL = "contact@smartretail.store"
    STORE_GSTIN = "27ABCDE1234F1Z5"
    CURRENCY_SYMBOL = "₹"
    DEFAULT_TAX_RATE = 18.0  # GST in %
    LOW_STOCK_THRESHOLD = 10
