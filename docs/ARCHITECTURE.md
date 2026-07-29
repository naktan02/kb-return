# 시스템 설계

이 문서는 KB Re:Turn의 도메인 경계, 데이터 정합성, AI 사용 범위, API와 보안 원칙을 한곳에 정리한다. 구현 세부는 코드와 배포본 OpenAPI를 최종 기준으로 삼는다.

## 1. 설계 원칙

- 결제 원문과 계산 결과는 덮어쓰지 않고 새 이력으로 추가한다.
- 금액은 KRW 정수 또는 `Decimal`, 시간은 UTC 저장·KST 표시를 사용한다.
- 정책과 계산은 결정론적으로 실행하고 LLM은 금액과 카드 코드를 바꿀 수 없다.
- 사용자 요청, 정책 버전, 계산 실행, 배포 SHA를 하나의 추적선으로 연결한다.
- API와 워커는 분리 배포하되 핵심 트랜잭션은 한 PostgreSQL 안에서 끝낸다.

## 2. 컴포넌트

```mermaid
flowchart LR
  U[Browser] --> T[Cloudflare Tunnel]
  T --> G[Nginx Gateway]
  G --> W[Next.js Web]
  G --> A[FastAPI API]
  A --> P[(PostgreSQL + PostGIS)]
  A --> R[(Redis)]
  A --> O[Outbox]
  O --> K[Worker]
  K --> P
  K --> D[한국조폐공사 API]
  A -. 의도 구조화 .-> L[LLM Gateway]
  K -. 허용 활동 선택 .-> L
```

| 컴포넌트 | 책임 |
| --- | --- |
| Web | 모바일 경험, 지도, SSE·폴링, 접근성 |
| API | 인증, 계약 검증, 조회, 계산 실행 요청 |
| Worker | Outbox 처리, 합성 결제, 공공데이터 동기화 |
| PostgreSQL | 이벤트·정책·계산·감사 이력, RLS, 공간질의 |
| Redis | 짧은 수명 세션과 이벤트 스트림 보조 |
| Gateway | TLS 종단 이후 라우팅, Host 제한, 보안 헤더 |

## 3. 승인·취소·정정 흐름

```mermaid
sequenceDiagram
  participant S as Source
  participant A as API
  participant DB as PostgreSQL
  participant W as Worker
  S->>A: Event + HMAC + Idempotency-Key
  A->>A: 서명·시간·스키마 검증
  A->>DB: Inbox 중복 확인
  A->>DB: Event append
  A->>DB: 계산 실행·Current projection·Outbox
  DB-->>A: one transaction commit
  A-->>S: 202 Accepted
  W->>DB: SKIP LOCKED claim
  W->>DB: 후속 상태 append
```

전달은 중복될 수 있다. `source_system + source_event_id`, `X-Idempotency-Key`, 계산 실행 유일키가 같은 업무 결과를 한 번만 만든다. 취소·정정은 `original_approval_id`로 원승인을 가리키는 반대 이벤트이며 이전 이력을 삭제하지 않는다.

상태는 다음과 같이 이동한다.

```text
RECEIVED → NORMALIZED → MATCHED → CALCULATED → NOTIFIED
                                   ↘ RETRYABLE_FAILED
                                   ↘ TERMINAL_FAILED
```

## 4. 정책·계산 원장

정책은 업무 유효기간과 시스템 등록기간을 함께 가진다.

- `effective_from/effective_to`: 거래에 적용되는 기간
- `recorded_at/retired_at`: 시스템이 해당 정책을 알고 있던 기간
- `policy_version`: 검수 릴리스 식별자
- `source_sha256`: 정규화된 정책 해시
- `policy_snapshot`: 한 계산에서 사용한 정책 해시 집합

계산 순서:

1. 거래, 전월 이용금액, 당월 한도 사용량을 정규화한다.
2. 카드 공통 제외조건과 혜택 규칙을 결합한다.
3. 업종·가맹점·결제수단·최소금액·실적·잔여한도를 판정한다.
4. 같은 `stack_group`에서는 혜택이 가장 큰 규칙 하나만 고른다.
5. 서로 다른 그룹만 합산한다.
6. 실제 수혜액이 있을 때 `max(0, KB 적용혜택 - 실제수혜액)`을 계산한다.
7. 정렬한 입력과 결과로 SHA-256을 만든다.

