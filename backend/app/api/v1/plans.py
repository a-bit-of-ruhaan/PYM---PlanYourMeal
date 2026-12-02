from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    enforce_ai_quota,
    get_current_user,
    get_db,
)
from app.core.rate_limit import limiter
from app.models import User
from app.schemas.plans import (
    MealToggleRequest,
    MealToggleResponse,
    PlanRequest,
    PlanResponse,
    PlanSwapRequest,
    PlanSwapResponse,
)
from app.services.gemini_service import generate_plan
from app.services.plan_service import (
    get_active_plan_row,
    save_generated_plan,
    serialize_active_plan,
    swap_plan_meal,
)
from app.services.pricing_engine import price_catalog

router = APIRouter(prefix="/plans", tags=["plans"])


@router.post("/generate", response_model=PlanResponse)
@limiter.limit("5/minute")
async def create_plan(
    request: Request,
    payload: PlanRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PlanResponse:
    await enforce_ai_quota(session, user.id, "/plans/generate")
    try:
        recipes = await price_catalog(session, user.id, payload.city_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="City not found.") from None
    result = await generate_plan(session, recipes, payload)
    plan_row, _ = await save_generated_plan(session, user.id, payload, result)
    loaded = await get_active_plan_row(session, user.id)
    assert loaded is not None and loaded.id == plan_row.id
    return await serialize_active_plan(session, user.id, loaded, recipes)


@router.get("/current", response_model=PlanResponse)
async def get_current_plan(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PlanResponse:
    plan_row = await get_active_plan_row(session, user.id)
    if plan_row is None:
        raise HTTPException(status_code=404, detail="No active meal plan found.")
    return await serialize_active_plan(session, user.id, plan_row)


@router.post("/swap", response_model=PlanSwapResponse)
async def swap_meal_slot(
    payload: PlanSwapRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PlanSwapResponse:
    return await swap_plan_meal(session, user.id, payload)


@router.post("/toggle-meal", response_model=MealToggleResponse)
async def toggle_meal_completed(
    payload: MealToggleRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MealToggleResponse:
    plan_row = await get_active_plan_row(session, user.id)
    if plan_row is None:
        raise HTTPException(status_code=404, detail="No active meal plan found.")
    item = next(
        (
            row
            for row in plan_row.items
            if row.day == payload.day and row.slot == payload.slot
        ),
        None,
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Meal slot not found in active plan.")
    item.is_completed = payload.is_completed
    await session.commit()
    return MealToggleResponse(
        day=payload.day,
        slot=payload.slot,
        is_completed=item.is_completed,
    )
