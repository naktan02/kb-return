<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme-hero-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/readme-hero.svg" />
    <img src="docs/assets/readme-hero.svg" width="100%" alt="KB Re:Turn — 지난 결제의 아쉬움을, 다음 혜택으로." />
  </picture>
</p>

<h1 align="center">KB Re:Turn</h1>

<p align="center">
  <strong>지난 결제의 아쉬움을, 다음 혜택으로.</strong><br />
  지난 결제를 이해하고 다음에 쓸 KB국민카드까지 이어주는 AI 혜택 코치
</p>

<p align="center">
  <a href="https://kbreturn-aichallenge-demo.825722.xyz/">
    <img alt="Live service" src="https://img.shields.io/badge/LIVE-SERVICE-FFBC00?style=for-the-badge&amp;labelColor=262626" />
  </a>
  <img alt="KB card policies" src="https://img.shields.io/badge/KB_CARD_POLICIES-30-8D744A?style=for-the-badge" />
  <img alt="Backend" src="https://img.shields.io/badge/FastAPI-0B8F78?style=for-the-badge&amp;logo=fastapi&amp;logoColor=white" />
  <img alt="Frontend" src="https://img.shields.io/badge/Next.js_16-262626?style=for-the-badge&amp;logo=nextdotjs&amp;logoColor=white" />
  <img alt="License" src="https://img.shields.io/badge/CODE-MIT-60584C?style=for-the-badge" />
</p>

<p align="center">
  <a href="https://kbreturn-aichallenge-demo.825722.xyz/"><strong>서비스 열기</strong></a>
  &nbsp;·&nbsp;
  <a href="https://kbreturn-aichallenge-demo.825722.xyz/api/docs">API 문서</a>
  &nbsp;·&nbsp;
  <a href="docs/ARCHITECTURE.md">시스템 설계</a>
  &nbsp;·&nbsp;
  <a href="docs/DATA_SOURCES.md">데이터 출처</a>
  &nbsp;·&nbsp;
  <a href="docs/OPERATIONS.md">운영</a>
</p>

---

## 제품 한눈에 보기

KB Re:Turn은 타사 카드 결제에서 실제로 받은 혜택과 거래 당시 적용 가능한 KB국민카드 혜택을 같은 기준으로 확인합니다. 결과는 후회로 끝나지 않습니다. 보유 카드, 다음 달 혜택 조건, 주변 가맹점, 예정 소비를 연결해 **다음 결제에서 바로 쓸 수 있는 선택**으로 바꿉니다.

