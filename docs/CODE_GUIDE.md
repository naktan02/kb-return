# KB Re:Turn 코드 독해 가이드

이 문서는 파일 목록을 반복하는 대신, **어떤 요청이 어느 계층을 통과하고 어떤 데이터가 남는지**를 기준으로 코드의 읽는 순서를 설명한다. 구현을 수정하기 전에는 해당 계층의 책임과 아래 불변조건을 먼저 확인한다.

## 1. 전체 호출 방향

```mermaid
flowchart LR
    UI["Next.js 화면<br/>frontend/src/app"] --> CLIENT["API 클라이언트<br/>frontend/src/lib/api.ts"]
    CLIENT --> API["FastAPI 진입점<br/>backend/app/api"]
    API --> SERVICE["업무 흐름 조정<br/>backend/app/services"]
    SERVICE --> DOMAIN["정책·계산 규칙<br/>backend/app/domain"]
    SERVICE --> INFRA["DB·외부 연계<br/>backend/app/infrastructure"]
    INFRA --> DB[("PostgreSQL / PostGIS")]
    INFRA --> EXT["KOMSCO · NAVER Maps · LLM Gateway"]
    WORKER["계산 워커<br/>backend/app/worker.py"] --> SERVICE
```

의존성은 원칙적으로 왼쪽에서 오른쪽으로만 흐른다.

- `domain`은 HTTP, DB, 외부 API를 알지 못한다. 동일 입력과 동일 정책이면 항상 같은 결과를 내야 한다.
- `services`는 여러 도메인 연산과 저장 작업을 하나의 업무 흐름으로 묶는다.
- `infrastructure`는 SQLAlchemy 모델, 세션, 공공데이터 변환처럼 기술 세부사항을 감싼다.
- `api`는 인증·입력 검증·응답 조립만 담당하고 정책 금액을 직접 계산하지 않는다.
- 프론트엔드는 서버가 확정한 카드 코드와 금액을 표시한다. 화면에서 혜택 금액을 새로 만들지 않는다.

## 2. 가장 먼저 읽을 파일

| 순서 | 파일 | 확인할 내용 |
|---:|---|---|
| 1 | `backend/app/domain/types.py` | 거래 이벤트, 카드 정책, 계산 결과의 공통 언어 |
| 2 | `backend/app/domain/engine.py` | 조건 판정, 한도 적용, 중복 혜택 방지, 추천 정렬 |
| 3 | `backend/app/services/calculations.py` | 이벤트 수신부터 계산원장·Outbox·감사기록 저장까지의 한 트랜잭션 |
| 4 | `backend/app/infrastructure/models.py` | 변경 이력 원장과 현재 상태 조회 모델의 차이 |
| 5 | `backend/app/api/router.py` | 외부에 공개되는 업무 흐름과 응답 조립 |
| 6 | `frontend/src/lib/types.ts` | 백엔드 응답과 화면 사이의 계약 |
| 7 | `frontend/src/app/workspace/return/page.tsx` | 로그인 후 첫 화면과 주요 이동 경로 |
| 8 | `frontend/src/app/workspace/replay/[transactionId]/page.tsx` | 건별 혜택 설명과 발급 이동 흐름 |

## 3. 결제 한 건의 처리 흐름

```mermaid
sequenceDiagram
    participant Source as 결제 이벤트 송신처
    participant API as payment-events API
    participant Service as calculations
    participant Engine as BenefitEngine
    participant DB as PostgreSQL
    participant Worker as Outbox worker

    Source->>API: 서명 + 중복방지키 + 승인/취소/정정
    API->>API: 서명·시간·입력 계약 검증
    API->>Service: ingest_and_calculate
    Service->>DB: 기존 중복방지키 조회
    alt 이미 처리한 요청
        DB-->>Service: 기존 거래·계산 결과
        Service-->>API: 같은 업무 결과 반환
    else 새 요청
        Service->>DB: 수신 원장과 현재 상태 기록
        Service->>Engine: 거래시점 정책으로 후보 계산
        Engine-->>Service: 후보·근거·정책 해시
        Service->>DB: 계산원장 + Outbox + 감사기록
        Service->>DB: 한 번에 commit
        Worker->>DB: 미발행 Outbox 잠금 조회
        Worker->>DB: 후속 처리 상태 기록
    end
```

