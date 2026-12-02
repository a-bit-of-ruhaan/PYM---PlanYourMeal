from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from itertools import count

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.dependencies import get_db
from app.db.base import Base
from app.db.seed_data import seed_catalog
from app.main import app
from app.models import AiRequestLog, City, Ingredient, User, UserPriceOverride
from app.schemas.plans import PlanRequest
from app.services.pricing_engine import price_catalog
from app.services.rule_planner import build_rule_plan, eligible_candidates

PASSWORD = "Correct horse battery staple 93!"
CLIENT_IPS = count(10)


@pytest_asyncio.fixture
async def test_session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with factory() as session:
        await seed_catalog(session)
    try:
        yield factory
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def client(test_session_factory) -> AsyncIterator[httpx.AsyncClient]:
    async def override_get_db():
        async with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(
        app=app,
        client=(f"10.0.0.{next(CLIENT_IPS)}", 12345),
    )
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client
    app.dependency_overrides.clear()


async def register(client: httpx.AsyncClient, email: str) -> tuple[str, str]:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 201
    return response.json()["access_token"], response.json()["refresh_token"]


@pytest.mark.asyncio
async def test_auth_refresh_rotates_and_rejects_reuse(client: httpx.AsyncClient) -> None:
    _, refresh_token = await register(client, "first@example.com")

    rotated = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert rotated.status_code == 200
    new_refresh_token = rotated.json()["refresh_token"]
    assert new_refresh_token != refresh_token

    reused = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert reused.status_code == 401


@pytest.mark.asyncio
async def test_price_overrides_are_scoped_to_the_authenticated_user(
    client: httpx.AsyncClient,
) -> None:
    first_access, _ = await register(client, "first@example.com")
    second_access, _ = await register(client, "second@example.com")

    updated = await client.put(
        "/api/v1/prices/overrides/paneer",
        headers={"Authorization": f"Bearer {first_access}"},
        json={"price_per_unit": "0.5500"},
    )
    assert updated.status_code == 200
    assert updated.json()["price_per_unit"] == "0.5500"

    first_overrides = await client.get(
        "/api/v1/prices/overrides",
        headers={"Authorization": f"Bearer {first_access}"},
    )
    second_overrides = await client.get(
        "/api/v1/prices/overrides",
        headers={"Authorization": f"Bearer {second_access}"},
    )
    assert [row["ingredient_slug"] for row in first_overrides.json()] == ["paneer"]
    assert second_overrides.json() == []


@pytest.mark.asyncio
async def test_user_price_override_recalculates_recipe_cost(test_session_factory) -> None:
    async with test_session_factory() as session:
        user = User(email="owner@example.com", password_hash="not-used")
        session.add(user)
        await session.flush()
        city = await session.scalar(select(City).where(City.slug == "delhi"))
        assert city is not None
        before = await price_catalog(session, user.id, city.id)
        before_cost = next(
            item.totals.cost
            for item in before
            if item.recipe.slug == "paneer_bhurji"
        )
        paneer = await session.scalar(
            select(Ingredient).where(Ingredient.slug == "paneer")
        )
        assert paneer is not None
        session.add(
            UserPriceOverride(
                user_id=user.id,
                ingredient_id=paneer.id,
                price_per_unit=Decimal("0.5500"),
            )
        )
        await session.commit()
        after = await price_catalog(session, user.id, city.id)
        after_cost = next(
            item.totals.cost
            for item in after
            if item.recipe.slug == "paneer_bhurji"
        )
        assert after_cost - before_cost == Decimal("13.00")


@pytest.mark.asyncio
async def test_planner_respects_budget_and_allergy_filters(test_session_factory) -> None:
    async with test_session_factory() as session:
        user = User(email="planner@example.com", password_hash="not-used")
        session.add(user)
        await session.flush()
        city = await session.scalar(select(City).where(City.slug == "delhi"))
        assert city is not None
        recipes = await price_catalog(session, user.id, city.id)
        assert any(
            candidate.recipe.slug == "banana_peanut_oats"
            for candidate in recipes
        )
        full_kitchen_request = PlanRequest(
            duration_type="weekly",
            budget=Decimal("2000"),
            diet="veg",
            tastes=[],
            cooking_setup="full_kitchen",
            meals_per_day=3,
            city_id=city.id,
        )
        assert any(
            candidate.recipe.slug == "banana_peanut_oats"
            for candidate in eligible_candidates(recipes, full_kitchen_request)["breakfast"]
        )
        request = PlanRequest(
            duration_type="weekly",
            budget=Decimal("2000"),
            diet="veg",
            tastes=["simple"],
            cooking_setup="full_kitchen",
            meals_per_day=3,
            city_id=city.id,
            allergies=["peanuts"],
        )

        plan = build_rule_plan(recipes, request)

        assert plan.total_cost <= request.budget
        assert len(plan.meals) == 21
        assert all(
            not any(item.ingredient.slug == "peanuts" for item in meal.candidate.ingredients)
            for meal in plan.meals
        )


