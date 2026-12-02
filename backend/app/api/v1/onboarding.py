from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.models import City, User, UserProfile
from app.schemas.plans import UserProfileResponse, UserProfileUpsert
from app.services.plan_service import ensure_city_exists

router = APIRouter(prefix="/onboarding", tags=["onboarding"])


@router.get("/profile", response_model=UserProfileResponse)
async def get_profile(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> UserProfileResponse:
    profile = await session.get(UserProfile, user.id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not configured yet.")
    city = await session.get(City, profile.city_id)
    return UserProfileResponse(
        duration_type=profile.duration_type,  # type: ignore[arg-type]
        budget=profile.budget,
        grocery_split_percent=profile.grocery_split_percent,
        diet=profile.diet,  # type: ignore[arg-type]
        tastes=list(profile.tastes or []),  # type: ignore[arg-type]
        nutrition_goal=profile.nutrition_goal,  # type: ignore[arg-type]
        calorie_target=profile.calorie_target,
        protein_target=profile.protein_target,
        cooking_setup=profile.cooking_setup,  # type: ignore[arg-type]
        meals_per_day=profile.meals_per_day,
        city_id=profile.city_id,
        city_name=city.name if city else "Delhi",
        allergies=list(profile.allergies or []),
        constraints_text=profile.constraints_text,
        pantry_slugs=list(profile.pantry_slugs or []),
        roommate_count=profile.roommate_count,
        push_reminders_enabled=profile.push_reminders_enabled,
    )


@router.put("/profile", response_model=UserProfileResponse)
async def upsert_profile(
    payload: UserProfileUpsert,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> UserProfileResponse:
    city = await ensure_city_exists(session, payload.city_id)
    profile = UserProfile(
        user_id=user.id,
        duration_type=payload.duration_type,
        budget=payload.budget,
        grocery_split_percent=payload.grocery_split_percent,
        diet=payload.diet,
        tastes=list(payload.tastes),
        nutrition_goal=payload.nutrition_goal,
        calorie_target=payload.calorie_target,
        protein_target=payload.protein_target,
        cooking_setup=payload.cooking_setup,
        meals_per_day=payload.meals_per_day,
        city_id=payload.city_id,
        allergies=list(payload.allergies),
        constraints_text=payload.constraints_text,
        pantry_slugs=list(payload.pantry_slugs),
        roommate_count=payload.roommate_count,
        push_reminders_enabled=payload.push_reminders_enabled,
    )
    await session.merge(profile)
    await session.commit()
    return UserProfileResponse(
        duration_type=payload.duration_type,
        budget=payload.budget,
        grocery_split_percent=payload.grocery_split_percent,
        diet=payload.diet,
        tastes=list(payload.tastes),
        nutrition_goal=payload.nutrition_goal,
        calorie_target=payload.calorie_target,
        protein_target=payload.protein_target,
        cooking_setup=payload.cooking_setup,
        meals_per_day=payload.meals_per_day,
        city_id=payload.city_id,
        city_name=city.name,
        allergies=list(payload.allergies),
        constraints_text=payload.constraints_text,
        pantry_slugs=list(payload.pantry_slugs),
        roommate_count=payload.roommate_count,
        push_reminders_enabled=payload.push_reminders_enabled,
    )
