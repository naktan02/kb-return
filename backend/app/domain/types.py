from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
    model_validator,
)


class EventType(StrEnum):
    APPROVAL = "APPROVAL"
    CANCELLATION = "CANCELLATION"
    CORRECTION = "CORRECTION"


class PaymentEventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_system: str = Field(min_length=2, max_length=50)
    source_event_id: str = Field(min_length=4, max_length=100)
    event_type: EventType = EventType.APPROVAL
    original_approval_id: str | None = None
    user_id: UUID
    approval_id: str = Field(min_length=4, max_length=100)
    occurred_at: datetime
    posted_at: datetime | None = None
    merchant_name: str = Field(min_length=1, max_length=150)
    merchant_category: str = Field(min_length=1, max_length=50)
    mcc: str | None = Field(default=None, max_length=4)
    amount_krw: int
    actual_reward_krw: int | None = None
    payment_method: str = Field(default="OTHER_CARD", max_length=30)
    issuer_code: str = Field(default="OTHER", max_length=30)
    card_product_code: str | None = Field(default=None, max_length=50)

    @field_validator("amount_krw")
    @classmethod
    def validate_amount(cls, value: int) -> int:
        if value == 0 or abs(value) > 100_000_000:
            raise ValueError("거래금액은 0원이 아니며 1억원 이하여야 합니다.")
        return value

    @field_validator("actual_reward_krw")
    @classmethod
    def validate_reward(cls, value: int | None) -> int | None:
        if value is not None and value < 0:
            raise ValueError("실제 수혜액은 음수일 수 없습니다.")
        return value

    @model_validator(mode="after")
    def validate_reversal_reference(self) -> PaymentEventIn:
        if (
            self.event_type in {EventType.CANCELLATION, EventType.CORRECTION}
            and not self.original_approval_id
        ):
            raise ValueError("취소·정정 이벤트에는 원승인 ID가 필요합니다.")
        return self


class DemoSessionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: dict[str, Any]
    first_replay_id: UUID


class DemoSessionRequest(BaseModel):
    scenario_code: Literal[
        "young_professional",
        "family_manager",
        "global_nomad",
        "active_local",
    ] = "young_professional"


class BenefitRule(BaseModel):
    id: str
    label: str
    stack_group: str = "PRIMARY"
    categories: list[str] = Field(default_factory=list)
    merchant_names: list[str] = Field(default_factory=list)
    payment_methods: list[str] = Field(default_factory=list)
    rate_bps: int = 0
    fixed_krw: int = 0
    minimum_amount_krw: int = 0
    monthly_cap_krw: int = 0
    minimum_previous_spend_krw: int = 0
    maximum_previous_spend_krw: int | None = None
    requires_kbpay: bool = False
    excluded_categories: list[str] = Field(default_factory=list)


class CardPolicy(BaseModel):
    code: str
    name: str
    card_type: str
    annual_fee_krw: int
    recommendation_eligible: bool
    policy_version: str
    effective_from: str
    source_url: str
    source_checked_at: str
    source_sha256: str
    description: str
    accent: str
    tags: list[str]
    performance_exclusions: list[str]
    rules: list[BenefitRule]


class TransactionContext(BaseModel):
    transaction_id: UUID | None = None
    merchant_name: str
    merchant_category: str
    amount_krw: int
    actual_reward_krw: int | None
    payment_method: str
    previous_month_spend_krw: int = 0
    cap_used_by_rule: dict[str, int] = Field(default_factory=dict)


class RuleTrace(BaseModel):
    rule_id: str
    label: str
    outcome: str
    reason: str
    raw_benefit_krw: int = 0
    applied_benefit_krw: int = 0
    cap_before_krw: int = 0
    cap_after_krw: int = 0


class RecommendationSignal(BaseModel):
    code: str
    label: str
    score: int = Field(ge=0, le=100)
    weight: int = Field(ge=0, le=100)
    evidence: str


class RecommendationIntelligence(BaseModel):
    score: int = Field(ge=0, le=100)
    grade: str
    ready_for_application: bool
    summary: str
    signals: list[RecommendationSignal]
    algorithm_version: str = "benefit-fit-2026.07.29.1"


