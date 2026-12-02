"""Add durable user profiles, meal plans, shopping checks, and v2 schema hooks."""
import sqlalchemy as sa
from alembic import op

revision = "0003_durable_plans_and_v2_hooks"
down_revision = "0002_phase_two_services"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_profiles",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("duration_type", sa.String(length=16), nullable=False),
        sa.Column("budget", sa.Numeric(10, 2), nullable=False),
        sa.Column(
            "grocery_split_percent",
            sa.Integer(),
            nullable=False,
            server_default="85",
        ),
        sa.Column("diet", sa.String(length=16), nullable=False),
        sa.Column("tastes", sa.JSON(), nullable=False),
        sa.Column("nutrition_goal", sa.String(length=16), nullable=False),
        sa.Column(
            "calorie_target", sa.Integer(), nullable=False, server_default="2000"
        ),
        sa.Column(
            "protein_target", sa.Integer(), nullable=False, server_default="70"
        ),
        sa.Column("cooking_setup", sa.String(length=24), nullable=False),
        sa.Column("meals_per_day", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("city_id", sa.Integer(), nullable=False),
        sa.Column("allergies", sa.JSON(), nullable=False),
        sa.Column("constraints_text", sa.String(length=500), nullable=False),
        sa.Column("pantry_slugs", sa.JSON(), nullable=False),
        sa.Column("roommate_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "push_reminders_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("budget > 0", name="ck_user_profile_budget_positive"),
        sa.CheckConstraint(
            "grocery_split_percent >= 10 AND grocery_split_percent <= 100",
            name="ck_user_profile_grocery_split_range",
        ),
        sa.CheckConstraint(
            "diet IN ('veg', 'eggetarian', 'non_veg')",
            name="ck_user_profile_diet",
        ),
        sa.CheckConstraint(
            "cooking_setup IN ('kettle_only', 'induction', 'full_kitchen', 'mess_hybrid')",
            name="ck_user_profile_setup",
        ),
        sa.CheckConstraint(
            "meals_per_day >= 2 AND meals_per_day <= 4",
            name="ck_user_profile_meals_range",
        ),
        sa.CheckConstraint(
            "roommate_count >= 1 AND roommate_count <= 12",
            name="ck_user_profile_roommate_range",
        ),
        sa.ForeignKeyConstraint(["city_id"], ["cities.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
    )

    op.create_table(
        "user_meal_plans",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("duration_type", sa.String(length=16), nullable=False),
        sa.Column("budget", sa.Numeric(10, 2), nullable=False),
        sa.Column(
            "grocery_split_percent",
            sa.Integer(),
            nullable=False,
            server_default="85",
        ),
        sa.Column("city_id", sa.Integer(), nullable=False),
        sa.Column("diet", sa.String(length=16), nullable=False),
        sa.Column("cooking_setup", sa.String(length=24), nullable=False),
        sa.Column("meals_per_day", sa.Integer(), nullable=False),
        sa.Column("tastes", sa.JSON(), nullable=False),
        sa.Column("allergies", sa.JSON(), nullable=False),
        sa.Column("rationale", sa.String(length=600), nullable=False),
        sa.Column("planner", sa.String(length=16), nullable=False),
        sa.Column("checked_ingredients", sa.JSON(), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("budget > 0", name="ck_user_meal_plan_budget_positive"),
        sa.ForeignKeyConstraint(["city_id"], ["cities.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_user_meal_plans_user_active",
        "user_meal_plans",
        ["user_id", "is_active"],
    )

    op.create_table(
        "user_meal_plan_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("day", sa.Integer(), nullable=False),
        sa.Column("slot", sa.String(length=16), nullable=False),
        sa.Column("recipe_id", sa.Integer(), nullable=False),
        sa.Column("previous_recipe_cost", sa.Numeric(10, 2), nullable=True),
        sa.Column(
            "is_completed", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.CheckConstraint("day >= 1 AND day <= 31", name="ck_plan_item_day_range"),
        sa.CheckConstraint(
            "slot IN ('breakfast', 'lunch', 'dinner', 'snack')",
            name="ck_plan_item_slot",
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["user_meal_plans.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["recipe_id"], ["recipes.id"], ondelete="RESTRICT"
        ),
        sa.UniqueConstraint("plan_id", "day", "slot", name="uq_plan_day_slot"),
    )

    op.create_table(
        "community_price_submissions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("city_id", sa.Integer(), nullable=False),
        sa.Column("ingredient_id", sa.Integer(), nullable=False),
        sa.Column(
            "reported_price_per_unit", sa.Numeric(10, 4), nullable=False
        ),
        sa.Column("market_type", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "reported_price_per_unit >= 0",
            name="ck_community_price_nonnegative",
        ),
        sa.ForeignKeyConstraint(["city_id"], ["cities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["ingredient_id"], ["ingredients.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_community_price_city_ing",
        "community_price_submissions",
        ["city_id", "ingredient_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_community_price_city_ing", table_name="community_price_submissions"
    )
    op.drop_table("community_price_submissions")
    op.drop_table("user_meal_plan_items")
    op.drop_index("ix_user_meal_plans_user_active", table_name="user_meal_plans")
    op.drop_table("user_meal_plans")
    op.drop_table("user_profiles")
