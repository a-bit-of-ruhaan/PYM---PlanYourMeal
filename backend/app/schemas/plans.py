from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

DurationType = Literal["weekly", "monthly"]
DietType = Literal["veg", "eggetarian", "non_veg"]
CookingSetup = Literal["kettle_only", "induction", "full_kitchen", "mess_hybrid"]
MealSlot = Literal["breakfast", "lunch", "dinner", "snack"]
Taste = Literal["spicy", "sweet", "simple"]
NutritionGoal = Literal["protein", "calories", "none"]
SwapMode = Literal["smart", "cheapest", "protein", "variety"]
RecipeAssistMode = Literal["simplify", "substitute", "protein_boost"]


def _normalize_allergies(values: list[str]) -> list[str]:
    cleaned: list[str] = []
    for value in values:
        normalized = "".join(
            char for char in value.strip().lower()
            if char.isalnum() or char in "_-"
        )
        if normalized:
            cleaned.append(normalized[:80])
    return sorted(set(cleaned))


def _sanitize_text(value: str, limit: int = 500) -> str:
    return "".join(char for char in value if char.isprintable())[:limit].strip()


class PlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    duration_type: DurationType
    budget: Decimal = Field(gt=0, le=Decimal("100000"), max_digits=9, decimal_places=2)
    grocery_split_percent: int = Field(default=85, ge=10, le=100)
    diet: DietType
    tastes: list[Taste] = Field(default_factory=list, max_length=3)
    nutrition_goal: NutritionGoal = "none"
    cooking_setup: CookingSetup
    meals_per_day: int = Field(ge=2, le=4)
    city_id: int = Field(gt=0)
    allergies: list[str] = Field(default_factory=list, max_length=30)
    constraints_text: str = Field(default="", max_length=500)

    @field_validator("allergies")
    @classmethod
    def normalize_allergies(cls, values: list[str]) -> list[str]:
        return _normalize_allergies(values)

    @field_validator("constraints_text")
    @classmethod
    def sanitize_constraints(cls, value: str) -> str:
        return _sanitize_text(value, 500)


class MealResponse(BaseModel):
    day: int
    slot: MealSlot
    recipe_id: int
    recipe_slug: str
    name: str
    diet_type: DietType = "veg"
    cooking_setups: list[str] = Field(default_factory=list)
    cost: Decimal
    previous_cost: Decimal | None = None
    calories: Decimal
    protein: Decimal
    prep_minutes: int
    utensils: list[str]
    steps: list[str]
    is_completed: bool = False


class PlanResponse(BaseModel):
    plan_id: int | None = None
    duration_type: DurationType
    budget: Decimal
    grocery_split_percent: int = 85
    daily_calorie_target: int = 2000
    daily_protein_target: int = 70
    total_cost: Decimal
    total_calories: Decimal
    total_protein: Decimal
    meals: list[MealResponse]
    checked_ingredients: list[str] = Field(default_factory=list)
    rationale: str
    planner: Literal["rules", "gemini"]


class PlanSwapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day: int = Field(ge=1, le=31)
    slot: MealSlot
    mode: SwapMode = "smart"
    target_recipe_id: int | None = Field(default=None, gt=0)


class PlanSwapResponse(BaseModel):
    meal: MealResponse
    previous_cost: Decimal
    total_cost: Decimal
    total_calories: Decimal
    total_protein: Decimal


class MealToggleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day: int = Field(ge=1, le=31)
    slot: MealSlot
    is_completed: bool


class MealToggleResponse(BaseModel):
    day: int
    slot: MealSlot
    is_completed: bool


class ShoppingCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    checked: bool


class ShoppingChecksResponse(BaseModel):
    checked_ingredients: list[str]


class CityResponse(BaseModel):
    id: int
    slug: str
    name: str
    price_multiplier: Decimal


