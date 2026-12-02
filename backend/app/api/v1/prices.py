from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.models import Ingredient, User, UserPriceOverride
from app.schemas.plans import PriceOverrideRequest, PriceOverrideResponse

router = APIRouter(prefix="/prices", tags=["prices"])


@router.get("/overrides", response_model=list[PriceOverrideResponse])
async def list_price_overrides(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[PriceOverrideResponse]:
    rows = (
        await session.execute(
            select(UserPriceOverride, Ingredient)
            .join(Ingredient, Ingredient.id == UserPriceOverride.ingredient_id)
            .where(UserPriceOverride.user_id == user.id)
            .order_by(Ingredient.name)
        )
    ).all()
    return [
        PriceOverrideResponse(
            ingredient_slug=ingredient.slug,
            price_per_unit=override.price_per_unit,
            unit=ingredient.unit,
        )
        for override, ingredient in rows
    ]


@router.put(
    "/overrides/{ingredient_slug}",
    response_model=PriceOverrideResponse,
    status_code=status.HTTP_200_OK,
)
async def set_price_override(
    ingredient_slug: str,
    payload: PriceOverrideRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PriceOverrideResponse:
    ingredient = await session.scalar(
        select(Ingredient).where(
            Ingredient.slug == ingredient_slug,
            Ingredient.is_active.is_(True),
        )
    )
    if ingredient is None:
        raise HTTPException(status_code=404, detail="Ingredient not found.")
    override = UserPriceOverride(
        user_id=user.id,
        ingredient_id=ingredient.id,
        price_per_unit=payload.price_per_unit,
    )
    await session.merge(override)
    await session.commit()
    return PriceOverrideResponse(
        ingredient_slug=ingredient.slug,
        price_per_unit=payload.price_per_unit,
        unit=ingredient.unit,
    )


@router.delete("/overrides/{ingredient_slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_price_override(
    ingredient_slug: str,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    ingredient_id = await session.scalar(
        select(Ingredient.id).where(Ingredient.slug == ingredient_slug)
    )
    if ingredient_id is None:
        raise HTTPException(status_code=404, detail="Ingredient not found.")
    override = await session.get(
        UserPriceOverride, (user.id, ingredient_id)
    )
    if override is not None:
        await session.delete(override)
        await session.commit()
