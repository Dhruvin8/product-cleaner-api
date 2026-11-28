"""Pure input-cleaning and validation functions shared by import and API code."""
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

VALID_CATEGORIES = {"lighting", "seating", "storage"}
SKU_PATTERN = re.compile(r"^[A-Z]{3}-[0-9]{3}$")
PRICE_PATTERN = re.compile(r"^[0-9]+(?:\.[0-9]{1,2})?$")


class RowValidationError(ValueError):
    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


def clean_sku(value):
    sku = (value or "").strip().upper()
    if not SKU_PATTERN.fullmatch(sku):
        raise RowValidationError("invalid_sku")
    return sku


def clean_name(value):
    name = " ".join((value or "").split())
    if not name:
        raise RowValidationError("missing_name")
    return name


def clean_category(value):
    category = (value or "").strip().lower()
    if category not in VALID_CATEGORIES:
        raise RowValidationError("unknown_category")
    return category


def clean_price_to_paise(value):
    raw = (value or "").strip()
    raw = raw.replace("₹", "").replace(",", "")
    raw = re.sub(r"\s+", "", raw)
    if not PRICE_PATTERN.fullmatch(raw):
        raise RowValidationError("invalid_price")
    try:
        amount = Decimal(raw)
    except InvalidOperation:
        raise RowValidationError("invalid_price")
    if amount <= 0:
        raise RowValidationError("invalid_price")
    paise = amount * 100
    if paise != paise.to_integral_value():
        raise RowValidationError("invalid_price")
    return int(paise)


def clean_stock(value):
    raw = (value or "").strip()
    if raw == "":
        return 0
    if not re.fullmatch(r"[0-9]+", raw):
        raise RowValidationError("invalid_stock")
    return int(raw)


def clean_date(value):
    raw = (value or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        raise RowValidationError("invalid_date")
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        raise RowValidationError("invalid_date")


def clean_csv_row(row):
    """Validate fields in the exact order specified by the assignment."""
    sku = clean_sku(row.get("sku"))
    name = clean_name(row.get("name"))
    category = clean_category(row.get("category"))
    price_paise = clean_price_to_paise(row.get("price"))
    stock = clean_stock(row.get("stock"))
    updated_at = clean_date(row.get("updated_at"))
    return {
        "sku": sku,
        "name": name,
        "category": category,
        "price_paise": price_paise,
        "stock": stock,
        "updated_at": updated_at,
    }
