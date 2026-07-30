"""보유 카드 조합을 월간 결제 이력에 다시 적용하는 결정론적 시뮬레이터."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import combinations
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.catalog import PolicyCatalog
from app.domain.comparison_catalog import get_comparison_catalog
from app.domain.engine import BenefitEngine
from app.domain.types import TransactionContext
from app.infrastructure.models import PaymentTransactionEvent
from app.services.calculations import (
    month_window,
    previous_month_spend_by_card_from_ledger,
)

KOREA_TIMEZONE = ZoneInfo("Asia/Seoul")


def _as_utc(value: datetime) -> datetime:
    """DB 드라이버가 시간대 정보를 제거해도 저장 규약인 UTC로 복원한다.

    PostgreSQL은 ``timestamptz`` 값을 시간대 포함 객체로 반환하지만 SQLite는
    테스트 과정에서 같은 값을 naive datetime으로 돌려줄 수 있다. 월 경계 비교가
    실행 환경에 따라 달라지지 않도록 조회 직후 한 번만 정규화한다.
    """

    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


@dataclass(frozen=True)
class MonthlyTransaction:
    occurred_at: datetime
    merchant_name: str
    merchant_category: str
    amount_krw: int
    actual_reward_krw: int | None
    issuer_code: str
    card_product_code: str | None


def _context(
    transaction: MonthlyTransaction,
    *,
    previous_month_spend_krw: int,
    cap_used_by_rule: dict[str, int],
) -> TransactionContext:
    return TransactionContext(
        merchant_name=transaction.merchant_name,
        merchant_category=transaction.merchant_category,
        amount_krw=transaction.amount_krw,
        actual_reward_krw=transaction.actual_reward_krw,
        # 카드 조합 시뮬레이션은 KB Pay로 결제할 수 있는 상황을 가정한다.
        # KB Pay 전용 혜택은 응답의 가정 문구로 함께 표시한다.
        payment_method="KB_PAY",
        previous_month_spend_krw=previous_month_spend_krw,
        cap_used_by_rule=cap_used_by_rule,
    )


def _apply_usage(result, usage: dict[str, int]) -> None:
    for trace in result.traces:
        if trace.outcome == "APPLIED":
            usage[trace.rule_id] = usage.get(trace.rule_id, 0) + trace.applied_benefit_krw


def _performance_spend_for_card(
    transactions: list[MonthlyTransaction], card_code: str, catalog: PolicyCatalog
) -> int:
    """카드로 한 달 전체 결제를 사용했다고 가정했을 때의 다음 달 실적을 계산한다."""

    exclusions = set(catalog.by_code[card_code].performance_exclusions)
    return sum(
        transaction.amount_krw
        for transaction in transactions
        if transaction.merchant_category not in exclusions
    )


def simulate_card_plan(
    transactions: list[MonthlyTransaction],
    *,
    card_codes: tuple[str, ...],
    catalog: PolicyCatalog,
    previous_month_spend_by_card: dict[str, int],
    fallback_previous_month_spend_krw: int,
) -> dict:
    """한 장 집중 또는 지정한 카드 조합의 월간 혜택과 배분 결과를 계산한다."""

    engine = BenefitEngine(catalog)
    usage_by_card = {card_code: {} for card_code in card_codes}
    allocation = {
        card_code: {"transaction_count": 0, "benefit_krw": 0, "categories": {}}
        for card_code in card_codes
    }
    total_benefit = 0

    for transaction in transactions:
        evaluations = []
        for card_code in card_codes:
            result = engine.evaluate_card(
                catalog.by_code[card_code],
                _context(
                    transaction,
                    previous_month_spend_krw=previous_month_spend_by_card.get(
                        card_code, fallback_previous_month_spend_krw
                    ),
                    cap_used_by_rule=usage_by_card[card_code],
                ),
            )
            evaluations.append((card_code, result))

        # 동률이면 card_codes 앞쪽을 메인 카드로 유지해 배분 결과를 안정적으로 만든다.
        selected_code, selected = max(evaluations, key=lambda item: item[1].expected_benefit_krw)
        _apply_usage(selected, usage_by_card[selected_code])
        total_benefit += selected.expected_benefit_krw
        selected_allocation = allocation[selected_code]
        selected_allocation["transaction_count"] += 1
        selected_allocation["benefit_krw"] += selected.expected_benefit_krw
        category = selected_allocation["categories"].setdefault(
            transaction.merchant_category,
            {"transaction_count": 0, "benefit_krw": 0},
        )
        category["transaction_count"] += 1
        category["benefit_krw"] += selected.expected_benefit_krw

    return {
        "card_codes": list(card_codes),
        "total_benefit_krw": total_benefit,
        "allocation": [
            {"card_code": card_code, **allocation[card_code]} for card_code in card_codes
        ],
    }


async def load_current_month_transactions(
    session: AsyncSession,
    *,
    user_id: UUID,
) -> list[MonthlyTransaction]:
    """현재 한국 시간 기준 월의 승인 결제를 시간순으로 읽는다."""

    now = datetime.now(UTC)
    month_start, next_month = month_window(now)
    rows = await session.scalars(
        select(PaymentTransactionEvent)
        .where(
            PaymentTransactionEvent.user_id == user_id,
            PaymentTransactionEvent.event_type == "APPROVAL",
            PaymentTransactionEvent.occurred_at >= month_start,
            PaymentTransactionEvent.occurred_at < next_month,
        )
        .order_by(PaymentTransactionEvent.occurred_at, PaymentTransactionEvent.id)
    )
    return [
        MonthlyTransaction(
            occurred_at=_as_utc(row.occurred_at),
            merchant_name=row.merchant_name,
            merchant_category=row.merchant_category,
            amount_krw=abs(row.amount_krw),
            actual_reward_krw=row.actual_reward_krw,
            issuer_code=row.issuer_code,
            card_product_code=row.card_product_code,
        )
        for row in rows
    ]


def _recent_month_windows(now: datetime, months: int) -> list[tuple[datetime, datetime]]:
    local_now = now.astimezone(KOREA_TIMEZONE)
    month_start = local_now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    windows: list[tuple[datetime, datetime]] = []
    for offset in range(months - 1, -1, -1):
        year = month_start.year
        month = month_start.month - offset
        while month <= 0:
            year -= 1
            month += 12
        start = month_start.replace(year=year, month=month)
        if month == 12:
            end = start.replace(year=year + 1, month=1)
        else:
            end = start.replace(month=month + 1)
        windows.append((start.astimezone(UTC), end.astimezone(UTC)))
    return windows


async def load_recent_months(
    session: AsyncSession,
    *,
    user_id: UUID,
    months: int,
) -> list[tuple[str, list[MonthlyTransaction]]]:
    """최근 N개 달의 승인 결제를 달별로 읽는다. 각 달의 한도는 분리해 계산한다."""

    windows = _recent_month_windows(datetime.now(UTC), months)
    first_start, last_end = windows[0][0], windows[-1][1]
    rows = await session.scalars(
        select(PaymentTransactionEvent)
        .where(
            PaymentTransactionEvent.user_id == user_id,
            PaymentTransactionEvent.event_type == "APPROVAL",
            PaymentTransactionEvent.occurred_at >= first_start,
            PaymentTransactionEvent.occurred_at < last_end,
        )
        .order_by(PaymentTransactionEvent.occurred_at, PaymentTransactionEvent.id)
    )
    events = list(rows)
    normalized_events = [(row, _as_utc(row.occurred_at)) for row in events]
    grouped: list[tuple[str, list[MonthlyTransaction]]] = []
    for start, end in windows:
        period = start.astimezone(KOREA_TIMEZONE).strftime("%Y-%m")
        grouped.append(
            (
                period,
                [
                    MonthlyTransaction(
                        occurred_at=occurred_at,
                        merchant_name=row.merchant_name,
                        merchant_category=row.merchant_category,
                        amount_krw=abs(row.amount_krw),
                        actual_reward_krw=row.actual_reward_krw,
                        issuer_code=row.issuer_code,
                        card_product_code=row.card_product_code,
                    )
                    for row, occurred_at in normalized_events
                    if start <= occurred_at < end
                ],
            )
        )
    return grouped


def primary_used_card(
    transactions: list[MonthlyTransaction], catalog: PolicyCatalog
) -> dict | None:
    """최근 기간에 가장 많이 결제한 카드를 교체 추천의 출발점으로 만든다."""

    usage: dict[tuple[str, str | None], dict] = {}
    comparison_catalog = get_comparison_catalog()
    for transaction in transactions:
        key = (transaction.issuer_code, transaction.card_product_code)
        item = usage.setdefault(
            key,
            {
                "issuer_code": transaction.issuer_code,
                "card_product_code": transaction.card_product_code,
                "display_name": transaction.card_product_code or "현재 사용 카드",
                "transaction_count": 0,
                "amount_krw": 0,
                "categories": {},
            },
        )
        if transaction.card_product_code in catalog.by_code:
            item["display_name"] = catalog.by_code[transaction.card_product_code].name
        elif transaction.card_product_code in comparison_catalog.by_code:
            item["display_name"] = comparison_catalog.by_code[
                transaction.card_product_code
            ].product_name
        item["transaction_count"] += 1
        item["amount_krw"] += transaction.amount_krw
        category = item["categories"].setdefault(
            transaction.merchant_category,
            {"category": transaction.merchant_category, "transaction_count": 0, "amount_krw": 0},
        )
        category["transaction_count"] += 1
        category["amount_krw"] += transaction.amount_krw
    primary_card = max(
        usage.values(),
        key=lambda item: (item["amount_krw"], item["transaction_count"]),
        default=None,
    )
    if primary_card is None:
        return None
    return {
        **primary_card,
        "categories": sorted(
            primary_card["categories"].values(),
            key=lambda item: (item["amount_krw"], item["transaction_count"]),
            reverse=True,
        )[:3],
    }


def simulate_kb_add_on(
    transactions: list[MonthlyTransaction],
    *,
    card_code: str,
    catalog: PolicyCatalog,
    previous_month_spend_krw: int,
) -> dict:
    """현재 실제 수혜를 유지하되, 더 유리한 결제만 새 KB 카드로 옮긴다고 가정한다."""

    engine = BenefitEngine(catalog)
    usage: dict[str, int] = {}
    current_total = sum(item.actual_reward_krw or 0 for item in transactions)
    total_benefit = current_total
    moved_count = 0
    moved_benefit = 0
    moved_categories: dict[str, dict] = {}
    for transaction in transactions:
        result = engine.evaluate_card(
            catalog.by_code[card_code],
            _context(
                transaction,
                previous_month_spend_krw=previous_month_spend_krw,
                cap_used_by_rule=usage,
            ),
        )
        actual_benefit = transaction.actual_reward_krw or 0
        if result.expected_benefit_krw <= actual_benefit:
            continue
        _apply_usage(result, usage)
        moved_count += 1
        moved_benefit += result.expected_benefit_krw
        total_benefit += result.expected_benefit_krw - actual_benefit
        category = moved_categories.setdefault(
            transaction.merchant_category,
            {
                "category": transaction.merchant_category,
                "transaction_count": 0,
                "amount_krw": 0,
                "additional_benefit_krw": 0,
            },
        )
        category["transaction_count"] += 1
        category["amount_krw"] += transaction.amount_krw
        category["additional_benefit_krw"] += (
            result.expected_benefit_krw - actual_benefit
        )
    return {
        "card_code": card_code,
        "total_benefit_krw": total_benefit,
        "additional_benefit_krw": total_benefit - current_total,
        "moved_transaction_count": moved_count,
        "moved_benefit_krw": moved_benefit,
        "moved_categories": sorted(
            moved_categories.values(),
            key=lambda item: (item["additional_benefit_krw"], item["amount_krw"]),
            reverse=True,
        )[:3],
    }


async def simulate_kb_card_options(
    session: AsyncSession,
    *,
    user_id: UUID,
    persona: dict,
    catalog: PolicyCatalog,
    months: int = 3,
) -> dict:
    """최근 결제 이력으로 KB 카드 추가와 전체 교체를 각각 비교한다."""

    ledger_periods = await load_recent_months(session, user_id=user_id, months=months + 1)
    seed_period, seed_transactions = ledger_periods[0]
    periods = ledger_periods[1:]
    fallback_spend = int(persona.get("previous_month_spend_krw") or 0)
    all_cards = [card.code for card in catalog.cards if card.recommendation_eligible]
    current_total = sum(
        item.actual_reward_krw or 0 for _, transactions in periods for item in transactions
    )
    replacement_from_card = primary_used_card(
        [item for _, transactions in periods for item in transactions], catalog
    )
    replacement: list[dict] = []
    add_on: list[dict] = []
    for card_code in all_cards:
        # 이미 가장 많이 쓰는 동일 KB카드를 다시 교체 대상으로 제안하지 않는다.
        if (
            replacement_from_card
            and replacement_from_card["card_product_code"] == card_code
        ):
            continue
        replacement_total = 0
        add_on_total = 0
        moved_count = 0
        moved_categories: dict[str, dict] = {}
        period_details = []
        replacement_previous_spend = _performance_spend_for_card(
            seed_transactions, card_code, catalog
        )
        for period, transactions in periods:
            replacement_result = simulate_card_plan(
                transactions,
                card_codes=(card_code,),
                catalog=catalog,
                previous_month_spend_by_card={card_code: replacement_previous_spend},
                fallback_previous_month_spend_krw=0,
            )
            add_on_result = simulate_kb_add_on(
                transactions,
                card_code=card_code,
                catalog=catalog,
                previous_month_spend_krw=fallback_spend,
            )
            replacement_total += replacement_result["total_benefit_krw"]
            replacement_previous_spend = _performance_spend_for_card(
                transactions, card_code, catalog
            )
            add_on_total += add_on_result["total_benefit_krw"]
            moved_count += add_on_result["moved_transaction_count"]
            for category in add_on_result["moved_categories"]:
                aggregate = moved_categories.setdefault(
                    category["category"],
                    {
                        "category": category["category"],
                        "transaction_count": 0,
                        "amount_krw": 0,
                        "additional_benefit_krw": 0,
                    },
                )
                aggregate["transaction_count"] += category["transaction_count"]
                aggregate["amount_krw"] += category["amount_krw"]
                aggregate["additional_benefit_krw"] += category["additional_benefit_krw"]
            period_details.append(
                {
                    "period": period,
                    "transaction_count": len(transactions),
                    "replacement_benefit_krw": replacement_result["total_benefit_krw"],
                    "add_on_benefit_krw": add_on_result["total_benefit_krw"],
                }
            )
        replacement.append(
            {
                "card_code": card_code,
                "total_benefit_krw": replacement_total,
                "additional_benefit_krw": replacement_total - current_total,
                "replaces_card": replacement_from_card,
                "periods": period_details,
            }
        )
        add_on.append(
            {
                "card_code": card_code,
                "total_benefit_krw": add_on_total,
                "additional_benefit_krw": add_on_total - current_total,
                "moved_transaction_count": moved_count,
                "moved_categories": sorted(
                    moved_categories.values(),
                    key=lambda item: (item["additional_benefit_krw"], item["amount_krw"]),
                    reverse=True,
                )[:3],
                "periods": period_details,
            }
        )

    replacement.sort(key=lambda item: item["additional_benefit_krw"], reverse=True)
    add_on.sort(key=lambda item: item["additional_benefit_krw"], reverse=True)
    available_periods = [period for period, transactions in periods if transactions]
    return {
        "requested_months": months,
        "available_periods": available_periods,
        "transaction_count": sum(len(transactions) for _, transactions in periods),
        "current_usage": {"total_benefit_krw": current_total},
        "primary_used_card": replacement_from_card,
        "assumptions": [
            "KB Pay 결제 가능",
            f"교체 시나리오는 {seed_period}부터 같은 카드로 사용했다고 가정",
            "서브 추가 시나리오는 신규 카드의 전월 실적 충족 가정",
            "타 카드사는 실제 수혜 혜택을 기준선으로 사용",
        ],
        "limitations": [
            "타 카드사 약관은 아직 재계산하지 않으므로, 기존 카드의 실적 변화는 반영하지 않음",
            "데모 이력이 존재하는 달만 결과에 포함",
        ],
        "replacement_top5": replacement[:5],
        "add_on_top5": add_on[:5],
    }


async def simulate_owned_portfolio(
    session: AsyncSession,
    *,
    user_id: UUID,
    persona: dict,
    catalog: PolicyCatalog,
) -> dict:
    """보유 KB 카드만으로 한 장 집중과 메인+서브 조합을 비교한다."""

    owned_codes = tuple(code for code in persona.get("owned_cards", []) if code in catalog.by_code)
    transactions = await load_current_month_transactions(session, user_id=user_id)
    previous_spend = await previous_month_spend_by_card_from_ledger(
        session,
        user_id=user_id,
        occurred_at=datetime.now(UTC),
        catalog=catalog,
    )
    fallback_spend = int(persona.get("previous_month_spend_krw") or 0)
    actual_total = sum(item.actual_reward_krw or 0 for item in transactions)
    single_card = [
        simulate_card_plan(
            transactions,
            card_codes=(card_code,),
            catalog=catalog,
            previous_month_spend_by_card=previous_spend,
            fallback_previous_month_spend_krw=fallback_spend,
        )
        for card_code in owned_codes
    ]
    pairs = [
        simulate_card_plan(
            transactions,
            card_codes=pair,
            catalog=catalog,
            previous_month_spend_by_card=previous_spend,
            fallback_previous_month_spend_krw=fallback_spend,
        )
        for pair in combinations(owned_codes, 2)
    ]
    best_single = max(single_card, key=lambda item: item["total_benefit_krw"], default=None)
    best_pair = max(pairs, key=lambda item: item["total_benefit_krw"], default=None)
    best = max(
        (item for item in (best_single, best_pair) if item is not None),
        key=lambda item: item["total_benefit_krw"],
        default=None,
    )
    additional_benefit = (best["total_benefit_krw"] - actual_total) if best else 0
    return {
        "period": "CURRENT_MONTH",
        "transaction_count": len(transactions),
        "assumptions": ["KB Pay 결제 가능", "전월 실적은 카드별 데모 실적 기준"],
        "current_usage": {"total_benefit_krw": actual_total},
        "single_card": single_card,
        "main_sub": pairs,
        "best_plan": best,
        "recommendation": {
            "kind": "KEEP_CURRENT" if additional_benefit <= 0 else "OPTIMIZE_OWNED_CARDS",
            "additional_benefit_krw": max(0, additional_benefit),
            "reason": (
                "현재 사용 방식의 실제 수혜가 보유 KB 카드 조합 시뮬레이션보다 높습니다."
                if additional_benefit <= 0
                else "보유 KB 카드 조합을 바꾸면 이번 달 혜택이 늘어납니다."
            ),
        },
    }
