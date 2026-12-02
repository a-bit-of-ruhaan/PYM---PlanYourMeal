from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable


@dataclass(frozen=True)
class RecipeTotals:
    cost: Decimal
    calories: Decimal
    protein: Decimal


def calculate_recipe_totals(
    components: Iterable[tuple[Decimal, Decimal, Decimal, Decimal]],
) -> RecipeTotals:
    """Aggregate quantity, unit price, calories/unit, and protein/unit values."""
    cost = Decimal("0")
    calories = Decimal("0")
    protein = Decimal("0")
    component_count = 0

    for quantity, unit_price, calories_per_unit, protein_per_unit in components:
        if quantity <= 0 or unit_price < 0 or calories_per_unit < 0 or protein_per_unit < 0:
            raise ValueError("Recipe quantities must be positive and measures nonnegative.")
        component_count += 1
        cost += quantity * unit_price
        calories += quantity * calories_per_unit
        protein += quantity * protein_per_unit

    if component_count == 0:
        raise ValueError("A recipe must contain at least one ingredient.")

    return RecipeTotals(
        cost=cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        calories=calories.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP),
        protein=protein.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP),
    )
