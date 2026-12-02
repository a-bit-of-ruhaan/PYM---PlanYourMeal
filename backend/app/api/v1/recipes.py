from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.models import User
from app.schemas.plans import IngredientResponse, RecipeResponse
from app.services.pricing_engine import PricedRecipe, price_catalog

router = APIRouter(prefix="/recipes", tags=["recipes"])


def recipe_response(candidate: PricedRecipe) -> RecipeResponse:
    recipe = candidate.recipe
    return RecipeResponse(
        id=recipe.id,
        slug=recipe.slug,
        name=recipe.name,
        diet_type=recipe.diet_type,  # type: ignore[arg-type]
        meal_slot=recipe.meal_slot,  # type: ignore[arg-type]
        cooking_setups=recipe.cooking_setups,
        taste_tags=recipe.taste_tags,
        prep_minutes=recipe.prep_minutes,
        utensils=recipe.utensils,
        cost=candidate.totals.cost,
        calories=candidate.totals.calories,
        protein=candidate.totals.protein,
        ingredients=[
            IngredientResponse(
                slug=item.ingredient.slug,
                name=item.ingredient.name,
                category=item.ingredient.category,
                unit=item.ingredient.unit,
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_cost=item.line_cost.quantize(
                    Decimal("0.01"),
                    rounding=ROUND_HALF_UP,
                ),
            )
            for item in candidate.ingredients
        ],
        steps=recipe.steps,
    )


@router.get("", response_model=list[RecipeResponse])
async def list_recipes(
    city_id: int = Query(gt=0),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[RecipeResponse]:
    try:
        recipes = await price_catalog(session, user.id, city_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="City not found.") from None
    return [recipe_response(candidate) for candidate in recipes]


@router.get("/{recipe_slug}", response_model=RecipeResponse)
async def get_recipe(
    recipe_slug: str,
    city_id: int = Query(gt=0),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> RecipeResponse:
    try:
        recipes = await price_catalog(session, user.id, city_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="City not found.") from None
    for candidate in recipes:
        if candidate.recipe.slug == recipe_slug:
            return recipe_response(candidate)
    raise HTTPException(status_code=404, detail="Recipe not found.")
