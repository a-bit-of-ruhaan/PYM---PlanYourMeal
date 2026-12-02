from decimal import Decimal
from typing import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    City,
    UserMealPlan,
    UserMealPlanItem,
    UserProfile,
)
from app.schemas.plans import (
    MealResponse,
    MealSlot,
    PlanRequest,
    PlanResponse,
    PlanSwapRequest,
    PlanSwapResponse,
    SwapMode,
)
from app.services.pricing_engine import PricedRecipe, price_catalog
from app.services.rule_planner import (
    MEAL_SLOTS,
    PlanResult,
    eligible_candidates,
)


def _daily_targets(nutrition_goal: str) -> tuple[int, int]:
    if nutrition_goal == "protein":
        return 2100, 90
    if nutrition_goal == "calories":
        return 2000, 75
    return 2000, 70


def _meal_response_from_priced(
    day: int,
    slot: MealSlot,
    priced: PricedRecipe,
    previous_cost: Decimal | None = None,
    is_completed: bool = False,
) -> MealResponse:
    recipe = priced.recipe
    return MealResponse(
        day=day,
        slot=slot,
        recipe_id=recipe.id,
        recipe_slug=recipe.slug,
        name=recipe.name,
        diet_type=recipe.diet_type,
        cooking_setups=recipe.cooking_setups,
        cost=priced.totals.cost,
        previous_cost=previous_cost,
        calories=priced.totals.calories,
        protein=priced.totals.protein,
        prep_minutes=recipe.prep_minutes,
        utensils=recipe.utensils,
        steps=recipe.steps,
        is_completed=is_completed,
    )


async def save_generated_plan(
    session: AsyncSession,
    user_id: int,
    request: PlanRequest,
    result: PlanResult,
) -> tuple[UserMealPlan, list[MealResponse]]:
    await session.execute(
        update(UserMealPlan)
        .where(UserMealPlan.user_id == user_id, UserMealPlan.is_active.is_(True))
        .values(is_active=False)
    )
    plan_row = UserMealPlan(
        user_id=user_id,
        duration_type=request.duration_type,
        budget=request.budget,
        grocery_split_percent=request.grocery_split_percent,
        city_id=request.city_id,
        diet=request.diet,
        cooking_setup=request.cooking_setup,
        meals_per_day=request.meals_per_day,
        tastes=list(request.tastes),
        allergies=list(request.allergies),
        rationale=result.rationale[:600],
        planner=result.planner,
        checked_ingredients=[],
        is_active=True,
    )
    session.add(plan_row)
    await session.flush()

    items: list[UserMealPlanItem] = []
    meal_responses: list[MealResponse] = []
    for planned_meal in result.meals:
        items.append(
            UserMealPlanItem(
                plan_id=plan_row.id,
                day=planned_meal.day,
                slot=planned_meal.slot,
                recipe_id=planned_meal.candidate.recipe.id,
                previous_recipe_cost=None,
                is_completed=False,
            )
        )
        meal_responses.append(
            _meal_response_from_priced(
                day=planned_meal.day,
                slot=planned_meal.slot,
                priced=planned_meal.candidate,
            )
        )
    session.add_all(items)
    await session.commit()
    return plan_row, meal_responses


async def get_active_plan_row(
    session: AsyncSession,
    user_id: int,
) -> UserMealPlan | None:
    return await session.scalar(
        select(UserMealPlan)
        .where(UserMealPlan.user_id == user_id, UserMealPlan.is_active.is_(True))
        .options(selectinload(UserMealPlan.items))
        .order_by(UserMealPlan.id.desc())
    )


async def serialize_active_plan(
    session: AsyncSession,
    user_id: int,
    plan_row: UserMealPlan,
    recipes: Sequence[PricedRecipe] | None = None,
) -> PlanResponse:
    priced_catalog = (
        list(recipes)
        if recipes is not None
        else await price_catalog(session, user_id, plan_row.city_id)
    )
    by_id = {candidate.recipe.id: candidate for candidate in priced_catalog}
    slots = MEAL_SLOTS.get(plan_row.meals_per_day, ("breakfast", "lunch", "dinner"))
    sorted_items = sorted(
        plan_row.items,
        key=lambda item: (
            item.day,
            slots.index(item.slot) if item.slot in slots else 99,
        ),
    )
    meals: list[MealResponse] = []
    total_cost = Decimal("0")
    total_calories = Decimal("0")
    total_protein = Decimal("0")
    for item in sorted_items:
        priced = by_id.get(item.recipe_id)
        if priced is None:
            continue
        total_cost += priced.totals.cost
        total_calories += priced.totals.calories
        total_protein += priced.totals.protein
        meals.append(
            _meal_response_from_priced(
                day=item.day,
                slot=item.slot,  # type: ignore[arg-type]
                priced=priced,
                previous_cost=item.previous_recipe_cost,
                is_completed=item.is_completed,
            )
        )

    profile = await session.get(UserProfile, user_id)
    if profile is not None:
        cal_target, prot_target = profile.calorie_target, profile.protein_target
    else:
        cal_target, prot_target = _daily_targets("none")

    return PlanResponse(
        plan_id=plan_row.id,
        duration_type=plan_row.duration_type,  # type: ignore[arg-type]
        budget=plan_row.budget,
        grocery_split_percent=plan_row.grocery_split_percent,
        daily_calorie_target=cal_target,
        daily_protein_target=prot_target,
        total_cost=total_cost,
        total_calories=total_calories,
        total_protein=total_protein,
        meals=meals,
        checked_ingredients=list(plan_row.checked_ingredients or []),
        rationale=plan_row.rationale,
        planner=plan_row.planner,  # type: ignore[arg-type]
    )


