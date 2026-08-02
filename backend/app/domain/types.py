"""API·서비스·정책 엔진이 함께 사용하는 업무 계약을 선언한다.

Pydantic 모델은 단순 타입 힌트가 아니라 금액 범위, 이벤트 상태, 정책 필수값을
입구에서 차단하는 계약이다. 필드를 바꾸면 OpenAPI와 프론트엔드 타입도 함께
검토해야 한다.
"""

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
    """카드 승인 원장의 세 가지 사건 유형."""

    APPROVAL = "APPROVAL"
    CANCELLATION = "CANCELLATION"
    CORRECTION = "CORRECTION"


class PaymentEventIn(BaseModel):
    """외부 결제 수신 계약. 정의하지 않은 필드는 조용히 버리지 않고 거절한다."""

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
    """원탭 로그인 후 브라우저가 보관할 세션 정보."""

    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    dataset_version: str
    user: dict[str, Any]
    first_replay_id: UUID


class DemoSessionRequest(BaseModel):
    """로그인 화면에서 선택 가능한 네 가지 합성 고객 코드."""

    scenario_code: Literal[
        "young_professional",
        "family_manager",
        "global_nomad",
        "active_local",
    ] = "young_professional"


class BenefitRule(BaseModel):
    """정책 원문의 한 혜택 조건을 계산 가능한 필드로 정규화한 모델."""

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
    reward_type: Literal["KRW", "MILEAGE"] = "KRW"
    earning_amount_krw: int = 0
    earning_units: int = 0

    @model_validator(mode="after")
    def validate_reward_unit(self) -> BenefitRule:
        """마일리지 규칙은 원화 환산값과 별개의 실제 적립 기준을 반드시 가진다."""

        if self.reward_type == "MILEAGE" and (
            self.earning_amount_krw <= 0 or self.earning_units <= 0
        ):
            raise ValueError("마일리지 규칙에는 결제 기준금액과 적립 마일리지가 필요합니다.")
        return self


class CardPolicy(BaseModel):
    """상품 기본정보·정책 출처·모든 혜택 규칙을 묶은 버전 단위."""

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
    benefit_exclusions: list[str] = Field(default_factory=list)
    rules: list[BenefitRule]


class TransactionContext(BaseModel):
    """정책 엔진이 거래를 평가하는 데 필요한 최소 입력."""

    transaction_id: UUID | None = None
    merchant_name: str
    merchant_category: str
    amount_krw: int
    actual_reward_krw: int | None
    payment_method: str
    previous_month_spend_krw: int = 0
    cap_used_by_rule: dict[str, int] = Field(default_factory=dict)


class RuleTrace(BaseModel):
    """규칙별 적용 여부와 할인한도 전후값을 설명하는 계산 흔적."""

    rule_id: str
    label: str
    outcome: str
    reason: str
    raw_benefit_krw: int = 0
    applied_benefit_krw: int = 0
    cap_before_krw: int = 0
    cap_after_krw: int = 0


class RecommendationSignal(BaseModel):
    """카드 적합도 점수를 구성하는 공개 가능한 한 축."""

    code: str
    label: str
    score: int = Field(ge=0, le=100)
    weight: int = Field(ge=0, le=100)
    weighted_points: int = Field(ge=0, le=100)
    evidence: str
    normalization: str


class RecommendationIntelligence(BaseModel):
    """혜택 금액과 분리된 설명용 적합도 결과."""

    score: int = Field(ge=0, le=100)
    grade: str
    ready_for_application: bool
    summary: str
    signals: list[RecommendationSignal]
    algorithm_version: str = "benefit-fit-2026.08.02.2"
    score_formula: str = "0.35L + 0.30T + 0.20H + 0.15C"
    application_rule: str = "score >= 70 AND annual_net_benefit >= max(30000, annual_fee * 2)"


