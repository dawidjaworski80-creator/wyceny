import math
from typing import Any, Dict, Iterable, Tuple


def get_item_markup(item: Dict[str, Any], legacy_markup: float = 0.0) -> float:
    try:
        markup = float(item.get("markup", legacy_markup) or 0.0)
    except (TypeError, ValueError):
        return 0.0
    return markup if math.isfinite(markup) and markup >= 0 else 0.0


def calculate_quote_totals(
    items: Iterable[Dict[str, Any]],
    discount_pct: float,
    vat_rate: float,
    legacy_markup: float = 0.0,
) -> Tuple[float, float, float, float, float]:
    subtotal = 0.0
    for item in items:
        quantity = int(item.get("quantity", 1) or 1)
        item_cost = float(item.get("material_cost", 0) or 0)
        for operation in item.get("operations", []):
            item_cost += float(operation.get("cost", 0))
        markup = get_item_markup(item, legacy_markup)
        subtotal += item_cost * quantity * (1 + markup / 100.0)

    discount_amount = subtotal * (discount_pct / 100.0)
    net_total = subtotal - discount_amount
    vat_amount = net_total * (vat_rate / 100.0)
    gross_total = net_total + vat_amount
    return subtotal, discount_amount, net_total, vat_amount, gross_total
