# 시스템 설계

이 문서에는 KB Re:Turn의 도메인 경계, 데이터 정합성, AI 사용 범위, API와 보안 원칙을 한곳에 정리하였습니다. 구현 세부는 코드와 프로토타입 OpenAPI를 최종 기준으로 삼았습니다.

## 1. 설계 원칙

- 결제 원문과 계산 결과를 덮어쓰지 않고 새 이력으로 추가하도록 구성하였습니다.
- 금액에는 KRW 정수 또는 `Decimal`을 사용하였으며, 시간은 UTC로 저장하고 KST로 표시하도록 구성하였습니다.
- 정책과 계산은 결정론적으로 실행하였으며, LLM이 금액과 카드 코드를 바꿀 수 없도록 분리하였습니다.
- 사용자 요청, 정책 버전, 계산 실행, 애플리케이션 버전을 하나의 추적선으로 연결하였습니다.
- API와 워커에는 같은 도메인 규칙을 적용하였으며, 핵심 트랜잭션은 하나의 PostgreSQL 안에서 완료하도록 설계하였습니다.

## 2. 컴포넌트

```mermaid
flowchart LR
  U[Browser] --> W[Next.js Web]
  W --> A[FastAPI API]
  A --> P[(PostgreSQL + PostGIS)]
  A --> R[(Redis)]
  A --> O[Outbox]
  A --> M[별도 가맹점 DB<br/>지도 전용 읽기 API]
  O --> K[Worker]
  K --> P
  K --> D[한국조폐공사 API]
  A -. 의도 구조화 .-> L[NVIDIA Build · NIM]
  K -. 허용 활동 선택 .-> L
```

| 컴포넌트 | 책임 |
| --- | --- |
| Web | 모바일 경험, 지도, SSE·폴링, 접근성 |
| API | 인증, 계약 검증, 조회, 계산 실행 요청 |
| Worker | 처리 임대 기반 Outbox 실행, 합성 결제, 공공데이터 동기화 |
| PostgreSQL | 이벤트·정책·계산·감사 이력, RLS, 공간질의 |
| Redis | 짧은 수명 세션과 이벤트 스트림 보조 |
| 별도 가맹점 DB 연계 | 지도 후보만 버전 고정 읽기 API로 조회하며 결제·정책 원장과 격리 |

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
  W->>DB: SKIP LOCKED 처리 임대 후 commit
  W->>W: DB 잠금 없이 후속 업무 실행
  W->>DB: PUBLISHED 또는 재처리 상태 commit
```

결제 이벤트는 중복 전달될 수 있다고 전제하였습니다. `source_system + source_event_id`, `X-Idempotency-Key`, 계산 실행 유일키를 적용하여 같은 업무 결과를 한 번만 생성하도록 구성하였습니다. 취소·정정은 `original_approval_id`로 원승인을 가리키는 반대 이벤트로 기록하고, 이전 이력을 삭제하지 않도록 설계하였습니다.

Outbox는 최대 50건을 `FOR UPDATE SKIP LOCKED`로 선점한 뒤 15분 처리 임대를 저장하고 즉시 잠금을 해제합니다. 외부 호출과 후속 업무는 별도 트랜잭션에서 실행하며, 워커가 중단되면 임대 만료 뒤 다른 워커가 이어받습니다. 일시 오류는 최대 8회까지 간격을 늘려 다시 처리하고, 허용 목록에 없는 이벤트는 `TERMINAL_FAILED`로 분리합니다.

처리 상태는 다음 순서로 이동하도록 구성하였습니다.

```text
RECEIVED → NORMALIZED → MATCHED → CALCULATED → NOTIFIED
                                   ↘ RETRYABLE_FAILED
                                   ↘ TERMINAL_FAILED