새 정책으로 다시 계산할 때는 새 실행을 추가하고 이전 결과와 차이를 기록한다.

## 5. AI 의사결정

| 계층 | 허용 | 금지 |
| --- | --- | --- |
| 규칙 엔진 | 혜택, 한도, 실적, 후보 카드 확정 | 없음 |
| 추천 모델 | 검수된 신호로 적합도·신뢰도 계산 | 정책 밖 카드 생성 |
| LLM | 예정 지출 구조화, 결과 설명, 허용 활동 선택 | 금액·카드·정책 수정 |
| 로컬 폴백 | 같은 입력에 재현 가능한 기본 해석 | 외부 모델 의존 |

추천 모델은 1년 고객 혜택, 이번 거래 적합도, 카드별 혜택 여유, 계산 신뢰도를 결합한다. 성별과 연령은 상품 추천 점수에 사용하지 않는다. LLM 출력은 JSON Schema와 허용 값 집합을 통과해야 하며 모델·프롬프트·스키마 버전과 폴백 여부를 남긴다.

이 결정은 생성형 모델의 가변성을 금융 금액 계산에서 분리하기 위한 핵심 아키텍처 결정이다.

## 6. API

모든 응답은 `X-Request-ID`를 포함하고 오류는 `application/problem+json` 형식을 사용한다.

| Method | Path | 목적 |
| --- | --- | --- |
| `POST` | `/api/v1/demo/session` | 소비활동 시나리오 세션 생성 |
| `GET` | `/api/v1/demo/scenarios` | 네 가지 시나리오 조회 |
| `POST` | `/api/v1/internal/payment-events` | 승인·취소·정정 수신 |
| `GET` | `/api/v1/user/replays` | 결제별 혜택 목록 |
| `GET` | `/api/v1/user/replays/{id}` | 정책·한도 근거 포함 상세 |
| `GET` | `/api/v1/user/navigator` | 보유 카드 이용 현황 |
| `GET` | `/api/v1/user/merchant-map/places/{id}/recommendations` | 가맹점별 보유 카드 안내 |
| `POST` | `/api/v1/user/coach/plans` | 예정 소비 배분 |
| `GET` | `/api/v1/user/reports/monthly/{ym}` | 월간 리포트 |
| `POST` | `/api/v1/user/recommendation-events` | 노출·열람·CTA 이벤트 |
| `GET` | `/api/v1/user/event-stream` | 계산 완료 SSE |

취소·정정 요청에는 `original_approval_id`가 필요하다. 실제 수혜액 미제공은 `null`이며 0원으로 추정하지 않는다. 전체 스키마는 `/api/openapi.json`이 기준이다.

## 7. 보안과 개인정보

- 사용자 API: 짧은 수명의 서명 토큰
- 내부 이벤트: HMAC-SHA256, 요청 시간, 멱등키
- 데이터 격리: JWT subject와 PostgreSQL RLS
- 역할 분리: migration owner와 최소권한 app 계정
- 비밀 관리: 런타임 환경변수, 로그 마스킹, Git secret scan
- 미수집: PAN, CVC, 카드 비밀번호, 계좌번호, 주민등록번호
- LLM 차단: 정책 외 카드, 개인정보, 내부 프롬프트·운영 명령
- HTTP: Host allowlist, HTTPS, CSP, `X-Frame-Options`, `noindex`

합성 세션은 `synthetic=true`로 표시한다. 공공데이터 사업자번호는 저장하지 않고 전화번호는 마스킹한다.

## 8. 실패 처리

| 상황 | 처리 |
| --- | --- |
| 중복 이벤트 | 기존 업무 결과 반환 |
| 순서가 바뀐 취소 | 원승인 연결 재시도 후 격리 |
| 워커 중단 | PENDING Outbox 재개 |
| 정책 경계 중첩 | DB 제약으로 등록 차단 |
| 공공데이터 장애 | 지수 백오프, 기존 스냅샷 유지 |
| LLM 장애 | 로컬 해석기와 고정 설명 |
| 새 릴리스 준비 실패 | Gateway 전환 전 중단 |
| 배포 후 상태 불량 | 이전 SHA로 롤백 |