이 흐름에서 가장 중요한 경계는 `ingest_and_calculate()`의 마지막 `commit`이다. 거래 원장만 저장되고 후속 메시지가 사라지는 일을 막기 위해 계산 결과, Outbox, 감사기록을 같은 DB 트랜잭션에 포함한다.

## 4. 반드시 유지할 금융 정합성 규칙

### 금액과 시간

- 모든 KRW 금액은 정수로 저장한다. 할인율 계산 중간값은 `Decimal`을 사용하고 원 단위에서 내림한다.
- 서버 시간은 UTC로 저장한다. 고객 화면, 기준월, 활동 시간대는 `Asia/Seoul`에서 해석한다.
- 화면에서 금액을 다시 계산하지 않는다. 프론트엔드의 숫자 포맷 함수는 표시 형식만 바꾼다.

### 승인·취소·정정

- `payment_transaction_events`는 받은 이벤트를 덮어쓰지 않는 원장이다.
- 취소·정정은 원승인 식별자를 참조하는 별도 이벤트다.
- `payment_transactions_current`는 조회 성능을 위한 현재 상태 투영이며 원장을 대체하지 않는다.
- 취소·정정 이벤트는 신규 카드 추천을 만들지 않고 기존 효과를 반대로 반영한다.

### 중복 요청과 재처리

- 같은 `X-Idempotency-Key`는 같은 업무 결과를 돌려준다.
- Outbox 전달은 여러 번 시도될 수 있으므로 후속 처리도 같은 메시지를 다시 받아도 안전해야 한다.
- 워커는 PostgreSQL에서 `FOR UPDATE SKIP LOCKED`로 작업을 나눠 가져간다.
- 실패는 지수형 대기 후 다시 시도하고, 반복 실패는 운영 확인 대상으로 분리한다.

### 정책과 AI

- 혜택 금액과 카드 순위의 원천은 `BenefitEngine`과 검수된 정책 스냅샷이다.
- LLM은 허용된 소비 활동 중 하나를 고르거나 자연어 의도를 구조화할 수 있지만, 카드·가맹점·금액·정책을 새로 만들 수 없다.
- LLM 응답은 JSON Schema와 허용 목록을 모두 통과해야 하며, 오류·시간초과 시 로컬 모델로 즉시 전환한다.
- 타사 카드 상품은 고객이 사용한 결제수단을 설명하는 용도다. 타사 혜택을 추정하거나 추천 후보로 사용하지 않는다.

## 5. 백엔드 패키지별 책임

### `core`

환경설정과 서명 검증처럼 모든 업무에서 공통으로 쓰는 기반 코드다. 비밀값은 `SecretStr`로 받고 로그나 응답에 노출하지 않는다.

### `domain`

- `catalog.py`: 검수된 KB국민카드 정책 JSON을 읽고 스냅샷 해시를 만든다.
- `comparison_catalog.py`: 고객 거래에 표시할 타사 카드 식별정보만 제공한다.
- `engine.py`: 외부 상태가 없는 결정론적 계산기다.
- `cohorts.py`: 공인 통계에서 만든 비교 기준과 고객의 예상 위치를 계산한다.
- `merchant_taxonomy.py`: 서로 다른 가맹점 업종명을 화면의 공통 분류로 정규화한다.
- `types.py`: 계층 사이에서 공유하는 Pydantic 계약이다.

### `services`

- `calculations.py`: 결제 수신, 현재 상태 투영, 계산, 원장 저장을 조정한다.
- `synthetic_activity.py`: 서로 다른 네 명의 합성 고객이 지속적으로 소비하는 활동을 만든다.
- `llm_gateway.py`: 합성 활동 선택의 AI 경계와 안전한 폴백을 담당한다.
- `public_merchants.py`: 한국조폐공사 데이터를 기준일·지역 단위로 동기화한다.
- `outbox.py`: 저장이 끝난 후 필요한 후속 작업을 안전하게 처리한다.
- `coach.py`: 사용자가 입력한 소비 계획을 카드별로 배분한다.

