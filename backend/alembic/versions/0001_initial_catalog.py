"""Create the initial recipe and local-price catalog."""
import sqlalchemy as sa
from alembic import op

revision = "0001_initial_catalog"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ingredients",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(length=80), nullable=False, unique=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("unit", sa.String(length=8), nullable=False),
        sa.Column("base_price_per_unit", sa.Numeric(10, 4), nullable=False),
        sa.Column("calories_per_unit", sa.Numeric(10, 4), nullable=False),
        sa.Column("protein_per_unit", sa.Numeric(10, 4), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint(
            "base_price_per_unit >= 0", name="ck_ingredient_price_nonnegative"
        ),
        sa.CheckConstraint(
            "calories_per_unit >= 0", name="ck_ingredient_calories_nonnegative"
        ),
        sa.CheckConstraint(
            "protein_per_unit >= 0", name="ck_ingredient_protein_nonnegative"
        ),
    )
    op.create_index("ix_ingredients_category", "ingredients", ["category"])

    op.create_table(
        "recipes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(length=100), nullable=False, unique=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("diet_type", sa.String(length=16), nullable=False),
        sa.Column("cooking_setups", sa.JSON(), nullable=False),
        sa.Column("taste_tags", sa.JSON(), nullable=False),
        sa.Column("meal_slot", sa.String(length=16), nullable=False),
        sa.Column("prep_minutes", sa.Integer(), nullable=False),
        sa.Column("utensils", sa.JSON(), nullable=False),
        sa.Column("steps", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint(
            "diet_type IN ('veg', 'eggetarian', 'non_veg')",
            name="ck_recipe_diet_type",
        ),
        sa.CheckConstraint(
            "meal_slot IN ('breakfast', 'lunch', 'dinner', 'snack')",
            name="ck_recipe_meal_slot",
        ),
        sa.CheckConstraint("prep_minutes > 0", name="ck_recipe_prep_positive"),
    )
    op.create_index("ix_recipes_diet_slot", "recipes", ["diet_type", "meal_slot"])

    op.create_table(
        "cities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(length=80), nullable=False, unique=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column(
            "price_multiplier",
            sa.Numeric(5, 3),
            nullable=False,
            server_default="1.000",
        ),
    )

    op.create_table(
        "recipe_ingredients",
        sa.Column("recipe_id", sa.Integer(), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Numeric(10, 3), nullable=False),
        sa.CheckConstraint(
            "quantity > 0", name="ck_recipe_ingredient_quantity_positive"
        ),
        sa.ForeignKeyConstraint(
            ["recipe_id"], ["recipes.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["ingredient_id"], ["ingredients.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("recipe_id", "ingredient_id"),
    )

    op.create_table(
        "city_ingredient_prices",
        sa.Column("city_id", sa.Integer(), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), nullable=False),
        sa.Column("price_per_unit", sa.Numeric(10, 4), nullable=False),
        sa.CheckConstraint(
            "price_per_unit >= 0", name="ck_city_price_nonnegative"
        ),
        sa.ForeignKeyConstraint(["city_id"], ["cities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["ingredient_id"], ["ingredients.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("city_id", "ingredient_id"),
    )


def downgrade() -> None:
    op.drop_table("city_ingredient_prices")
    op.drop_table("recipe_ingredients")
    op.drop_table("cities")
    op.drop_index("ix_recipes_diet_slot", table_name="recipes")
    op.drop_table("recipes")
    op.drop_index("ix_ingredients_category", table_name="ingredients")
    op.drop_table("ingredients")
