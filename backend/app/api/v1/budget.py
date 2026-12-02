from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.models import BudgetExpense, User
from app.schemas.plans import (
    BudgetSummaryResponse,
    DailySpendPoint,
    ExpenseCreate,
    ExpenseResponse,
)
from app.services.plan_service import get_active_plan_row, serialize_active_plan

router = APIRouter(prefix="/budget", tags=["budget"])


@router.get("/expenses", response_model=list[ExpenseResponse])
async def list_expenses(
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[ExpenseResponse]:
    expenses = (
        await session.scalars(
            select(BudgetExpense)
            .where(BudgetExpense.user_id == user.id)
            .order_by(BudgetExpense.spent_at.desc())
            .limit(limit)
        )
    ).all()
    return [
        ExpenseResponse(
            id=expense.id,
            amount=expense.amount,
            category=expense.category,
            note=expense.note,
            spent_at=expense.spent_at,
        )
        for expense in expenses
    ]


@router.post(
    "/expenses",
    response_model=ExpenseResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_expense(
    payload: ExpenseCreate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ExpenseResponse:
    expense = BudgetExpense(
        user_id=user.id,
        amount=payload.amount,
        category=payload.category,
        note=payload.note,
    )
    session.add(expense)
    await session.commit()
    await session.refresh(expense)
    return ExpenseResponse(
        id=expense.id,
        amount=expense.amount,
        category=expense.category,
        note=expense.note,
        spent_at=expense.spent_at,
    )


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expense(
    expense_id: int,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    expense = await session.scalar(
        select(BudgetExpense).where(
            BudgetExpense.id == expense_id,
            BudgetExpense.user_id == user.id,
        )
    )
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found.")
    await session.delete(expense)
    await session.commit()


@router.get("/summary", response_model=BudgetSummaryResponse)
async def get_budget_summary(
    days: int = Query(default=7, ge=7, le=30),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> BudgetSummaryResponse:
    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=days - 1)
    expenses = (
        await session.scalars(
            select(BudgetExpense)
            .where(BudgetExpense.user_id == user.id)
            .order_by(BudgetExpense.spent_at.desc())
        )
    ).all()

    actual_total = Decimal("0.00")
    by_category: dict[str, Decimal] = {}
    by_day: dict[str, Decimal] = {}
    for offset in range(days):
        day_str = (start_date + timedelta(days=offset)).isoformat()
        by_day[day_str] = Decimal("0.00")

    for expense in expenses:
        actual_total += expense.amount
        by_category[expense.category] = (
            by_category.get(expense.category, Decimal("0.00")) + expense.amount
        )
        spent_day = expense.spent_at.date().isoformat()
        if spent_day in by_day:
            by_day[spent_day] += expense.amount

    daily_series = [
        DailySpendPoint(
            date=day_str,
            label=datetime.fromisoformat(day_str).strftime("%a"),
            total=total,
        )
        for day_str, total in by_day.items()
    ]

    plan_row = await get_active_plan_row(session, user.id)
    if plan_row is not None:
        serialized = await serialize_active_plan(session, user.id, plan_row)
        planned_total = serialized.total_cost
        budget_ceiling = serialized.budget
    else:
        planned_total = Decimal("0.00")
        budget_ceiling = Decimal("0.00")

    return BudgetSummaryResponse(
        planned_total=planned_total,
        budget_ceiling=budget_ceiling,
        actual_total=actual_total,
        by_category=by_category,
        daily_series=daily_series,
    )