class UserProfileUpsert(BaseModel):
    model_config = ConfigDict(extra="forbid")

    duration_type: DurationType
    budget: Decimal = Field(gt=0, le=Decimal("100000"), max_digits=9, decimal_places=2)
    grocery_split_percent: int = Field(default=85, ge=10, le=100)
    diet: DietType
    tastes: list[Taste] = Field(default_factory=list, max_length=3)
    nutrition_goal: NutritionGoal = "none"
    calorie_target: int = Field(default=2000, ge=1000, le=5000)
    protein_target: int = Field(default=70, ge=20, le=300)
    cooking_setup: CookingSetup
    meals_per_day: int = Field(ge=2, le=4)
    city_id: int = Field(gt=0)
    allergies: list[str] = Field(default_factory=list, max_length=30)
    constraints_text: str = Field(default="", max_length=500)
    pantry_slugs: list[str] = Field(default_factory=list, max_length=30)
    roommate_count: int = Field(default=1, ge=1, le=12)
    push_reminders_enabled: bool = False

    @field_validator("allergies", "pantry_slugs")
    @classmethod
    def normalize_slug_lists(cls, values: list[str]) -> list[str]:
        return _normalize_allergies(values)

    @field_validator("constraints_text")
    @classmethod
    def sanitize_constraints(cls, value: str) -> str:
        return _sanitize_text(value, 500)


class UserProfileResponse(BaseModel):
    duration_type: DurationType
    budget: Decimal
    grocery_split_percent: int
    diet: DietType
    tastes: list[Taste]
    nutrition_goal: NutritionGoal
    calorie_target: int
    protein_target: int
    cooking_setup: CookingSetup
    meals_per_day: int
    city_id: int
    city_name: str
    allergies: list[str]
    constraints_text: str
    pantry_slugs: list[str]
    roommate_count: int
    push_reminders_enabled: bool


class IngredientResponse(BaseModel):
    slug: str
    name: str
    category: str = "grains"
    unit: str
    quantity: Decimal
    unit_price: Decimal
    line_cost: Decimal


class RecipeResponse(BaseModel):
    id: int
    slug: str
    name: str
    diet_type: DietType
    meal_slot: MealSlot
    cooking_setups: list[str]
    taste_tags: list[str]
    prep_minutes: int
    utensils: list[str] = Field(default_factory=list)
    cost: Decimal
    calories: Decimal
    protein: Decimal
    ingredients: list[IngredientResponse]
    steps: list[str]


class PriceOverrideRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    price_per_unit: Decimal = Field(
        ge=0, le=Decimal("100000"), max_digits=10, decimal_places=4
    )


class PriceOverrideResponse(BaseModel):
    ingredient_slug: str
    price_per_unit: Decimal
    unit: str


class ChefRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=500)
    diet: DietType
    cooking_setup: CookingSetup
    city_id: int = Field(gt=0)
    allergies: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("question")
    @classmethod
    def sanitize_question(cls, value: str) -> str:
        cleaned = _sanitize_text(value, 500)
        if not cleaned:
            raise ValueError("Question must contain printable text.")
        return cleaned

    @field_validator("allergies")
    @classmethod
    def normalize_allergies(cls, values: list[str]) -> list[str]:
        return _normalize_allergies(values)


class ChefSuggestion(BaseModel):
    recipe_id: int
    slug: str
    name: str
    cost: Decimal
    calories: Decimal
    protein: Decimal


class ChefResponse(BaseModel):
    tip: str
    suggestions: list[ChefSuggestion]


class RecipeAssistRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipe_slug: str = Field(min_length=1, max_length=100)
    mode: RecipeAssistMode = "simplify"
    diet: DietType
    cooking_setup: CookingSetup
    city_id: int = Field(gt=0)
    allergies: list[str] = Field(default_factory=list, max_length=30)
    note: str = Field(default="", max_length=250)

    @field_validator("allergies")
    @classmethod
    def normalize_allergies(cls, values: list[str]) -> list[str]:
        return _normalize_allergies(values)

    @field_validator("note")
    @classmethod
    def sanitize_note(cls, value: str) -> str:
        return _sanitize_text(value, 250)


class RecipeAssistResponse(BaseModel):
    guidance: str
    tips: list[str]
    alternatives: list[ChefSuggestion]


class ExpenseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Decimal = Field(gt=0, le=Decimal("100000"), max_digits=10, decimal_places=2)
    category: Literal["groceries", "chai", "canteen", "eating_out", "other"]
    note: str = Field(default="", max_length=240)

    @field_validator("note")
    @classmethod
    def sanitize_note(cls, value: str) -> str:
        return _sanitize_text(value, 240)


class ExpenseResponse(BaseModel):
    id: int
    amount: Decimal
    category: str
    note: str
    spent_at: datetime


class DailySpendPoint(BaseModel):
    date: str
    label: str
    total: Decimal


class BudgetSummaryResponse(BaseModel):
    planned_total: Decimal
    budget_ceiling: Decimal
    actual_total: Decimal
    by_category: dict[str, Decimal]
    daily_series: list[DailySpendPoint]