class CandidateResult(BaseModel):
    """카드 한 종의 거래 혜택, 연간 가치, 정책 근거를 합친 결과."""

    card_code: str
    card_name: str
    card_type: str
    expected_benefit_krw: int
    actual_reward_krw: int | None
    missed_benefit_krw: int | None
    annual_net_benefit_krw: int
    annual_fee_krw: int
    confidence: int
    confidence_evidence: str = "계산에 사용한 근거의 완결성을 확인했어요."
    policy_version: str
    source_url: str
    traces: list[RuleTrace]
    reason_codes: list[str]
    accent: str
    tags: list[str]
    intelligence_snapshot: RecommendationIntelligence | None = Field(
        default=None,
        exclude=True,
    )

    @computed_field
    @property
    def intelligence(self) -> RecommendationIntelligence:
        """혜택 금액을 바꾸지 않는 설명 가능한 적합도 점수를 계산한다.

        가중치는 화면과 문서에서 확인할 수 있도록 고정한다. 이 점수는 발급 이동을
        보류하거나 적합도를 설명할 수 있지만 정책 엔진이 만든 금액에는 관여하지 않는다.
        """

        if self.intelligence_snapshot is not None:
            return self.intelligence_snapshot

        annual_value_score = min(100, self.annual_net_benefit_krw * 100 // 60_000)
        transaction_fit_score = min(100, self.expected_benefit_krw * 100 // 2_000)
        capped_traces = [
            trace
            for trace in self.traces
            if trace.outcome == "APPLIED" and trace.cap_before_krw > 0
        ]
        if capped_traces:
            headroom_score = round(
                sum(trace.cap_after_krw * 100 / trace.cap_before_krw for trace in capped_traces)
                / len(capped_traces)
            )
        else:
            headroom_score = 85 if self.expected_benefit_krw > 0 else 0
        confidence_score = max(0, min(100, self.confidence))
        signal_specs = [
            (
                "ANNUAL_CUSTOMER_VALUE",
                "1년 혜택",
                annual_value_score,
                35,
                f"연회비를 뺀 예상 혜택 {self.annual_net_benefit_krw:,}원",
                "연간 순혜택 60,000원 이상을 100점으로 환산",
            ),
            (
                "TRANSACTION_FIT",
                "이번 결제 혜택",
                transaction_fit_score,
                30,
                f"이번 결제에서 받을 수 있는 혜택 {self.expected_benefit_krw:,}원",
                "건별 혜택 2,000원 이상을 100점으로 환산",
            ),
            (
                "BENEFIT_HEADROOM",
                "남은 혜택 여유",
                headroom_score,
                20,
                f"적용 혜택의 한도 잔여 비율 {headroom_score}%",
                "적용된 규칙별 월 한도 잔여 비율의 평균",
            ),
            (
                "CALCULATION_CONFIDENCE",
                "계산 근거 확인",
                confidence_score,
                15,
                self.confidence_evidence,
                "정책 출처·거래·실적·한도·실제 수혜액 확인 비율",
            ),
        ]
        weighted_raw = [signal_score * weight for _, _, signal_score, weight, _, _ in signal_specs]
        score = (sum(weighted_raw) + 50) // 100
        weighted_points = [value // 100 for value in weighted_raw]
        # 신호별 정수 기여점수의 합이 최종 점수와 정확히 일치하도록 소수점 잔여가
        # 큰 신호부터 1점씩 배분한다. 동률이면 선언 순서를 유지해 결과가 재현된다.
        remainder_order = sorted(
            range(len(weighted_raw)),
            key=lambda index: (weighted_raw[index] % 100, -index),
            reverse=True,
        )
        for index in remainder_order[: score - sum(weighted_points)]:
            weighted_points[index] += 1
        if score >= 85:
            grade = "아주 잘 맞아요"
        elif score >= 70:
            grade = "잘 맞아요"
        elif score >= 55:
            grade = "살펴볼 만해요"
        else:
            grade = "조금 더 지켜봐요"

        minimum_customer_value = max(30_000, self.annual_fee_krw * 2)
        # 연회비가 높은 카드가 작은 단기 할인만으로 발급 추천되는 일을 막기 위해
        # 최소 고객가치를 3만원과 연회비 2배 중 큰 값으로 둔다.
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
                    code=code,
                    label=label,
                    score=signal_score,
                    weight=weight,
                    weighted_points=weighted_points[index],
                    evidence=evidence,
                    normalization=normalization,
                )
                for index, (
                    code,
                    label,
                    signal_score,
                    weight,
                    evidence,
                    normalization,
                ) in enumerate(signal_specs)
            ],
        )


class CoachPlanRequest(BaseModel):
    """소비 코치의 자연어와 사용자가 정한 총예산."""

    prompt: str = Field(min_length=2, max_length=600)
    budget_krw: int = Field(default=300_000, ge=10_000, le=10_000_000)


class RecommendationEventIn(BaseModel):
    """추천 화면의 허용된 고객 행동만 받는 분석 이벤트."""

    replay_id: UUID | None = None
    card_code: str | None = None
    event_type: str = Field(pattern="^(IMPRESSION|OPEN|HIDE|SNOOZE|ACCEPT|APPLICATION_CTA)$")
    metadata: dict[str, Any] = Field(default_factory=dict)


class PublicMerchantSyncRequest(BaseModel):
    """운영자가 요청할 수 있는 공공데이터 동기화 범위와 안전 상한."""

    provider_code: str = Field(default="I0000004", min_length=2, max_length=30)
    criterion_date: str = Field(default="20230601", pattern=r"^\d{8}$")
    emd_codes: list[str] = Field(default_factory=lambda: ["11680108"], min_length=1, max_length=50)
    per_page: int = Field(default=500, ge=10, le=1000)
    max_pages: int = Field(default=20, ge=1, le=100)
