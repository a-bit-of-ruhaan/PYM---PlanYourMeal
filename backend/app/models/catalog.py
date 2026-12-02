from decimal import Decimal
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    DateTime,
    UniqueConstraint,
    false,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Ingredient(Base):
    __tablename__ = "ingredients"
    __table_args__ = (
        CheckConstraint("base_price_per_unit >= 0", name="ck_ingredient_price_nonnegative"),
        CheckConstraint("calories_per_unit >= 0", name="ck_ingredient_calories_nonnegative"),
        CheckConstraint("protein_per_unit >= 0", name="ck_ingredient_protein_nonnegative"),
        Index("ix_ingredients_category", "category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    unit: Mapped[str] = mapped_column(String(8), nullable=False)
    base_price_per_unit: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    calories_per_unit: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    protein_per_unit: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        default=True, server_default=true(), nullable=False
    )

    recipe_ingredients: Mapped[list["RecipeIngredient"]] = relationship(
        back_populates="ingredient"
    )
    city_prices: Mapped[list["CityIngredientPrice"]] = relationship(
        back_populates="ingredient"
    )


class Recipe(Base):
    __tablename__ = "recipes"
    __table_args__ = (
        CheckConstraint(
            "diet_type IN ('veg', 'eggetarian', 'non_veg')",
            name="ck_recipe_diet_type",
        ),
        CheckConstraint(
            "meal_slot IN ('breakfast', 'lunch', 'dinner', 'snack')",
            name="ck_recipe_meal_slot",
        ),
        CheckConstraint("prep_minutes > 0", name="ck_recipe_prep_positive"),
        Index("ix_recipes_diet_slot", "diet_type", "meal_slot"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    diet_type: Mapped[str] = mapped_column(String(16), nullable=False)
    cooking_setups: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    taste_tags: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    meal_slot: Mapped[str] = mapped_column(String(16), nullable=False)
    prep_minutes: Mapped[int] = mapped_column(nullable=False)
    utensils: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    steps: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        default=True, server_default=true(), nullable=False
    )

    recipe_ingredients: Mapped[list["RecipeIngredient"]] = relationship(
        back_populates="recipe", cascade="all, delete-orphan"
    )


class RecipeIngredient(Base):
    __tablename__ = "recipe_ingredients"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_recipe_ingredient_quantity_positive"),
    )

    recipe_id: Mapped[int] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"), primary_key=True
    )
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="RESTRICT"), primary_key=True
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)

    recipe: Mapped[Recipe] = relationship(back_populates="recipe_ingredients")
    ingredient: Mapped[Ingredient] = relationship(back_populates="recipe_ingredients")


class City(Base):
    __tablename__ = "cities"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    price_multiplier: Mapped[Decimal] = mapped_column(
        Numeric(5, 3),
        nullable=False,
        default=Decimal("1.000"),
        server_default="1.000",
    )

    ingredient_prices: Mapped[list["CityIngredientPrice"]] = relationship(
        back_populates="city", cascade="all, delete-orphan"
    )