### `infrastructure`

- `models.py`: DB 테이블과 제약조건을 선언한다.
- `db.py`: 요청별 비동기 세션 생명주기를 관리한다.
- `komsco.py`: 공공데이터 API의 요청·응답 차이를 내부 형식으로 흡수한다.

### `api`

`router.py`는 사용자 흐름 순서대로 장을 나눴다. 각 엔드포인트는 인증 후 서비스 호출과 응답 조립만 수행한다. 라우터 안에 정책 수식이나 외부 API 파싱을 추가하지 않는다.

## 6. 프론트엔드 구조

### 화면

- `app/page.tsx`: 제품 소개와 살펴보기 진입
- `app/login/page.tsx`: 시나리오 선택과 버튼 한 번으로 로그인
- `app/workspace/return`: 놓친 혜택 홈
- `app/workspace/replay/[transactionId]`: 거래별 혜택 근거
- `app/workspace/navigator`: 카드별 다음 달 혜택 조건
- `app/workspace/map`: 위치·업종별 보유 카드 안내
- `app/workspace/coach`: 예정 소비 배분
- `app/workspace/report/[ym]`: 월간 혜택과 비교 그룹

### 공통 요소

- `components/app-shell.tsx`: 모바일 헤더와 하단 탐색
- `components/card-visual.tsx`: 실제 카드 이미지와 안전한 대체 표현
- `components/merchant-map.tsx`: NAVER 지도 SDK, 정적 지도 폴백, 마커 생명주기
- `components/brand.tsx`: KB 브랜드와 스타프렌즈 표현
- `hooks/use-resource.ts`: 로딩·오류·재시도 상태가 있는 읽기 요청
- `lib/api.ts`: 인증 토큰과 모든 API 호출의 단일 진입점
- `lib/types.ts`: 서버 응답 타입
- `lib/location.ts`: GPS 좌표 검증과 KB국민은행 본점 폴백

## 7. 스타일 파일을 읽는 방법

`globals.css`는 화면에서 실제로 함께 재사용하는 디자인 토큰과 애니메이션이 많아 페이지별 CSS로 기계적으로 분리하지 않았다. 대신 다음 순서의 장 주석으로 찾을 수 있다.

1. 디자인 토큰과 공통 버튼
2. 소개 화면
3. 앱 공통 셸
4. 리턴 홈과 리플레이
5. 혜택 내비게이터
6. 지도
7. 소비 코치
8. 월간 리포트
9. 카드 상세·로그인·카드 목록
10. 반응형과 모션 감소

스타일을 추가할 때는 가장 가까운 장에 둔다. 새로운 화면의 규칙이 150줄 이상이거나 다른 화면과 선택자 충돌 가능성이 있으면 CSS Module로 분리한다.

## 8. 주석 작성 기준

이 저장소의 주석은 코드를 한국어로 다시 읽어주는 용도가 아니다.

- **남긴다:** 업무 규칙의 이유, 실패 시 동작, 보안 경계, 시간·금액 기준, 외부 시스템 제약, 상태 전이
- **남기지 않는다:** 변수 대입, 단순 반복문, JSX 태그 이름처럼 코드만 읽어도 알 수 있는 내용
- 구현이 바뀌면 주석도 같은 커밋에서 바꾼다.
- “임시”, “나중에” 같은 표현 대신 조건과 제거 기준을 구체적으로 적는다.

## 9. 변경 전 확인 목록

- 정책 계산을 바꿨다면 30종 Golden Test와 계산 해시 결정성을 확인했는가?
- 쓰기 흐름을 바꿨다면 중복 요청, 취소·정정, Outbox 동시 commit을 확인했는가?
- AI 연계를 바꿨다면 허용 목록과 로컬 폴백이 그대로 작동하는가?
- 지도 연계를 바꿨다면 GPS 거부, 데스크톱 부정확 좌표, SDK 인증 실패를 모두 확인했는가?
- UI를 바꿨다면 390px·430px·768px·데스크톱과 `prefers-reduced-motion`을 확인했는가?
- 로그와 오류 응답에 개인정보·API 키·서명 비밀값이 포함되지 않는가?