KB금융그룹의 공식 슬로건 **[“국민의 평생 금융파트너”](https://www.kbfg.com/kor/about/corporate/ci.htm)**가 말하는 동반자 관점을 제품 경험으로 이어갑니다. **Re:Turn**은 끝난 결제를 되돌린다는 뜻이 아니라, 지난 결제에서 얻은 이해가 다음 혜택으로 이어지는 전환을 뜻합니다.

> [!NOTE]
> 화면의 소비내역과 인물은 서비스 체험을 위해 만든 합성 데이터입니다. 실제 카드번호·계좌번호·CVC·비밀번호를 수집하지 않으며 카드 발급과 결제 승인을 직접 처리하지 않습니다.

### 고객이 얻는 답

| 궁금한 점 | Re:Turn이 제공하는 답 |
| --- | --- |
| 지난 결제에서 더 받을 수 있었나요? | 실제 수혜액과 거래시점 KB 혜택의 차이 |
| 지금 가진 카드 중 무엇을 쓰면 좋나요? | 가맹점·업종별 보유 KB카드 1순위 |
| 다음 달 혜택까지 얼마나 남았나요? | 카드별 이용금액과 다음 조건까지 남은 금액 |
| 앞으로 쓸 돈은 어떻게 나눌까요? | 입력한 예산 안에서 만드는 소비계획 |
| 나는 혜택을 잘 챙기고 있나요? | 공인 통계 기반 그룹 내 추정 위치 |

---

## 핵심 경험

| 화면 | 역할 |
| --- | --- |
| **리턴** | 최근 결제, 더 받을 수 있었던 혜택, 월간 흐름 확인 |
| **리플레이** | 적용 카드·금액·조건·제외 사유를 거래 단위로 확인 |
| **내비게이터** | 보유 카드별 이번 달 이용금액과 다음 달 혜택 조건 확인 |
| **지도** | GPS 또는 여의도 KB국민은행 본점 기준 주변 혜택처 탐색 |
| **AI 코치** | 자연어 예정 지출을 구조화하고 카드별 이용계획 제안 |
| **월간 리포트** | 혜택 포착률, 공개 통계 기반 그룹 비교, 스타프렌즈 피드백 |
| **카드 상세** | 최근 소비 기준 예상 혜택과 **발급하러 가기** 연결 |

연령·성별·직업·취향이 다른 네 명의 소비활동 시나리오를 선택할 수 있습니다. 워커가 승인 이벤트를 이어서 만들고, 리플레이와 월간 지표가 같은 계산 흐름으로 갱신됩니다.

### 한 번의 이용 흐름

```mermaid
flowchart LR
  A["살펴보러 가기"] --> B["소비활동 선택"]
  B --> C["최근 결제 확인"]
  C --> D["혜택 차이와 근거"]
  D --> E["보유 카드·주변 혜택처"]
  E --> F["AI 소비계획"]
  F --> G["카드 상세·발급하러 가기"]
```

1. 첫 화면에서 제품의 핵심 제안을 확인하고 바로 시작합니다.
2. 유진을 포함한 네 가지 소비활동 중 하나를 고릅니다.
3. 타사 카드 결제와 당시 KB국민카드 혜택의 차이를 엽니다.
4. 왜 이 금액이 나왔는지 전월 이용금액·월 한도·적용 조건을 확인합니다.
5. 다음 달 혜택 조건과 주변 매장에서 쓸 보유 카드를 알아봅니다.
6. 예정 지출을 입력해 예산 안에서 카드별 이용계획을 받습니다.
7. 평소 소비와 맞는 카드 한 장을 확인하고 공식 발급 채널로 이동합니다.

### 알림과 추천 피로도

건별 차이가 1,000원 이상이고 1년 고객 혜택이 연회비보다 충분할 때만 알림 후보가 됩니다. 6시간 간격, 하루 2회·주 5회 한도를 두며 숨기기, 7일 미루기, 추천 이유 확인을 제공합니다. 한 화면에는 가장 적합한 발급 연결 하나만 노출합니다.

---

## AI와 금융 계산의 경계

생성형 AI가 카드 정책이나 금액을 만들지 않습니다.

```mermaid
flowchart LR
  A["결제·예정 지출"] --> B["규칙 엔진"]
  B --> C["혜택·한도·추천 후보"]
  C --> D["AI 설명 계층"]
  D --> E["쉬운 안내와 다음 행동"]
  F["LLM 오류·시간초과"] --> G["로컬 해석기"]
  G --> E
```

- **규칙 엔진**: 전월 이용금액, 업종, 결제수단, 월 한도, 제외조건과 KRW 금액 확정
- **추천 모델**: 1년 고객 혜택, 이번 결제 적합도, 혜택 여유, 계산 신뢰도를 결합
- **생성형 AI**: 소비의도 구조화와 이미 계산된 결과의 자연어 설명
- **안전장치**: JSON Schema, 허용 카드 코드, 입력 예산 상한, 타임아웃 폴백
- **추적성**: 정책·모델·프롬프트·스키마 버전과 입출력 해시 저장

같은 입력과 같은 정책 버전은 항상 같은 결과를 만듭니다. 실제 수혜액이 없으면 임의로 0원을 넣지 않고 비교할 수 없다고 안내합니다.

### 추천 점수

추천 순위는 아래 네 신호를 합산하지만 혜택 금액에는 관여하지 않습니다.

| 신호 | 비중 | 판단 내용 |
| --- | ---: | --- |
| 1년 고객 혜택 | 35 | 월 한도와 연회비를 반영한 장기 이용가치 |
| 이번 결제 적합도 | 30 | 해당 거래에서 실제 적용되는 혜택 |
| 카드별 혜택 여유 | 20 | 같은 혜택을 이어서 받을 수 있는 여유 |
| 계산 신뢰도 | 15 | 정책 출처와 입력 정보의 완결성 |

점수가 높더라도 발급 중단 상품, 정책 출처가 부족한 상품, 연간 고객 혜택이 충분하지 않은 상품은 발급 연결에서 제외됩니다. 성별과 연령은 추천 점수에 사용하지 않습니다.

### 계산 예시

```text
결제금액         20,000원
실제 받은 혜택        0원
노리2 적용 혜택   2,000원
차이             2,000원
```

이 값은 단순히 `20,000 × 10%`로 끝나지 않습니다. 거래일의 정책 버전, 업종, KB Pay 여부, 전월 이용금액, 월 할인한도 잔액, 제외조건을 모두 통과한 규칙만 합산합니다. 계산 상세에는 적용·제외된 규칙과 한도 전후값을 함께 남깁니다.

---

## 시스템 구조

```mermaid
flowchart LR
  U["모바일·PC"] --> T["Cloudflare Tunnel"]
  T --> G["Nginx Gateway"]
  G --> W["Next.js Web"]
  G --> A["FastAPI API"]
  A --> P[("PostgreSQL + PostGIS")]
  A --> R[("Redis")]
  A --> O["Outbox"]
  O --> K["Worker"]
  K --> P
  K --> D["한국조폐공사 API"]
  A -. "의도 구조화" .-> L["승인된 LLM Gateway"]
```

주문성 데이터와 후속 작업 메시지는 같은 PostgreSQL 트랜잭션에 기록합니다. 워커가 중단돼도 Outbox의 미처리 작업을 다시 가져오며, Inbox와 업무키가 중복 결과를 막습니다. 취소·정정은 원승인을 참조하는 새 이벤트로 쌓고 기존 계산 결과를 덮어쓰지 않습니다.

자세한 이벤트 흐름, API 계약, 보안 경계는 [아키텍처 문서](docs/ARCHITECTURE.md)에 모았습니다.

### 주요 데이터 영역

| 영역 | 역할 |
| --- | --- |
| 결제 이벤트 | 승인·취소·정정 원문과 현재상태 |
| 카드 정책 | 상품, 정책 버전, 혜택 규칙, 월 한도 |
| 계산 결과 | 실행 단위 결과, 규칙별 근거, 입력·출력 해시 |
| 추천 | 후보와 점수, 노출·열람·수락·발급 이동 |
| 월간 지표 | 혜택 포착률, 전월 비교, 공개 통계 기반 그룹 |
| 메시지 | Inbox 중복 방지, Outbox 후속 작업 |
| 운영 기록 | 상태 확인, 오류 격리, 감사 이벤트 |

### 공개 API

| Method | Endpoint | 제공 내용 |
| --- | --- | --- |
| `POST` | `/api/v1/demo/session` | 선택한 소비활동으로 시작 |
| `GET` | `/api/v1/user/replays` | 결제별 혜택 목록 |
| `GET` | `/api/v1/user/replays/{id}` | 금액·정책·한도 근거 |
| `GET` | `/api/v1/user/navigator` | 카드별 이용 현황 |
| `GET` | `/api/v1/user/merchant-map/places/{id}/recommendations` | 가맹점별 보유 카드 |
| `POST` | `/api/v1/user/coach/plans` | 예정 소비 배분 |
| `GET` | `/api/v1/user/reports/monthly/{ym}` | 월간 혜택 리포트 |
| `GET` | `/api/v1/user/event-stream` | 새 계산 결과 SSE |

응답에는 `request_id`와 계산·정책 버전을 포함합니다. 오류는 RFC 7807 형식으로 통일하며 전체 계약은 [실서비스 OpenAPI](https://kbreturn-aichallenge-demo.825722.xyz/api/docs)에서 확인할 수 있습니다.

---

## 기술 구성

| 영역 | 기술 |
| --- | --- |
| Web | Next.js 16, React 19, TypeScript, Motion, Zustand, Naver Maps |
| API | Python 3.12, FastAPI, Pydantic, SQLAlchemy 2 |
| Data | PostgreSQL, PostGIS, Redis, Alembic |
| AI | OpenAI 호환 게이트웨이, JSON Schema, 결정론적 폴백 |
| Delivery | Docker Compose, Nginx, Cloudflare Tunnel, SHA 릴리스 |
| Quality | Pytest, Ruff, Vitest, TypeScript, Playwright |

### 정책과 데이터

- KB국민카드 **신용 20종·체크 10종**을 버전 관리 시드로 적재
- 타사 카드는 실제 결제수단 표시와 실제 수혜액 비교에만 사용
- 한국조폐공사 카드 가맹점 V3와 기존 가맹점 원장을 표준 업종으로 정규화
- 네이버 지도에서 카페·편의점·마트·음식점 등 카테고리별 탐색
- 정부·공인기관 통계를 결합해 연령·성별·전체 그룹 내 추정 위치 제공

출처, 기준일, 필드 매핑과 개인정보 최소화 기준은 [데이터 문서](docs/DATA_SOURCES.md)를 따릅니다.

### 금융 정합성

| 위험 | 대응 |
| --- | --- |
| 같은 승인 반복 수신 | 두 업무키와 Inbox 유일 제약으로 기존 결과 반환 |
| DB 저장 후 메시지 발행 실패 | 같은 트랜잭션에 Outbox를 기록하고 워커가 재시도 |
| 취소가 승인보다 먼저 도착 | 원승인 연결 재시도 후 처리 대기 |
| 정책이 나중에 정정됨 | 기준시점 정책으로 새 계산 실행을 추가 |
| 워커가 처리 중 종료 | 잠금 만료 후 미처리 작업 재개 |
| LLM 응답이 계약을 위반 | 폐기 후 로컬 해석기로 전환 |
| 사용자 간 데이터 노출 | JWT 사용자 범위와 PostgreSQL RLS 이중 제한 |

### 공공데이터 지도

한국조폐공사 카드 가맹점 V3 응답을 가맹점명·주소·업종·좌표로 정규화합니다. 전화번호는 마스킹하고 사업자번호는 저장하지 않습니다. GPS를 사용할 수 없으면 여의도 KB국민은행 본점을 기준으로 보여주며, PC 위치는 정확하지 않을 수 있음을 화면에서 안내합니다.

지도 추천은 새 카드 발급 추천과 분리합니다. 매장을 누르면 사용자가 가진 KB국민카드만 비교해 그 자리에서 혜택이 가장 큰 카드 한 장을 보여줍니다.

---

## 로컬 실행

### 준비

- Docker Engine과 Docker Compose
- 또는 Python 3.12+, Node.js 22+
- 회사 WOFF 폰트는 선택 사항이며 Git에 포함하지 않음

```bash
cp .env.example .env
docker compose up --build
```

- Web: `http://localhost:18080`
- API: `http://localhost:18080/api/docs`
- Live: `http://localhost:18080/health/live`
- Ready: `http://localhost:18080/health/ready`

### 개발·검증

```bash
make install
make lint
make test

cd frontend && npm run build
```

비밀값은 `.env`에만 둡니다. KOMSCO 인증키, Naver Client Secret, HMAC 비밀값, LLM 키는 커밋하거나 로그에 출력하지 않습니다.

---

## 품질 기준

- 30종 정책의 정상·실적 미달·한도 소진·제외업종·취소·경계일 검증
- 중복 승인, 지연 취소, 부분취소, 재승인, 월 경계 검증
- 추천 후보는 `KB-` 상품 코드만 허용
- KRW는 정수 또는 Decimal만 사용하고 부동소수점 금지
- JWT 사용자 범위와 PostgreSQL RLS 이중 격리
- 키보드 탐색, 최소 44px 터치 영역, `prefers-reduced-motion` 지원
- 배포 커밋 SHA와 `/health/ready` 버전 일치

### 테스트 범위

| 구분 | 확인 내용 |
| --- | --- |
| 정책 Golden Test | 30종 정상, 실적 미달, 한도 소진, 제외조건 |
| 이벤트 | 중복, 지연, 역순 취소, 부분취소, 재승인, 월 경계 |
| AI | 스키마 위반, 정책 외 카드, 예산 초과, 프롬프트 인젝션 |
| 보안 | HMAC 위변조, 만료 요청, 사용자 범위, 비밀 로그 |
| UI | 390×844, 430×932, 768px, 데스크톱, reduced-motion |
| 운영 | 상태 점검, 워커 재처리, LLM 폴백, 백업·롤백 |

현재 기준 검증 명령은 백엔드 152개 테스트, 프론트 15개 테스트, Ruff, TypeScript와 Next.js 프로덕션 빌드를 실행합니다. 숫자 배지는 마지막 검증 결과와 함께 갱신합니다.

### 서비스에서 확인하기

- [KB Re:Turn 열기](https://kbreturn-aichallenge-demo.825722.xyz/)
- [API 문서 열기](https://kbreturn-aichallenge-demo.825722.xyz/api/docs)
- [서비스 준비상태 확인](https://kbreturn-aichallenge-demo.825722.xyz/health/ready)

---

## 문서

문서는 실제 개발·운영 책임 단위에 맞춰 네 개로 유지합니다.

| 문서 | 포함 내용 |
| --- | --- |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | 도메인 경계, 이벤트 처리, AI, API, 보안 |
| [DATA_SOURCES.md](docs/DATA_SOURCES.md) | 카드 정책, 공공데이터, 지도, 통계 출처 |
| [OPERATIONS.md](docs/OPERATIONS.md) | 배포, 상태 점검, 백업, 롤백 |
| [SUBMISSION.md](docs/SUBMISSION.md) | 문제정의, 제품 범위, 평가 근거, 발표 흐름 |

---

## 권리와 고지

- 소스 코드는 [MIT License](LICENSE)를 따릅니다.
- KB CI·스타프렌즈·카드 이미지·회사 폰트는 KB금융그룹 및 관계사의 권리 자산이며, 본 프로젝트의 허가된 용도 안에서만 사용합니다.
- 회사 WOFF/WOFF2는 런타임에서만 읽고 `.gitignore`로 저장소 업로드를 차단합니다.
- 제3자 데이터와 자산의 출처 및 사용 범위는 [NOTICE.md](NOTICE.md)에 정리했습니다.

<p align="center">
  <strong>혜택의 다음 순간까지, KB Re:Turn.</strong><br />
  ⓒ The 8th Future Finance A.I. Challenge | All Rights Reserved
</p>
