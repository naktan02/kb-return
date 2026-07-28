# 아키텍처와 정합성

## 컨테이너 경계

```mermaid
flowchart LR
  U[모바일 브라우저] --> T[Cloudflare Tunnel]
  T --> G[Nginx Gateway :8080]
  G --> W[Next.js Web]
  G --> A[FastAPI API]
  A --> P[(PostgreSQL + PostGIS)]
  A --> R[(Redis)]
  A --> O[Outbox]
  O --> K[계산·동기화 Worker]
  K --> P
  K --> D[한국조폐공사 API]
  A -. 설명만 .-> L[승인된 LLM Gateway]
```

모듈러 모놀리스로 도메인 트랜잭션은 한 PostgreSQL 안에서 끝낸다. 데모 규모에서 분산 트랜잭션과 네트워크 실패 지점을 불필요하게 늘리지 않으면서 API와 비동기 워커의 배포·확장은 분리한다.

## 승인 이벤트 처리

```mermaid
sequenceDiagram
  participant S as Source
  participant A as API
  participant DB as PostgreSQL
  participant W as Worker
  S->>A: 승인 + HMAC + Idempotency-Key
  A->>A: 서명/시간/스키마 검증
  A->>DB: Inbox 중복 확인
  A->>DB: Event append
  A->>DB: 30종 결정론 계산원장 append
  A->>DB: Current projection + Outbox
  DB-->>A: 한 트랜잭션 commit
  A-->>S: 202 Accepted
  W->>DB: SKIP LOCKED Outbox claim
  W->>DB: 알림 상태 반영
```

전달 자체는 at-least-once지만 Inbox 유일키와 계산 실행 유일성으로 업무 결과를 exactly-once로 만든다.

## 기준시점 정책

- `effective_from/effective_to`: 업무적으로 유효한 기간
- `recorded_at/retired_at`: 시스템에 알려진 기간
- `policy_version`: 사람이 검수한 릴리스 식별자
- `source_sha256`: 정규화 정책문서 해시
- `policy_snapshot`: 한 계산에 사용된 30종 해시의 집합

과거 재계산은 당시 기준시점 정책을 사용하고 새 계산 실행을 추가한다. 기존 계산 결과를 덮어쓰지 않는다.

## 결정론 엔진

1. 거래와 실적·한도 스냅샷을 정규화한다.
2. 카드의 전역 제외조건을 각 혜택 규칙에 합성한다.
3. 업종·가맹점·결제수단·최소금액·실적·잔여한도를 판정한다.
4. 같은 `stack_group`에서는 가장 큰 규칙 하나만 선택한다.
5. 다른 그룹은 합산한다. 예: 노리2 일상혜택 + KB Pay 추가혜택.
6. KRW 정수와 Decimal 내림만 사용한다.
7. 실제 수혜액이 있을 때만 `max(0, 예상 - 실제)`를 산출한다.
8. 입력·출력 JSON을 정렬해 SHA-256을 생성한다.

## 테넌트 격리

API는 `kbreturn_app` 최소권한 역할로 접속한다. JWT 검증 후 트랜잭션 로컬 설정 `app.current_user_id`를 주입하고 PostgreSQL RLS가 사용자 행의 읽기·쓰기를 제한한다. 마이그레이션과 내부 워커만 owner 역할을 사용하며 외부 HTTP 요청을 받지 않는다.

## 장애 모델

| 장애 | 처리 |
| --- | --- |
| 중복 승인 | 동일 실행 반환 |
| 순서가 바뀐 취소 | 원승인 연결 후 재처리/격리 |
| 워커 중단 | PENDING Outbox 재개 |
| 공공데이터 타임아웃 | 지수 백오프, 기존 스냅샷 유지 |
| LLM 오류 | 규칙 파서·고정 설명 폴백 |
| 새 버전 준비 실패 | Gateway 전환 전 중단 |
| 배포 후 헬스 실패 | 이전 SHA 릴리스로 롤백 |