@pytest.mark.asyncio
async def test_plan_generation_falls_back_on_gemini_timeout(
    test_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import gemini_service

    async def timeout(*args, **kwargs):
        raise TimeoutError("test timeout")

    monkeypatch.setattr(gemini_service, "_request_gemini", timeout)
    async with test_session_factory() as session:
        user = User(email="fallback@example.com", password_hash="not-used")
        session.add(user)
        await session.flush()
        city = await session.scalar(select(City).where(City.slug == "delhi"))
        assert city is not None
        recipes = await price_catalog(session, user.id, city.id)
        request = PlanRequest(
            duration_type="weekly",
            budget=Decimal("2000"),
            diet="veg",
            tastes=[],
            cooking_setup="induction",
            meals_per_day=2,
            city_id=city.id,
        )

        plan = await gemini_service.generate_plan(session, recipes, request)

        assert plan.planner == "rules"
        assert plan.total_cost <= request.budget


@pytest.mark.asyncio
async def test_gemini_recipe_ids_are_checked_against_filtered_pool(
    test_session_factory,
) -> None:
    from app.services.gemini_service import (
        GeminiArrangement,
        SelectedMeal,
        _validate_arrangement,
    )

    async with test_session_factory() as session:
        user = User(email="validation@example.com", password_hash="not-used")
        session.add(user)
        await session.flush()
        city = await session.scalar(select(City).where(City.slug == "delhi"))
        assert city is not None
        recipes = await price_catalog(session, user.id, city.id)
        request = PlanRequest(
            duration_type="weekly",
            budget=Decimal("2000"),
            diet="veg",
            cooking_setup="induction",
            meals_per_day=2,
            city_id=city.id,
        )
        arrangement = GeminiArrangement(
            meals=[
                SelectedMeal(day=day, slot=slot, recipe_id=9999)
                for day in range(1, 8)
                for slot in ("breakfast", "dinner")
            ],
            rationale="A varied and simple plan.",
        )

        with pytest.raises(ValueError, match="filtered candidate pool"):
            _validate_arrangement(
                arrangement,
                eligible_candidates(recipes, request),
                request,
            )


@pytest.mark.asyncio
async def test_plan_api_returns_server_calculated_meals(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import gemini_service

    async def timeout(*args, **kwargs):
        raise TimeoutError("test timeout")

    monkeypatch.setattr(gemini_service, "_request_gemini", timeout)
    access_token, _ = await register(client, "plan@example.com")
    response = await client.post(
        "/api/v1/plans/generate",
        headers={"Authorization": f"Bearer {access_token}"},
        json={
            "duration_type": "weekly",
            "budget": "2000",
            "diet": "veg",
            "tastes": ["simple"],
            "cooking_setup": "induction",
            "meals_per_day": 2,
            "city_id": 1,
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["planner"] == "rules"
    assert len(result["meals"]) == 14
    assert Decimal(result["total_cost"]) <= Decimal("2000")
    assert all("cost" in meal and "protein" in meal for meal in result["meals"])


@pytest.mark.asyncio
async def test_budget_expenses_are_user_scoped(client: httpx.AsyncClient) -> None:
    first_token, _ = await register(client, "budget-one@example.com")
    second_token, _ = await register(client, "budget-two@example.com")
    create = await client.post(
        "/api/v1/budget/expenses",
        headers={"Authorization": f"Bearer {first_token}"},
        json={"amount": "45.50", "category": "chai", "note": "Evening tea"},
    )
    assert create.status_code == 201

    first_items = await client.get(
        "/api/v1/budget/expenses",
        headers={"Authorization": f"Bearer {first_token}"},
    )
    second_items = await client.get(
        "/api/v1/budget/expenses",
        headers={"Authorization": f"Bearer {second_token}"},
    )
    assert len(first_items.json()) == 1
    assert second_items.json() == []


@pytest.mark.asyncio
async def test_expense_delete_is_scoped_to_the_authenticated_user(
    client: httpx.AsyncClient,
) -> None:
    first_token, _ = await register(client, "delete-one@example.com")
    second_token, _ = await register(client, "delete-two@example.com")
    created = await client.post(
        "/api/v1/budget/expenses",
        headers={"Authorization": f"Bearer {first_token}"},
        json={"amount": "20.00", "category": "chai", "note": "Tea"},
    )
    expense_id = created.json()["id"]

    forbidden = await client.delete(
        f"/api/v1/budget/expenses/{expense_id}",
        headers={"Authorization": f"Bearer {second_token}"},
    )
    assert forbidden.status_code == 404

    deleted = await client.delete(
        f"/api/v1/budget/expenses/{expense_id}",
        headers={"Authorization": f"Bearer {first_token}"},
    )
    assert deleted.status_code == 204


@pytest.mark.asyncio
async def test_daily_ai_quota_is_enforced(client, test_session_factory) -> None:
    access_token, _ = await register(client, "quota@example.com")
    async with test_session_factory() as session:
        user = await session.scalar(select(User).where(User.email == "quota@example.com"))
        assert user is not None
        session.add_all(
            AiRequestLog(
                user_id=user.id,
                route="/plans/generate",
                created_at=datetime.now(timezone.utc) - timedelta(minutes=2),
            )
            for _ in range(30)
        )
        await session.commit()

    response = await client.post(
        "/api/v1/plans/generate",
        headers={"Authorization": f"Bearer {access_token}"},
        json={
            "duration_type": "weekly",
            "budget": "2000",
            "diet": "veg",
            "cooking_setup": "induction",
            "meals_per_day": 2,
            "city_id": 1,
        },
    )
    assert response.status_code == 429
    assert "Daily" in response.json()["detail"]