class CandidateResult(BaseModel):
    card_code: str
    card_name: str
    card_type: str
    expected_benefit_krw: int
    actual_reward_krw: int | None
    missed_benefit_krw: int | None
    annual_net_benefit_krw: int
    annual_fee_krw: int
    confidence: int
    policy_version: str
    source_url: str
    traces: list[RuleTrace]
    reason_codes: list[str]
    accent: str
    tags: list[str]

    @computed_field
    @property
    def intelligence(self) -> RecommendationIntelligence:
        """Expose an explainable, amount-safe recommendation score.

        The feature weights are intentionally transparent. This score may order or
        gate a recommendation, but it never changes a benefit amount.
        """

        annual_value_score = min(100, self.annual_net_benefit_krw * 100 // 60_000)
        transaction_fit_score = min(100, self.expected_benefit_krw * 100 // 2_000)
        capped_traces = [
            trace
            for trace in self.traces
            if trace.outcome == "APPLIED" and trace.cap_before_krw > 0
        ]
        if capped_traces:
            headroom_score = round(
                sum(
                    trace.cap_after_krw * 100 / trace.cap_before_krw
                    for trace in capped_traces
                )
                / len(capped_traces)
            )
        else:
            headroom_score = 85 if self.expected_benefit_krw > 0 else 0
        confidence_score = max(0, min(100, self.confidence))
        score = round(
            annual_value_score * 0.35
            + transaction_fit_score * 0.30
            + headroom_score * 0.20
            + confidence_score * 0.15
        )
        if score >= 85:
            grade = "아주 잘 맞아요"
        elif score >= 70:
            grade = "잘 맞아요"
        elif score >= 55:
            grade = "살펴볼 만해요"
        else:
            grade = "조금 더 지켜봐요"

        minimum_customer_value = max(30_000, self.annual_fee_krw * 2)
        ready_for_application = (
            score >= 70 and self.annual_net_benefit_krw >= minimum_customer_value
        )
        summary = (
            "한 번의 할인뿐 아니라 1년 동안 이어지는 혜택까지 확인했어요."
            if ready_for_application
            else "이번 혜택과 평소 소비가 꾸준히 이어지는지 조금 더 살펴보는 편이 좋아요."
        )
        return RecommendationIntelligence(
            score=score,
            grade=grade,
            ready_for_application=ready_for_application,
            summary=summary,
            signals=[
                RecommendationSignal(
                    code="ANNUAL_CUSTOMER_VALUE",
                    label="1년 혜택",
                    score=annual_value_score,
                    weight=35,
                    evidence=f"연회비를 뺀 예상 혜택 {self.annual_net_benefit_krw:,}원",
                ),
                RecommendationSignal(
                    code="TRANSACTION_FIT",
                    label="이번 결제 혜택",
                    score=transaction_fit_score,
                    weight=30,
                    evidence=f"이번 결제에서 받을 수 있는 혜택 {self.expected_benefit_krw:,}원",
                ),
                RecommendationSignal(
                    code="BENEFIT_HEADROOM",
                    label="남은 혜택 여유",
                    score=headroom_score,
                    weight=20,
                    evidence="이번 달에 더 받을 수 있는 혜택을 확인했어요.",
                ),
                RecommendationSignal(
                    code="CALCULATION_CONFIDENCE",
                    label="혜택 정보 확인",
                    score=confidence_score,
                    weight=15,
                    evidence="카드에 안내된 혜택과 지난 결제를 함께 살펴봤어요.",
                ),
            ],
        )


class CoachPlanRequest(BaseModel):
    prompt: str = Field(min_length=2, max_length=600)
    budget_krw: int = Field(default=300_000, ge=10_000, le=10_000_000)


class RecommendationEventIn(BaseModel):
    replay_id: UUID | None = None
    card_code: str | None = None
    event_type: str = Field(pattern="^(IMPRESSION|OPEN|HIDE|SNOOZE|ACCEPT|APPLICATION_CTA)$")
    metadata: dict[str, Any] = Field(default_factory=dict)


class PublicMerchantSyncRequest(BaseModel):
    provider_code: str = Field(default="I0000004", min_length=2, max_length=30)
    criterion_date: str = Field(default="20230601", pattern=r"^\d{8}$")
    emd_codes: list[str] = Field(default_factory=lambda: ["11680108"], min_length=1, max_length=50)
    per_page: int = Field(default=500, ge=10, le=1000)
    max_pages: int = Field(default=20, ge=1, le=100)