def _pick_swap_candidate(
    options: list[PricedRecipe],
    mode: SwapMode,
    current_cost: Decimal,
    total_cost: Decimal,
    budget: Decimal,
) -> PricedRecipe | None:
    within_budget = [
        item for item in options if total_cost - current_cost + item.totals.cost <= budget
    ]
    pool = within_budget if within_budget else options
    if not pool:
        return None
    if mode == "cheapest":
        return min(pool, key=lambda item: (item.totals.cost, -item.totals.protein, item.recipe.id))
    if mode == "protein":
        return max(pool, key=lambda item: (item.totals.protein, -item.totals.cost, -item.recipe.id))
    if mode == "variety":
        return pool[len(pool) // 2]
    # "smart" balances staying near/under current cost with good variety
    under_current = [item for item in pool if item.totals.cost <= current_cost]
    if under_current:
        return max(under_current, key=lambda item: (item.totals.protein, -item.totals.cost))
    return min(pool, key=lambda item: (item.totals.cost, -item.totals.protein))


async def swap_plan_meal(
    session: AsyncSession,
    user_id: int,
    payload: PlanSwapRequest,
) -> PlanSwapResponse:
    plan_row = await get_active_plan_row(session, user_id)
    if plan_row is None:
        raise HTTPException(status_code=404, detail="No active meal plan found.")

    target_item = next(
        (
            item
            for item in plan_row.items
            if item.day == payload.day and item.slot == payload.slot
        ),
        None,
    )
    if target_item is None:
        raise HTTPException(status_code=404, detail="Meal slot not found in active plan.")

    priced_catalog = await price_catalog(session, user_id, plan_row.city_id)
    by_id = {candidate.recipe.id: candidate for candidate in priced_catalog}
    current_priced = by_id.get(target_item.recipe_id)
    if current_priced is None:
        raise HTTPException(status_code=404, detail="Current meal recipe unavailable.")

    plan_request = PlanRequest(
        duration_type=plan_row.duration_type,  # type: ignore[arg-type]
        budget=plan_row.budget,
        grocery_split_percent=plan_row.grocery_split_percent,
        diet=plan_row.diet,  # type: ignore[arg-type]
        tastes=list(plan_row.tastes or []),  # type: ignore[arg-type]
        cooking_setup=plan_row.cooking_setup,  # type: ignore[arg-type]
        meals_per_day=plan_row.meals_per_day,
        city_id=plan_row.city_id,
        allergies=list(plan_row.allergies or []),
    )
    candidates_by_slot = eligible_candidates(priced_catalog, plan_request)
    slot_pool = [
        item
        for item in candidates_by_slot.get(payload.slot, [])
        if item.recipe.id != target_item.recipe_id
    ]
    if not slot_pool:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No compatible alternative meals match your setup and allergies.",
        )

    current_plan_total = sum(
        (
            by_id[item.recipe_id].totals.cost
            for item in plan_row.items
            if item.recipe_id in by_id
        ),
        start=Decimal("0"),
    )

    if payload.target_recipe_id is not None:
        chosen = next(
            (item for item in slot_pool if item.recipe.id == payload.target_recipe_id),
            None,
        )
        if chosen is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Selected replacement recipe is not compatible with your plan.",
            )
    else:
        chosen = _pick_swap_candidate(
            slot_pool,
            mode=payload.mode,
            current_cost=current_priced.totals.cost,
            total_cost=current_plan_total,
            budget=plan_row.budget,
        )
        if chosen is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No alternative fits your remaining budget.",
            )

    previous_cost = current_priced.totals.cost
    target_item.previous_recipe_cost = previous_cost
    target_item.recipe_id = chosen.recipe.id
    target_item.is_completed = False
    await session.commit()

    refreshed = await serialize_active_plan(session, user_id, plan_row, priced_catalog)
    updated_meal = next(
        meal
        for meal in refreshed.meals
        if meal.day == payload.day and meal.slot == payload.slot
    )
    return PlanSwapResponse(
        meal=updated_meal,
        previous_cost=previous_cost,
        total_cost=refreshed.total_cost,
        total_calories=refreshed.total_calories,
        total_protein=refreshed.total_protein,
    )


async def ensure_city_exists(session: AsyncSession, city_id: int) -> City:
    city = await session.get(City, city_id)
    if city is None:
        raise HTTPException(status_code=404, detail="City not found.")
    return city
