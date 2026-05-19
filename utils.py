from decimal import Decimal
from models import unit_category


CONVERSIONS = {
    ("kg", "gram"): Decimal("1000"),
    ("gram", "kg"): Decimal("0.001"),
    ("liter", "ml"): Decimal("1000"),
    ("ml", "liter"): Decimal("0.001"),
}


def convert_quantity(qty, from_unit, to_unit):
    qty = Decimal(qty)
    if from_unit == to_unit:
        return qty
    if unit_category(from_unit) != unit_category(to_unit):
        raise ValueError(f"وحدات غير متوافقة: {from_unit} ↔ {to_unit}")
    factor = CONVERSIONS.get((from_unit, to_unit))
    if factor is None:
        raise ValueError(f"تحويل غير مدعوم: {from_unit} → {to_unit}")
    return qty * factor


def ingredient_cost(material, used_quantity, used_unit):
    qty_in_purchase_unit = convert_quantity(used_quantity, used_unit, material.purchase_unit)
    return (qty_in_purchase_unit * material.unit_cost).quantize(Decimal("0.0001"))


def compute_product_totals(product):
    material_total = Decimal("0")
    breakdown = []
    for r in product.recipes:
        if not r.material:
            continue
        cost = ingredient_cost(r.material, r.used_quantity, r.used_unit)
        material_total += cost
        breakdown.append({
            "recipe": r,
            "material": r.material,
            "cost": cost,
        })

    fixed = Decimal(product.additional_cost_fixed or 0)
    pct = Decimal(product.additional_cost_pct or 0)
    additional = (fixed + (material_total * pct / Decimal("100"))).quantize(Decimal("0.0001"))

    total_cost = (material_total + additional).quantize(Decimal("0.0001"))
    profit_pct = Decimal(product.profit_percentage or 0)
    profit_amount = (total_cost * profit_pct / Decimal("100")).quantize(Decimal("0.0001"))
    selling_price = (total_cost + profit_amount).quantize(Decimal("0.0001"))

    return {
        "breakdown": breakdown,
        "material_total": material_total.quantize(Decimal("0.0001")),
        "additional": additional,
        "total_cost": total_cost,
        "profit_amount": profit_amount,
        "selling_price": selling_price,
        "net_profit": profit_amount,
    }


def fmt_money(value, symbol="ج.م"):
    if value is None:
        return f"0.00 {symbol}"
    q = Decimal(value).quantize(Decimal("0.01"))
    return f"{q:,.2f} {symbol}"
