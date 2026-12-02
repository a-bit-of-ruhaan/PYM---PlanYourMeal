from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    City,
    CityIngredientPrice,
    Ingredient,
    Recipe,
    RecipeIngredient,
    UserPriceOverride,
)
from app.services.catalog_math import RecipeTotals, calculate_recipe_totals

SETUP_CAPABILITIES = {
    "kettle_only": {"kettle_only"},
    "mess_hybrid": {"kettle_only"},
    "induction": {"kettle_only", "induction"},
    "full_kitchen": {"kettle_only", "induction", "full_kitchen"},
}

ALLERGY_ALIAS_SLUGS: dict[str, set[str]] = {
    "dairy": {"milk", "curd", "paneer", "butter", "ghee"},
    "milk": {"milk", "curd", "paneer", "butter", "ghee"},
    "lactose": {"milk", "curd", "paneer", "butter", "ghee"},
    "peanut": {"peanuts", "peanut_butter"},
    "peanuts": {"peanuts", "peanut_butter"},
    "nut": {"peanuts", "peanut_butter"},
    "nuts": {"peanuts", "peanut_butter"},
    "egg": {"egg"},
    "eggs": {"egg"},
    "gluten": {"atta", "bread", "suji", "noodles"},
    "wheat": {"atta", "bread", "suji", "noodles"},
    "soy": {"soya_chunks"},
    "soya": {"soya_chunks"},
}


@dataclass(frozen=True)
class PricedIngredient:
    ingredient: Ingredient
    quantity: Decimal
    unit_price: Decimal
    line_cost: Decimal


@dataclass(frozen=True)
class PricedRecipe:
    recipe: Recipe
    ingredients: tuple[PricedIngredient, ...]
    totals: RecipeTotals


async def price_catalog(
    session: AsyncSession,
    user_id: int,
    city_id: int,
) -> list[PricedRecipe]:
    city = await session.get(City, city_id)
    if city is None:
        raise ValueError("Selected city does not exist.")

    city_prices = {
        ingredient_id: price
        for ingredient_id, price in (
            await session.execute(
                select(
                    CityIngredientPrice.ingredient_id,
                    CityIngredientPrice.price_per_unit,
                ).where(CityIngredientPrice.city_id == city_id)
            )
        ).all()
    }
    user_prices = {
        ingredient_id: price
        for ingredient_id, price in (
            await session.execute(
                select(
                    UserPriceOverride.ingredient_id,
                    UserPriceOverride.price_per_unit,
                ).where(UserPriceOverride.user_id == user_id)
            )
        ).all()
    }

    recipes = (
        await session.scalars(
            select(Recipe)
            .where(Recipe.is_active.is_(True))
            .options(
                selectinload(Recipe.recipe_ingredients).selectinload(
                    RecipeIngredient.ingredient
                )
            )
            .order_by(Recipe.id)
        )
    ).all()

    priced_recipes: list[PricedRecipe] = []
    for recipe in recipes:
        ingredients: list[PricedIngredient] = []
        components: list[tuple[Decimal, Decimal, Decimal, Decimal]] = []
        for recipe_ingredient in recipe.recipe_ingredients:
            ingredient = recipe_ingredient.ingredient
            price = user_prices.get(
                ingredient.id,
                city_prices.get(ingredient.id, ingredient.base_price_per_unit),
            )
            quantity = recipe_ingredient.quantity
            ingredients.append(
                PricedIngredient(
                    ingredient=ingredient,
                    quantity=quantity,
                    unit_price=price,
                    line_cost=quantity * price,
                )
            )
            components.append(
                (
                    quantity,
                    price,
                    ingredient.calories_per_unit,
                    ingredient.protein_per_unit,
                )
            )
        totals = calculate_recipe_totals(components)
        priced_recipes.append(
            PricedRecipe(
                recipe=recipe,
                ingredients=tuple(ingredients),
                totals=totals,
            )
        )
    return priced_recipes


def has_excluded_ingredient(
    candidate: PricedRecipe,
    excluded_slugs: set[str],
) -> bool:
    expanded_slugs: set[str] = set()
    for term in excluded_slugs:
        normalized = term.strip().lower()
        if not normalized:
            continue
        expanded_slugs.add(normalized)
        expanded_slugs.update(ALLERGY_ALIAS_SLUGS.get(normalized, ()))

    for item in candidate.ingredients:
        ingredient = item.ingredient
        slug = ingredient.slug.lower()
        name = ingredient.name.lower()
        if any(
            excluded == slug
            or excluded in slug
            or excluded in name
            for excluded in expanded_slugs
        ):
            return True
    return False


def supports_cooking_setup(
    recipe_setups: list[str],
    selected_setup: str,
) -> bool:
    return bool(set(recipe_setups).intersection(SETUP_CAPABILITIES[selected_setup]))
