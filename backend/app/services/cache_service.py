import hashlib
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AiMenuCache
from app.schemas.plans import PlanRequest

CACHE_TTL = timedelta(hours=6)


def plan_cache_key(request: PlanRequest) -> str:
    normalized = {
        "duration_type": request.duration_type,
        "budget_bucket_100": int(request.budget // Decimal("100")),
        "diet": request.diet,
        "nutrition_goal": request.nutrition_goal,
        "sorted_tastes": sorted(request.tastes),
        "cooking_setup": request.cooking_setup,
        "meals_per_day": request.meals_per_day,
        "city_id": request.city_id,
        "sorted_allergies": sorted(request.allergies),
        "constraints": request.constraints_text.casefold().strip(),
    }
    payload = json.dumps(normalized, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def get_cached_arrangement(
    session: AsyncSession,
    cache_key: str,
) -> dict[str, object] | None:
    entry = await session.scalar(
        select(AiMenuCache).where(
            AiMenuCache.cache_key == cache_key,
            AiMenuCache.expires_at > datetime.now(timezone.utc),
        )
    )
    return entry.response_json if entry is not None else None


async def store_arrangement(
    session: AsyncSession,
    cache_key: str,
    arrangement: dict[str, object],
) -> None:
    await session.merge(
        AiMenuCache(
            cache_key=cache_key,
            response_json=arrangement,
            expires_at=datetime.now(timezone.utc) + CACHE_TTL,
        )
    )
    await session.commit()
