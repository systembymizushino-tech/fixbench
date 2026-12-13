from decimal import Decimal

# GST-style flat tax applied after discounts.
TAX_RATE = Decimal("0.18")

# Orders of BULK_THRESHOLD or more units of one SKU get BULK_DISCOUNT off that line.
BULK_THRESHOLD = 10
BULK_DISCOUNT = Decimal("0.05")

# Order-level coupons: code -> fraction off the subtotal.
COUPONS = {
    "WELCOME10": Decimal("0.10"),
    "FEST20": Decimal("0.20"),
}

CENT = Decimal("0.01")
