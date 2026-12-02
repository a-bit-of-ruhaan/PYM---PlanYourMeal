from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db
from app.models import City
from app.schemas.plans import CityResponse

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("/cities", response_model=list[CityResponse])
async def list_cities(
    session: AsyncSession = Depends(get_db),
) -> list[CityResponse]:
    cities = (await session.scalars(select(City).order_by(City.id))).all()
    return [
        CityResponse(
            id=city.id,
            slug=city.slug,
            name=city.name,
            price_multiplier=city.price_multiplier,
        )
        for city in cities
    ]