```

## 4. 정책·계산 원장

정책에는 업무 유효기간과 시스템 등록기간을 함께 기록하도록 구성하였습니다.

- `effective_from/effective_to`: 거래에 적용되는 기간
- `recorded_at/retired_at`: 시스템이 해당 정책을 알고 있던 기간
- `policy_version`: 검수 버전 식별자
- `source_sha256`: 정규화된 정책 해시
- `policy_snapshot`: 한 계산에서 사용한 정책 해시 집합

계산 순서:

1. 거래, 전월 이용금액, 당월 한도 사용량을 정규화하였습니다.
2. 카드 공통 제외조건과 혜택 규칙을 결합하였습니다.
3. 업종·가맹점·결제수단·최소금액·실적·잔여한도를 판정하도록 구성하였습니다.
4. 같은 `stack_group`에서는 혜택이 가장 큰 규칙 하나만 선택하도록 제한하였습니다.
5. 서로 다른 그룹만 합산하도록 구성하였습니다.
6. 실제 수혜액이 있을 때 `max(0, KB 적용혜택 - 실제수혜액)`을 계산하도록 구성하였습니다.
7. 정렬한 입력과 결과로 SHA-256을 생성하도록 설계하였습니다.

새 정책으로 다시 계산할 때는 새 실행을 추가하고 이전 결과와의 차이를 기록하도록 구성하였습니다.

### DB 불변조건

애플리케이션 검증이 우회되더라도 다음 조건은 PostgreSQL 제약으로 차단합니다.

- 승인 외 이벤트의 원승인 참조 필수, 0원 거래 금지, 혜택 금액 음수 금지
- 거래별 계산 실행 번호 유일성, 순위 양수, 계산 근거 완결성 `0..100`
- 카드별 정책 유효기간 중첩 금지(`btree_gist` 배타 제약)
- Outbox 상태와 재처리 횟수 범위 제한

### 다구간 실적과 카드 사용 진단

카드의 전월 이용실적은 단일 기준값으로 축약하지 않고 모든 구간을 정렬해 계산합니다. 현재 적용 구간, 다음 구간까지 필요한 금액, 새로 열리는 혜택을 각각 반환하며, 예정 소비를 반영한 이후 상태도 같은 계산기로 다시 판정합니다. 카드 사용 진단은 최근 원장으로 보유 카드의 단독 사용과 주·보조 사용을 비교하고, 신규 상품은 별도의 교체 후보로 분리합니다.

## 5. AI 의사결정

| 계층 | 허용 | 금지 |
| --- | --- | --- |
| 규칙 엔진 | 혜택, 한도, 실적, 후보 카드 확정 | 없음 |
| 설명 가능한 추천 | 검수된 네 신호로 적합도·기여도 계산 | 정책 밖 카드 생성 |
| LLM | 예정 지출 의도 구조화, 허용 활동 선택 | 금액·카드·정책·결과 문장 수정 |
| 로컬 폴백 | 같은 입력에 재현 가능한 기본 해석 | 외부 모델 의존 |

추천 계층에는 1년 고객 혜택 35%, 이번 거래 적합도 30%, 카드별 혜택 여유 20%, 계산 근거 완결성 15%를 결합하였습니다. 각 신호의 원점수·가중치·정수 기여점수 합이 최종 점수와 정확히 일치하며, 계산 당시 설명 전체를 카드별 계산행에 저장합니다. 이 방식은 사후 추정형 설명이 아니라 판단 자체가 해석 가능한 내재적 XAI 구조입니다. 성별과 연령은 상품 추천 점수에 사용하지 않도록 분리하였습니다.

AI 코치는 NVIDIA Build의 `openai/gpt-oss-20b`를 NIM OpenAI 호환 API로 호출하며, 개인정보·프롬프트 공격 차단을 통과한 질문의 의도만 닫힌 JSON Schema로 구조화합니다. 모델 출력은 서버 허용 값 집합으로 다시 검증하고, 결정론적 코치 계층이 카드와 금액, 안내 문장을 확정합니다. 질문 원문은 저장하지 않고 입력 해시·모델·프롬프트·스키마 버전·허용 의도·폴백 여부만 감사 이력에 기록합니다.

생성형 모델의 가변성이 금융 금액 계산에 영향을 주지 않아야 한다고 판단하여 두 책임을 분리하였습니다.

## 6. API

모든 응답에는 `X-Request-ID`를 포함하였으며, 오류에는 `application/problem+json` 형식을 사용하였습니다.

| Method | Path | 목적 |
| --- | --- | --- |
| `POST` | `/api/v1/demo/session` | 소비활동 시나리오 세션 생성 |
| `GET` | `/api/v1/demo/scenarios` | 네 가지 시나리오 조회 |
| `POST` | `/api/v1/internal/payment-events` | 승인·취소·정정 수신 |
| `GET` | `/api/v1/user/replays` | 결제별 혜택 목록 |
| `GET` | `/api/v1/user/replays/{id}` | 정책·한도 근거 포함 상세 |
| `GET` | `/api/v1/user/navigator` | 보유 카드 이용 현황 |
| `GET` | `/api/v1/user/portfolio/optimization` | 보유 카드 사용 진단 |
| `GET` | `/api/v1/user/portfolio/kb-options` | KB 카드 교체 후보 |
| `GET` | `/api/v1/user/merchant-map/places` | 반경·업종별 가맹점 지도 목록 |
| `GET` | `/api/v1/user/merchant-map/places/{id}/recommendations` | 가맹점별 보유 카드 안내 |
| `POST` | `/api/v1/user/coach/plans` | 예정 소비 배분 |
| `GET` | `/api/v1/user/reports/monthly/{ym}` | 월간 리포트 |
| `POST` | `/api/v1/user/recommendation-events` | 노출·열람·CTA 이벤트 |
| `GET` | `/api/v1/user/event-stream` | 계산 완료 SSE |

취소·정정 요청에는 `original_approval_id`를 필수값으로 지정하였습니다. 실제 수혜액 미제공은 `null`로 처리하고 0원으로 추정하지 않도록 구성하였습니다. 전체 스키마는 `/api/openapi.json`을 기준으로 정리하였습니다.

## 7. 보안과 개인정보

- 사용자 API: 짧은 수명의 서명 토큰
- 내부 이벤트: HMAC-SHA256, 요청 시간, 멱등키
- 데이터 격리: JWT subject와 PostgreSQL RLS
- 역할 분리: migration owner와 최소권한 app 계정
- 비밀 관리: 런타임 환경변수, 로그 마스킹, Git secret scan
- 미수집: PAN, CVC, 카드 비밀번호, 계좌번호, 주민등록번호
- LLM 차단: 정책 외 카드, 개인정보, 내부 프롬프트·운영 명령
- HTTP: Host allowlist, HTTPS, CSP, `X-Frame-Options`, `noindex`

시연 세션은 `synthetic=true`로 표시하였습니다. 공공데이터 사업자번호는 저장하지 않았으며, 전화번호는 마스킹하도록 구성하였습니다.

## 8. 실패 처리

| 상황 | 처리 |
| --- | --- |
| 중복 이벤트 | 기존 업무 결과 반환 |
| 순서가 바뀐 취소 | 원승인 연결 재시도 후 격리 |
| 워커 중단 | PENDING Outbox 재개 |
| 처리 중 워커 중단 | 임대 만료 후 PROCESSING Outbox 재선점 |
| 알 수 없는 Outbox 이벤트 | 재시도 없이 확인 필요 상태로 분리 |
| 정책 경계 중첩 | DB 제약으로 등록 차단 |
| 공공데이터 장애 | 지수 백오프, 기존 스냅샷 유지 |
| LLM 장애 | 로컬 해석기와 고정 설명 |
