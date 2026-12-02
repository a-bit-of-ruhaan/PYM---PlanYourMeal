from dataclasses import dataclass
from decimal import Decimal
from typing import Sequence

from fastapi import HTTPException, status

from app.schemas.plans import MealSlot, PlanRequest
from app.services.pricing_engine import (
    PricedRecipe,
    has_excluded_ingredient,
    supports_cooking_setup,
)

MEAL_SLOTS: dict[int, tuple[MealSlot, ...]] = {
    2: ("breakfast", "dinner"),
    3: ("breakfast", "lunch", "dinner"),
    4: ("breakfast", "lunch", "dinner", "snack"),
}
DIET_ALLOWANCE = {
    "veg": {"veg"},
    "eggetarian": {"veg", "eggetarian"},
    "non_veg": {"veg", "eggetarian", "non_veg"},
}


@dataclass(frozen=True)
class PlannedMeal:
    day: int
    slot: MealSlot
    candidate: PricedRecipe


@dataclass(frozen=True)
class PlanResult:
    meals: tuple[PlannedMeal, ...]
    rationale: str
    planner: str

    @property
    def total_cost(self) -> Decimal:
        return sum(
            (meal.candidate.totals.cost for meal in self.meals),
            start=Decimal("0"),
        )

    @property
    def total_calories(self) -> Decimal:
        return sum(
            (meal.candidate.totals.calories for meal in self.meals),
            start=Decimal("0"),
        )

    @property
    def total_protein(self) -> Decimal:
        return sum(
            (meal.candidate.totals.protein for meal in self.meals),
            start=Decimal("0"),
        )


def filter_eligible_recipes(
    recipes: Sequence[PricedRecipe],
    diet: str,
    cooking_setup: str,
    allergies: Sequence[str],
    max_cost: Decimal | None = None,
) -> list[PricedRecipe]:
    excluded = set(allergies)
    allowed_diets = DIET_ALLOWANCE[diet]
    eligible: list[PricedRecipe] = []
    for candidate in recipes:
        recipe = candidate.recipe
        if max_cost is not None and candidate.totals.cost > max_cost:
            continue
        if recipe.diet_type not in allowed_diets:
            continue
        if not supports_cooking_setup(recipe.cooking_setups, cooking_setup):
            continue
        if has_excluded_ingredient(candidate, excluded):
            continue
        eligible.append(candidate)
    return eligible


def eligible_candidates(
    recipes: Sequence[PricedRecipe],
    request: PlanRequest,
) -> dict[MealSlot, list[PricedRecipe]]:
    eligible: dict[MealSlot, list[PricedRecipe]] = {
        slot: [] for slot in MEAL_SLOTS[request.meals_per_day]
    }
    filtered = filter_eligible_recipes(
        recipes,
        diet=request.diet,
        cooking_setup=request.cooking_setup,
        allergies=request.allergies,
        max_cost=request.budget,
    )
    for candidate in filtered:
        if candidate.recipe.meal_slot in eligible:
            eligible[candidate.recipe.meal_slot].append(candidate)

    # Ensure kettle_only / mess_hybrid or strict allergy profiles can fill every
    # requested meal slot using safe savory cross-slot recipes rather than failing.
    cross_slot_fallbacks: dict[MealSlot, tuple[MealSlot, ...]] = {
        "dinner": ("lunch",),
        "lunch": ("dinner",),
        "snack": ("breakfast",),
        "breakfast": ("snack",),
    }
    for slot, slot_candidates in eligible.items():
        if slot_candidates:
            continue
        fallback_slots = cross_slot_fallbacks.get(slot, ())
        for candidate in filtered:
            if candidate.recipe.meal_slot in fallback_slots:
                slot_candidates.append(candidate)

    for candidates in eligible.values():
        if request.nutrition_goal == "protein":
            candidates.sort(
                key=lambda item: (
                    not bool(set(item.recipe.taste_tags).intersection(request.tastes)),
                    -item.totals.protein,
                    item.totals.cost,
                    item.recipe.id,
                )
            )
        else:
            candidates.sort(
                key=lambda item: (
                    not bool(set(item.recipe.taste_tags).intersection(request.tastes)),
                    item.totals.cost,
                    item.recipe.id,
                )
            )
    return eligible


def build_rule_plan(
    recipes: Sequence[PricedRecipe],
    request: PlanRequest,
) -> PlanResult:
    candidates_by_slot = eligible_candidates(recipes, request)
    missing_slots = [slot for slot, candidates in candidates_by_slot.items() if not candidates]
    if missing_slots:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"No eligible recipes for: {', '.join(missing_slots)}.",
        )

    days = 7 if request.duration_type == "weekly" else 30
    slots = MEAL_SLOTS[request.meals_per_day]
    cheapest_by_slot = {
        slot: min(candidates, key=lambda item: item.totals.cost)
        for slot, candidates in candidates_by_slot.items()
    }
    minimum_day_cost = sum(
        (cheapest_by_slot[slot].totals.cost for slot in slots),
        start=Decimal("0"),
    )
    if minimum_day_cost * days > request.budget:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The selected budget is below the least-cost eligible meal plan.",
        )

    plan: list[PlannedMeal] = []
    spent = Decimal("0")
    for day in range(days):
        for slot_index, slot in enumerate(slots):
            remaining_minimum = sum(
                (
                    cheapest_by_slot[future_slot].totals.cost
                    for future_day in range(day, days)
                    for future_slot in slots[
                        slot_index + 1 if future_day == day else 0 :
                    ]
                ),
                start=Decimal("0"),
            )
            choices = candidates_by_slot[slot]
            start_index = (day + slot_index) % len(choices)
            rotated = choices[start_index:] + choices[:start_index]
            selected = next(
                (
                    candidate
                    for candidate in rotated
                    if spent + candidate.totals.cost + remaining_minimum <= request.budget
                ),
                None,
            )
            if selected is None:
                selected = cheapest_by_slot[slot]
                if spent + selected.totals.cost + remaining_minimum > request.budget:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail="Unable to fit an eligible plan within the selected budget.",
                    )
            spent += selected.totals.cost
            plan.append(PlannedMeal(day=day + 1, slot=slot, candidate=selected))

    return PlanResult(
        meals=tuple(plan),
        rationale="A balanced, budget-safe plan crafted from your city prices and kitchen setup.",
        planner="rules",
    )
