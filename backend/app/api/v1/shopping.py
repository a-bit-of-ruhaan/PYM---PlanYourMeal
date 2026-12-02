from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.models import Ingredient, User
from app.schemas.plans import ShoppingCheckRequest, ShoppingChecksResponse
from app.services.plan_service import get_active_plan_row

router = APIRouter(prefix="/shopping", tags=["shopping"])


@router.get("/checks", response_model=ShoppingChecksResponse)
async def get_shopping_checks(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ShoppingChecksResponse:
    plan_row = await get_active_plan_row(session, user.id)
    if plan_row is None:
        return ShoppingChecksResponse(checked_ingredients=[])
    return ShoppingChecksResponse(
        checked_ingredients=sorted(set(plan_row.checked_ingredients or []))
    )


@router.put("/checks/{ingredient_slug}", response_model=ShoppingChecksResponse)
async def set_shopping_check(
    ingredient_slug: str,
    payload: ShoppingCheckRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ShoppingChecksResponse:
    ingredient = await session.scalar(
        select(Ingredient).where(
            Ingredient.slug == ingredient_slug,
            Ingredient.is_active.is_(True),
        )
    )
    if ingredient is None:
        raise HTTPException(status_code=404, detail="Ingredient not found.")
    plan_row = await get_active_plan_row(session, user.id)
    if plan_row is None:
        raise HTTPException(status_code=404, detail="No active meal plan found.")

    current = set(plan_row.checked_ingredients or [])
    if payload.checked:
        current.add(ingredient_slug)
    else:
        current.discard(ingredient_slug)
    plan_row.checked_ingredients = sorted(current)
    await session.commit()
    return ShoppingChecksResponse(checked_ingredients=plan_row.checked_ingredients)
