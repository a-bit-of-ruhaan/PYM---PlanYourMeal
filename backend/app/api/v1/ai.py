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
    ChefRequest,
    ChefResponse,
    ChefSuggestion,
    RecipeAssistRequest,
    RecipeAssistResponse,
)
from app.services.gemini_service import generate_chef_advice, generate_recipe_assist
from app.services.pricing_engine import price_catalog

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/chef", response_model=ChefResponse)
@limiter.limit("5/minute")
async def ask_chef(
    request: Request,
    payload: ChefRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ChefResponse:
    await enforce_ai_quota(session, user.id, "/ai/chef")
    try:
        recipes = await price_catalog(session, user.id, payload.city_id)
        suggestions, tip = await generate_chef_advice(payload, recipes)
    except ValueError as exc:
        if str(exc) == "Selected city does not exist.":
            raise HTTPException(status_code=404, detail="City not found.") from None
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return ChefResponse(
        tip=tip,
        suggestions=[
            ChefSuggestion(
                recipe_id=item.recipe.id,
                slug=item.recipe.slug,
                name=item.recipe.name,
                cost=item.totals.cost,
                calories=item.totals.calories,
                protein=item.totals.protein,
            )
            for item in suggestions
        ],
    )


@router.post("/recipe-assist", response_model=RecipeAssistResponse)
@limiter.limit("5/minute")
async def assist_recipe(
    request: Request,
    payload: RecipeAssistRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> RecipeAssistResponse:
    await enforce_ai_quota(session, user.id, "/ai/recipe-assist")
    try:
        recipes = await price_catalog(session, user.id, payload.city_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="City not found.") from None
    target = next(
        (item for item in recipes if item.recipe.slug == payload.recipe_slug),
        None,
    )
    if target is None:
        raise HTTPException(status_code=404, detail="Recipe not found.")
    guidance, tips, alternatives = await generate_recipe_assist(
        payload, target, recipes
    )
    return RecipeAssistResponse(
        guidance=guidance,
        tips=tips,
        alternatives=[
            ChefSuggestion(
                recipe_id=item.recipe.id,
                slug=item.recipe.slug,
                name=item.recipe.name,
                cost=item.totals.cost,
                calories=item.totals.calories,
                protein=item.totals.protein,
            )
            for item in alternatives
        ],
    )
