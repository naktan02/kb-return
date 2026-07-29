from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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