class CityIngredientPrice(Base):
    __tablename__ = "city_ingredient_prices"
    __table_args__ = (
        CheckConstraint("price_per_unit >= 0", name="ck_city_price_nonnegative"),
    )

    city_id: Mapped[int] = mapped_column(
        ForeignKey("cities.id", ondelete="CASCADE"), primary_key=True
    )
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True
    )
    price_per_unit: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)

    city: Mapped[City] = relationship(back_populates="ingredient_prices")
    ingredient: Mapped[Ingredient] = relationship(back_populates="city_prices")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    refresh_token_hash: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    price_overrides: Mapped[list["UserPriceOverride"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    profile: Mapped["UserProfile | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )
    meal_plans: Mapped[list["UserMealPlan"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserPriceOverride(Base):
    __tablename__ = "user_price_overrides"
    __table_args__ = (
        CheckConstraint("price_per_unit >= 0", name="ck_user_price_nonnegative"),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True
    )
    price_per_unit: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="price_overrides")
    ingredient: Mapped[Ingredient] = relationship()


class AiMenuCache(Base):
    __tablename__ = "ai_menu_cache"

    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    response_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class AiRequestLog(Base):
    __tablename__ = "ai_request_logs"
    __table_args__ = (Index("ix_ai_request_user_created", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    route: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class BudgetExpense(Base):
    __tablename__ = "budget_expenses"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_budget_expense_amount_positive"),
        Index("ix_budget_expenses_user_spent", "user_id", "spent_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    note: Mapped[str] = mapped_column(String(240), nullable=False, default="")
    spent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class UserProfile(Base):
    __tablename__ = "user_profiles"
    __table_args__ = (
        CheckConstraint("budget > 0", name="ck_user_profile_budget_positive"),
        CheckConstraint(
            "grocery_split_percent >= 10 AND grocery_split_percent <= 100",
            name="ck_user_profile_grocery_split_range",
        ),
        CheckConstraint(
            "diet IN ('veg', 'eggetarian', 'non_veg')",
            name="ck_user_profile_diet",
        ),
        CheckConstraint(
            "cooking_setup IN ('kettle_only', 'induction', 'full_kitchen', 'mess_hybrid')",
            name="ck_user_profile_setup",
        ),
        CheckConstraint(
            "meals_per_day >= 2 AND meals_per_day <= 4",
            name="ck_user_profile_meals_range",
        ),
        CheckConstraint(
            "roommate_count >= 1 AND roommate_count <= 12",
            name="ck_user_profile_roommate_range",
        ),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    duration_type: Mapped[str] = mapped_column(String(16), nullable=False, default="weekly")
    budget: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("2000.00")
    )
    grocery_split_percent: Mapped[int] = mapped_column(
        Integer, nullable=False, default=85, server_default="85"
    )
    diet: Mapped[str] = mapped_column(String(16), nullable=False, default="veg")
    tastes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    nutrition_goal: Mapped[str] = mapped_column(String(16), nullable=False, default="none")
    calorie_target: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2000, server_default="2000"
    )
    protein_target: Mapped[int] = mapped_column(
        Integer, nullable=False, default=70, server_default="70"
    )
    cooking_setup: Mapped[str] = mapped_column(
        String(24), nullable=False, default="induction"
    )
    meals_per_day: Mapped[int] = mapped_column(
        Integer, nullable=False, default=3, server_default="3"
    )
    city_id: Mapped[int] = mapped_column(
        ForeignKey("cities.id", ondelete="RESTRICT"), nullable=False, default=1
    )
    allergies: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    constraints_text: Mapped[str] = mapped_column(
        String(500), nullable=False, default=""
    )
    # v2 architecture hooks (pantry mode, roommate split, push reminders)
    pantry_slugs: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    roommate_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    push_reminders_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="profile")
    city: Mapped[City] = relationship()


class UserMealPlan(Base):
    __tablename__ = "user_meal_plans"
    __table_args__ = (
        Index("ix_user_meal_plans_user_active", "user_id", "is_active"),
        CheckConstraint("budget > 0", name="ck_user_meal_plan_budget_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    duration_type: Mapped[str] = mapped_column(String(16), nullable=False)
    budget: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    grocery_split_percent: Mapped[int] = mapped_column(
        Integer, nullable=False, default=85, server_default="85"
    )
    city_id: Mapped[int] = mapped_column(
        ForeignKey("cities.id", ondelete="RESTRICT"), nullable=False
    )
    diet: Mapped[str] = mapped_column(String(16), nullable=False)
    cooking_setup: Mapped[str] = mapped_column(String(24), nullable=False)
    meals_per_day: Mapped[int] = mapped_column(Integer, nullable=False)
    tastes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    allergies: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    rationale: Mapped[str] = mapped_column(String(600), nullable=False, default="")
    planner: Mapped[str] = mapped_column(String(16), nullable=False, default="rules")
    checked_ingredients: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="meal_plans")
    items: Mapped[list["UserMealPlanItem"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )


class UserMealPlanItem(Base):
    __tablename__ = "user_meal_plan_items"
    __table_args__ = (
        UniqueConstraint("plan_id", "day", "slot", name="uq_plan_day_slot"),
        CheckConstraint("day >= 1 AND day <= 31", name="ck_plan_item_day_range"),
        CheckConstraint(
            "slot IN ('breakfast', 'lunch', 'dinner', 'snack')",
            name="ck_plan_item_slot",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(
        ForeignKey("user_meal_plans.id", ondelete="CASCADE"), nullable=False
    )
    day: Mapped[int] = mapped_column(Integer, nullable=False)
    slot: Mapped[str] = mapped_column(String(16), nullable=False)
    recipe_id: Mapped[int] = mapped_column(
        ForeignKey("recipes.id", ondelete="RESTRICT"), nullable=False
    )
    previous_recipe_cost: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    is_completed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )

    plan: Mapped[UserMealPlan] = relationship(back_populates="items")
    recipe: Mapped[Recipe] = relationship()


class CommunityPriceSubmission(Base):
    """v2 architecture hook for crowdsourced local mandi/kirana price reports."""

    __tablename__ = "community_price_submissions"
    __table_args__ = (
        CheckConstraint(
            "reported_price_per_unit >= 0",
            name="ck_community_price_nonnegative",
        ),
        Index(
            "ix_community_price_city_ing",
            "city_id",
            "ingredient_id",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    city_id: Mapped[int] = mapped_column(
        ForeignKey("cities.id", ondelete="CASCADE"), nullable=False
    )
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False
    )
    reported_price_per_unit: Mapped[Decimal] = mapped_column(
        Numeric(10, 4), nullable=False
    )
    market_type: Mapped[str] = mapped_column(
        String(24), nullable=False, default="sabzi_mandi"
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="pending"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
