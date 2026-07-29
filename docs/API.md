# API·이벤트 계약

모든 응답은 `X-Request-ID`를 포함한다. 검증 오류는 `application/problem+json`과 RFC 7807 형태로 반환한다.

## AI 소비활동 프로필

```http
GET /api/v1/demo/scenarios
```

연령·성별·직업·취향이 다른 4개 시나리오의 공개 메타데이터를 반환한다. 선택한 코드는 세션 생성 시 전달한다.

```http
POST /api/v1/demo/session
Content-Type: application/json

{"scenario_code":"global_nomad"}
```

세션 응답에는 데이터 구분, KB 2종·타사 2종 결제 포트폴리오, 자동 활동 여부가 포함된다. 이후 워커가 멱등키를 가진 테스트 승인 이벤트를 지속적으로 추가한다.

## 결제 이벤트

```http
POST /api/v1/internal/payment-events
X-Timestamp: 1785280800
X-Idempotency-Key: cardnet:approval:20260729:00001
X-Signature: sha256=<HMAC>
Content-Type: application/json
```

```json
{
  "source_system": "CARD_NETWORK",
  "source_event_id": "20260729-00001",
  "event_type": "APPROVAL",
  "user_id": "00000000-0000-0000-0000-000000000000",
  "approval_id": "A-20260729-00001",
  "occurred_at": "2026-07-29T03:00:00Z",
  "merchant_name": "스타벅스 강남R점",
  "merchant_category": "cafe",
  "mcc": "5814",
  "amount_krw": 20000,
  "actual_reward_krw": 0,
  "payment_method": "OTHER_CARD",
  "issuer_code": "OTHER"
}
```

취소·정정은 `original_approval_id`가 필수다. 실제 수혜액이 없으면 `null`을 보내며 서버는 0원으로 대체하지 않는다.

## 리플레이 상세 핵심 필드

```json
{
  "policy_snapshot": "16자리 해시",
  "input_hash": "SHA-256",
  "output_hash": "SHA-256",
  "comparison_available": true,
  "candidates": [
    {
      "card_code": "KB-NORI2-KBPAY",
      "expected_benefit_krw": 2000,
      "actual_reward_krw": 0,
      "missed_benefit_krw": 2000,
      "policy_version": "2026-07-29.1",
      "traces": []
    }
  ]
}
```

`traces`에는 규칙별 `APPLIED`, `EXCLUDED`, `SUPERSEDED`, 한도 전후값과 제외사유가 담긴다.

## 오류

| 상태 | 의미 |
| --- | --- |
| 400 | 서명·계약 오류 |
| 401 | 인증 실패 |
| 404 | 사용자 범위에 없는 자원 |
| 409 | 같은 업무키의 다른 payload |
| 422 | 스키마 검증 실패 |
| 429 | 알림·동기화 빈도 제한 |
| 503 | DB 또는 필수 의존성 준비 안 됨 |

전체 계약은 배포본 `/api/openapi.json`을 기준으로 한다.
