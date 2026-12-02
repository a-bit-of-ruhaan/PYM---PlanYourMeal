from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.seed_data import CITIES, INGREDIENTS, RECIPES, seed_catalog
from app.db.base import Base
from app.models import City, CityIngredientPrice, Ingredient, Recipe, RecipeIngredient
from app.services.catalog_math import calculate_recipe_totals


def test_seed_catalog_has_complete_references_and_city_coverage() -> None:
    ingredient_slugs = {row[0] for row in INGREDIENTS}
    recipe_slugs = [row[0] for row in RECIPES]

    assert len(INGREDIENTS) == 50
    assert len(RECIPES) == 30
    assert len(CITIES) == 10
    assert len(recipe_slugs) == len(set(recipe_slugs))
    assert len(ingredient_slugs) == len(INGREDIENTS)
    assert all(
        ingredient_slug in ingredient_slugs
        for recipe in RECIPES
        for ingredient_slug, _ in recipe[7]
    )


@pytest.mark.parametrize("recipe", RECIPES, ids=[row[0] for row in RECIPES])
def test_seeded_recipe_cost_and_macros_are_deterministic(recipe: tuple) -> None:
    ingredient_values = {
        row[0]: (Decimal(row[4]), Decimal(row[5]), Decimal(row[6]))
        for row in INGREDIENTS
    }
    components = (
        (
            Decimal(str(quantity)),
            *ingredient_values[slug],
        )
        for slug, quantity in recipe[7]
    )

    totals = calculate_recipe_totals(components)

    assert totals.cost > 0
    assert totals.calories > 0
    assert totals.protein >= 0


def test_recipe_math_rejects_empty_or_invalid_components() -> None:
    with pytest.raises(ValueError, match="at least one ingredient"):
        calculate_recipe_totals([])
    with pytest.raises(ValueError, match="must be positive"):
        calculate_recipe_totals([(Decimal("0"), Decimal("1"), Decimal("1"), Decimal("1"))])


def test_banana_oats_totals_match_seeded_unit_values() -> None:
    recipe = next(row for row in RECIPES if row[0] == "banana_peanut_oats")
    ingredient_values = {
        row[0]: (Decimal(row[4]), Decimal(row[5]), Decimal(row[6]))
        for row in INGREDIENTS
    }
    totals = calculate_recipe_totals(
        (Decimal(str(quantity)), *ingredient_values[slug])
        for slug, quantity in recipe[7]
    )

    assert totals.cost == Decimal("29.25")
    assert totals.calories == Decimal("481.0")
    assert totals.protein == Decimal("18.4")


@pytest.mark.asyncio
async def test_seed_catalog_is_idempotent() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            await seed_catalog(session)
            await seed_catalog(session)
            counts = (
                await session.execute(
                    select(
                        select(func.count()).select_from(Ingredient).scalar_subquery(),
                        select(func.count()).select_from(Recipe).scalar_subquery(),
                        select(func.count()).select_from(RecipeIngredient).scalar_subquery(),
                        select(func.count()).select_from(City).scalar_subquery(),
                        select(func.count()).select_from(CityIngredientPrice).scalar_subquery(),
                    )
                )
            ).one()

        assert counts == (50, 30, sum(len(row[7]) for row in RECIPES), 10, 500)
    finally:
        await engine.dispose()
