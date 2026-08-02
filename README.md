<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme-hero-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/readme-hero.svg" />
    <img src="docs/assets/readme-hero.svg" width="100%" alt="KB Re:Turn — 놓친 혜택을 확인하고 다음 결제부터 더 챙겨요." />
  </picture>
</p>

<h1 align="center">KB Re:Turn</h1>

<p align="center">
  <strong>놓친 혜택은 정확히 확인하고, 다음 결제는 더 알맞은 KB국민카드로.</strong><br />
  지난 결제부터 다음 달 카드 이용금액, 주변 가맹점, 월간 금융습관까지 하나의 흐름으로 이어집니다.
</p>

<p align="center">
  <a href="https://kbreturn-aichallenge-demo.825722.xyz/"><strong>서비스 열기</strong></a>
  &nbsp;·&nbsp;
  <a href="https://kbreturn-aichallenge-demo.825722.xyz/api/docs">API 문서</a>
  &nbsp;·&nbsp;
  <a href="#3-고객-경험">고객 경험</a>
  &nbsp;·&nbsp;
  <a href="#7-시스템-설계와-핵심-흐름">시스템 구조</a>
  &nbsp;·&nbsp;
  <a href="docs/ARCHITECTURE.md">프로젝트 문서</a>
</p>

**KB Re:Turn**은 고객의 결제내역과 실제 받은 혜택을 확인해, 같은 결제를 KB국민카드로 했다면 받을 수 있었던 혜택을 계산하는 모바일 금융습관 서비스입니다. 한 번의 큰 할인만 보여주지 않습니다. 전월 이용실적, 월 한도, 연회비, 평소 소비와의 적합도를 함께 살펴 **다음에도 꾸준히 쓰기 좋은 카드**를 안내합니다.

- **서비스 체험**: [https://kbreturn-aichallenge-demo.825722.xyz/](https://kbreturn-aichallenge-demo.825722.xyz/)
- **API 문서**: [https://kbreturn-aichallenge-demo.825722.xyz/api/docs](https://kbreturn-aichallenge-demo.825722.xyz/api/docs)
- **상태 확인**: [`/health/live`](https://kbreturn-aichallenge-demo.825722.xyz/health/live) · [`/health/ready`](https://kbreturn-aichallenge-demo.825722.xyz/health/ready)

> [!IMPORTANT]
> 이 저장소는 **KB AI Challenge 2026 서비스 체험용 합성 소비내역**을 사용합니다. 실제 카드번호·계좌번호·CVC·비밀번호를 수집하지 않으며 실제 카드 발급이나 결제 승인을 처리하지 않습니다.

---

## 목차

1. [한눈에 이해하기](#1-한눈에-이해하기)
2. [문제와 해결 방식](#2-문제와-해결-방식)
3. [고객 경험](#3-고객-경험)
4. [AI가 하는 일](#4-ai가-하는-일)
5. [혜택 계산 원칙](#5-혜택-계산-원칙)
6. [기술 아키텍처](#6-기술-아키텍처-tech-stack--architecture)
7. [시스템 설계와 핵심 흐름](#7-시스템-설계와-핵심-흐름)
8. [데이터 모델과 API](#8-데이터-모델과-api)
9. [데이터 출처 및 컴플라이언스](#9-데이터-출처-및-컴플라이언스-data-sources--compliance)
10. [보안과 금융 정합성](#10-보안과-금융-정합성)
11. [오픈소스·폰트·브랜드 권리](#11-오픈소스폰트브랜드-권리)
12. [프로젝트 문서](#12-프로젝트-문서)

---

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/readme-part-01-dark.svg">
  <img src="./docs/assets/readme-part-01.svg" width="100%" alt="PART 01 제품과 고객 가치 — 문제 정의, 핵심 기능, 기대 효과">
</picture>

## 1. 한눈에 이해하기

### 고객에게 제공하는 가치

| 고객의 질문 | KB Re:Turn의 답 |
| --- | --- |
| 지난 결제에서 혜택을 얼마나 놓쳤나요? | 실제 받은 혜택과 당시 적용 가능한 KB 혜택의 차이를 원 단위로 보여줍니다. |
| 왜 이 카드가 추천됐나요? | 적용된 조건, 적용되지 않은 이유, 월 한도 전후값을 순서대로 설명합니다. |
| 다음에는 어떤 카드를 써야 하나요? | 보유 KB카드 중 해당 가맹점에서 혜택이 가장 큰 카드를 지도에서 알려줍니다. |
| 다음 달 혜택을 받으려면 얼마나 더 이용해야 하나요? | 카드별 이번 달 이용금액과 필요한 금액을 보여줍니다. |
| 내 혜택 이용 수준은 어느 정도인가요? | 공개 카드 소비 통계로 구성한 연령·성별·전체 그룹과 비교해 추정 위치를 보여줍니다. |
| 새 카드를 발급할 가치가 있나요? | 월 한도와 연회비를 반영한 1년 고객 혜택이 충분할 때만 발급 연결을 보여줍니다. |

### 회사에 제공하는 가치

| 목표 | 제품 안의 연결점 |
| --- | --- |
| KB국민카드 신규 가입 확대 | 실제 결제 맥락에서 가장 설명력 높은 카드 한 종만 발급 연결 |
| 주 사용카드 전환 | 다음 달 혜택 조건과 가맹점별 보유카드 우선순위 안내 |
| 이용 지속률 개선 | 단건 할인보다 1년 고객 혜택과 카드별 이용 여유를 함께 평가 |
| 추천 피로도 감소 | 노출·열람·숨김·수락·발급 연결 이벤트를 분리 측정 |
| 신뢰 확보 | 공식 혜택 출처, 계산 순서, 적용·제외 이유 공개 |

### 서비스 경계

**포함**

- KB국민 신용·체크카드 30종의 버전 관리형 혜택 계산
- 타사 카드 결제의 실제 수혜액 비교
- 가맹점 지도, 실적 내비게이터, 자연어 소비 코치
- 공개 통계 기반 혜택 위치 추정
- 설명 가능한 AI 추천 점수와 발급 연결

**포함하지 않음**

- 실제 마이데이터 또는 카드망 직접 연결
- PAN·CVC·계좌번호 저장
- 실제 카드 신청서 작성 또는 심사
- 타사 카드 혜택의 임의 추정
- 생성형 AI가 만든 카드 조건이나 혜택 금액

---

## 2. 문제와 해결 방식

### 문제 1 — 혜택은 결제 후에야 놓친 것을 알게 됩니다

카드 혜택은 업종, 가맹점, 간편결제 여부, 전월 이용실적, 건당 최소금액, 월 할인한도가 동시에 작동합니다. 고객이 상품설명서를 외우고 매번 계산하기는 어렵습니다.

**해결:** 결제 이벤트가 들어오면 거래 당시 유효한 KB국민카드 혜택을 같은 조건으로 계산하고, 실제 받은 혜택과의 차이를 보여줍니다.

### 문제 2 — “추천”은 많지만 금액 근거가 불분명합니다

유사 고객이나 인기 순위만으로 카드를 추천하면 해당 고객의 월 한도와 이용실적을 반영하지 못합니다.

**해결:** 추천 금액은 규칙 계산기가 확정합니다. AI 추천 적합도는 결과를 바꾸지 않고 1년 혜택, 이번 결제 적합도, 카드별 혜택 여유, 계산 신뢰도를 설명합니다.

### 문제 3 — 큰 할인 한 번이 좋은 카드 발급으로 이어지지는 않습니다

한 건의 할인만 보고 발급하면 연회비, 월 한도, 평소 사용 빈도 때문에 실제 장기 혜택이 작을 수 있습니다.

**해결:** 월 한도를 넘겨 1년 혜택을 확대하지 않고, 연회비를 뺀 고객 혜택과 AI 적합도가 기준을 넘을 때만 **발급하러 가기**를 제공합니다.

### 문제 4 — 서비스 체험에는 실제 회원 통계가 없습니다

합성 데이터로 “실제 회원 중 상위 N%”라고 표현하면 근거가 맞지 않습니다.

**해결:** 경기도·인천광역시의 성별·연령별 카드 소비 공개데이터, 여신금융협회 이용실적, 한국은행 지급결제보고서를 조합해 비교 그룹을 만들고 **공개 통계 기반 추정 위치**라고 명시합니다.

---

## 3. 고객 경험

### 화면 흐름

| 경로 | 고객이 보는 것 | 핵심 행동 |
| --- | --- | --- |
| `/` | 제품 가치, 자동 순환 결제 장면, 지도 혜택 장면 | **살펴보러 가기** |
| `/login` | 개인정보 없는 소비 흐름과 스타프렌즈 | **로그인 하기** |
| `/workspace/return` | 이번 달 놓친 혜택, 최근 결제, 지속 소비 흐름 | 최근 혜택 열기 |
| `/workspace/replay/[id]` | 건별 혜택 차이, AI 적합도, 계산 순서 | 혜택 상세 또는 발급 연결 |
| `/workspace/navigator` | 다음 달 혜택에 필요한 카드별 이용금액 | 주로 이용할 카드 확인 |
| `/workspace/map` | GPS 주변 가맹점과 보유카드 추천 | 가맹점 선택 |
| `/workspace/coach` | 자연어 지출 계획과 카드별 결제 순서 | 계획 적용 |
| `/workspace/report/[ym]` | 월간 혜택률, 공개통계 추정 위치, 캐릭터 보상 | 리포트 확인 |
| `/workspace/cards` | 확장 가능한 KB국민카드 카탈로그 | 카드 상세 |

---

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/readme-part-02-dark.svg">
  <img src="./docs/assets/readme-part-02.svg" width="100%" alt="PART 02 AI 추천과 판단 구조 — 추천 알고리즘, 공개통계, 생성형 AI">
</picture>

## 4. AI가 하는 일

KB Re:Turn은 “모든 것을 LLM에 맡기는 서비스”가 아닙니다. AI가 강한 일과 금융 계산기가 반드시 맡아야 하는 일을 분리합니다.

### 4.1 네 계층의 AI

| 계층 | 기술 | 하는 일 | 금액 변경 권한 |
| --- | --- | --- | --- |
| 혜택 계산 | 정수 KRW·`Decimal` 규칙 계산기 | 실적, 업종, 한도, 제외조건 적용 | **있음 — 유일한 확정 계층** |
| 설명 가능한 추천 | 다요인 가중 점수 | 장기 이용가치와 추천 이유 평가 | 없음 |
| 공개통계 추정 | 공개 소비 바구니 + 혜택 재계산 | 연령·성별·전체 그룹 대비 위치 추정 | 없음 |
| 생성형 AI | OpenAI 호환 LLM + strict JSON Schema | 질문의 소비 항목 해석, 쉬운 설명, 봇 활동 선택 | 없음 |

### 4.2 설명 가능한 AI 추천 점수

알고리즘 버전: `benefit-fit-2026.07.29.1`

> **AI 적합도** = `0.35L + 0.30T + 0.20H + 0.15C`

| 기호 | 신호 | 가중치 | 고객에게 보여주는 근거 |
| --- | --- | ---: | --- |
| `L` | 1년 고객 혜택 | 35% | 월 한도와 연회비를 반영한 예상 혜택 |
| `T` | 이번 결제 적합도 | 30% | 이 거래에서 실제 적용 가능한 혜택 |
| `H` | 카드별 혜택 여유 | 20% | 해당 혜택의 월 한도 안에서 남은 이용 여유 |
| `C` | 계산 신뢰도 | 15% | 공식 혜택 조건과 입력 정보의 완결성 |

**발급 연결 기준**

```text
AI 적합도 ≥ 70점
AND
1년 고객 혜택 ≥ max(30,000원, 연회비 × 2)
```

점수는 발급 연결 여부와 설명에 사용되며 계산된 혜택 금액을 수정하지 않습니다.

### 4.3 공개 통계 기반 추정 위치

알고리즘 버전: `public-benchmark-2026.07.29.3`

1. 공개데이터에서 성별·연령별·업종별 카드 소비 비중을 읽습니다.
2. 경기도가 공표한 10,825개 집계행을 관측 기반으로 사용합니다.
3. 인천광역시 금융통계, 여신금융협회 이용실적, 한국은행 지급결제보고서로 소비 구조와 전체 규모를 교차확인합니다.
4. 버전이 고정된 KB국민카드 30종 혜택을 공식 집계의 업종별 소비 비중에 적용합니다.
5. 체험 프로필의 혜택 포착률을 공인 통계로 보정한 비교 분포와 비교합니다.
6. **20대 그룹**, **여성 그룹**, **전체 그룹**의 추정 위치를 보여줍니다.

집계행 수를 가상의 사용자 수로 확대하지 않습니다. 특정 개인의 소비내역을 복원하거나 저장하지 않으며, 그룹별 분포 요약값만 사용합니다.

화면에는 다음을 반드시 함께 표시합니다.

- `공개 통계 기반`
- `공식 통계 집계행 10,825개 활용`
- `추정 위치`
- `실회원 순위가 아님`
- 사용한 공개데이터 링크

### 4.4 생성형 AI 안전경계

- 응답은 JSON Schema를 통과해야 합니다.
- 서버가 제공하지 않은 카드 코드와 가맹점을 선택할 수 없습니다.
- 혜택 금액, 월 한도, 실적 구간을 만들거나 수정할 수 없습니다.
- 시간 초과·스키마 오류·허용 범위 밖 응답은 로컬 해석기로 전환합니다.
- 모델명, 프롬프트 버전, 스키마 버전, 신뢰도, 전환 여부를 실행 이력에 기록합니다.

---

## 5. 혜택 계산 원칙

### 거래 한 건의 계산

```text
놓친 혜택 = max(0, KB카드 적용 혜택 - 실제 받은 혜택)
```

- 실제 받은 혜택이 없으면 `0원`으로 추정하지 않고 **비교할 수 없음**으로 처리합니다.
- 타사 카드는 고객의 원 결제수단을 설명하기 위한 비교 정보로만 사용합니다.
- 추천 후보는 `recommendation_eligible=true`인 KB국민카드만 허용합니다.
- 금액은 KRW 최소단위 정수 또는 `Decimal`만 사용합니다.
- 같은 혜택 그룹의 중복 적용을 막고 가장 큰 하나만 적용합니다.
- 취소·정정은 원승인을 참조하는 반대 이벤트로 기록합니다.

### 1년 고객 혜택

기존의 `이번 혜택 × 월 이용횟수 × 12` 방식은 월 할인한도를 넘길 수 있습니다. Re:Turn은 각 혜택별 월 예상값을 먼저 한도로 제한합니다.

```text
혜택별 월 예상값 = min(건당 혜택 × 월 이용빈도, 월 할인한도)
1년 고객 혜택 = max(0, 혜택별 월 예상값 합계 × 12 - 연회비)
```

### 혜택 조건 버전

각 카드에는 다음 정보가 함께 저장됩니다.

- 기준 버전과 적용 시작일
- 신용·체크 구분과 연회비
- 전월 이용실적 구간
- 업종·가맹점·결제수단 조건
- 건당 최소금액
- 할인·적립률, 월 한도
- 실적·혜택 제외조건
- 공식 상품 URL, 확인일, 원문 해시

런타임 웹 수집으로 카드 조건을 자동 변경하지 않습니다. 출처 확인 → 시드 수정 → Golden Test → 이중검수 → 새 정책 버전 반영 순서로만 변경합니다.

---

## 6. 기술 아키텍처 (Tech Stack & Architecture)

KB Re:Turn은 금융 서비스가 요구하는 **데이터 무결성**과 고객 중심의 **개인화 경험**을 함께 구현하기 위해, 사용자 화면·금융 계산·AI·데이터·외부 연동의 책임을 분리한 모듈형 웹 아키텍처를 채택했습니다. 기술의 수보다 각 계층이 어디까지 책임지고 무엇을 변경할 수 없는지를 명확히 하는 데 초점을 맞췄습니다.

### 6.1 핵심 기술 스택 및 채택 사유

| 분류 | 적용 기술 | 채택 사유와 실제 역할 |
| --- | --- | --- |
| **Frontend** | Next.js 16, React 19, TypeScript 5.9 | App Router 기반의 모바일 화면 흐름과 공통 셸을 구성하고, API 응답과 금융 화면의 타입 불일치를 개발 단계에서 차단 |
| **UI·UX** | Tailwind CSS 4, CSS Design Tokens, Motion 12 | KB 브랜드 색상·간격·타이포그래피를 일관되게 적용하고, `reduced-motion`을 고려한 화면 전환과 데이터 모션 구현 |
| **LBS·지도** | NAVER Maps JavaScript API v3, Static Map API, 버전 고정 가맹점 타일 원장 | GPS 주변 가맹점을 지도·목록으로 탐색하고, SDK 인증 실패 시 서버 정적 지도로 화면을 유지 |
| **금융 계산** | Python 3.12, 정형 룰 엔진 | 전월 실적·업종·한도·제외조건을 원 단위 정수로 계산하고 동일 입력에 같은 결과 제공 |
| **Backend API** | FastAPI 0.116, Pydantic 2.11 | 비동기 API 처리와 요청·응답 스키마 검증, OpenAPI 계약 제공 |
| **Data** | PostgreSQL 16, SQLAlchemy 2, Alembic | 결제·정책·계산 결과를 트랜잭션으로 보존하고 스키마 변경 이력과 사용자 데이터 분리 관리 |
| **AI·Integration** | NVIDIA NIM API, HTTPX, KOMSCO Open API | 자연어 의도 분석과 공공 가맹점 데이터 연계, 타임아웃·응답 형식·허용 범위를 서버에서 재검증 |
| **Event Processing** | Transactional Outbox, 독립 Worker | 결제 수신과 후속 계산 작업을 같은 DB 트랜잭션에 기록하고 실패 작업을 제한적으로 다시 처리 |
| **Runtime** | Docker Compose, Nginx | Web·API·Worker·DB를 분리 실행하고 단일 Gateway를 통해 동일 출처로 서비스 제공 |
| **Quality** | Pytest, Vitest, Playwright, Ruff, TypeScript | 금융 규칙·API 계약·UI 흐름·정적 타입을 계층별로 검증 |

### 6.2 저장소 디렉터리 구조

헥사고날 아키텍처의 책임 분리 원칙을 필요한 범위에서 적용했습니다. 금융 규칙은 `domain`에 두고, DB·외부 API 같은 기술 의존성은 `infrastructure`와 `services`에서 연결하여 핵심 계산이 특정 프레임워크에 종속되지 않도록 구성했습니다.

```text
.
├─ backend/
│  ├─ app/
│  │  ├─ api/                 # HTTP 계약, 인증·세션 의존성
│  │  ├─ core/                # 실행 설정과 보안 정책
│  │  ├─ data/                # 검수된 카드 정책과 공식 상품 스냅샷
│  │  ├─ domain/              # 혜택 룰 엔진, XAI 점수, 공개통계 추정
│  │  ├─ infrastructure/      # DB 모델과 공공데이터·외부 API 어댑터
│  │  ├─ jobs/                # 공공 가맹점 데이터 동기화 작업
│  │  └─ services/            # 계산, AI 코치, 카드 진단, Outbox 조율
│  ├─ alembic/                # 데이터베이스 스키마 변경 이력
│  └─ tests/                  # 도메인·API·정합성 자동화 테스트
├─ frontend/
│  ├─ public/
│  │  ├─ brand/               # 허가된 KB·스타프렌즈 웹 자산
│  │  └─ cards/               # 카드 이미지 폴백 자산
│  └─ src/
│     ├─ app/                 # Next.js App Router 화면
│     ├─ components/          # 브랜드·카드·지도·공통 셸
│     ├─ hooks/               # API 리소스와 화면 상태 훅
│     └─ lib/                 # 타입·API·지도·위치·금액 포맷
└─ docs/                      # 아키텍처·데이터 출처·운영·제출 문서
```

---

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/readme-part-03-dark.svg">
  <img src="./docs/assets/readme-part-03.svg" width="100%" alt="PART 03 시스템 설계와 처리 흐름 — 데이터 모델과 처리 상태">
</picture>

## 7. 시스템 설계와 핵심 흐름

거래 수신부터 혜택 계산, 추천, 화면 반영까지 하나의 흐름으로 이어지며, 금액을 확정하는 규칙 계산과 추천을 설명하는 AI의 책임을 분리합니다.

### 7.1 핵심 도메인 모델

```mermaid
classDiagram
    class PaymentEventIn {
      +source_system: str
      +source_event_id: str
      +event_type: EventType
      +approval_id: str
      +amount_krw: int
      +actual_reward_krw: int?
    }
    class TransactionContext {
      +merchant_name: str
      +merchant_category: str
      +amount_krw: int
      +previous_month_spend_krw: int
      +cap_used_by_rule: dict
    }
    class CardPolicy {
      +code: str
      +annual_fee_krw: int
      +policy_version: str
      +recommendation_eligible: bool
    }
    class BenefitRule {
      +rate_bps: int
      +fixed_krw: int
      +monthly_cap_krw: int
      +minimum_previous_spend_krw: int
    }
    class BenefitEngine {
      +evaluate_card(card, tx) CandidateResult
      +rank(tx) CandidateResult[]
      +calculation_hash(tx, candidates)
    }
    class CandidateResult {
      +expected_benefit_krw: int
      +missed_benefit_krw: int?
      +annual_net_benefit_krw: int
      +intelligence: RecommendationIntelligence
    }
    class RecommendationIntelligence {
      +score: int
      +grade: str
      +ready_for_application: bool
      +signals: RecommendationSignal[]
    }
    class RuleTrace {
      +outcome: str
      +reason: str
      +cap_before_krw: int
      +cap_after_krw: int
    }

    PaymentEventIn --> TransactionContext : 정규화
    CardPolicy "1" *-- "1..*" BenefitRule
    BenefitEngine --> CardPolicy : 평가
    BenefitEngine --> TransactionContext : 입력
    BenefitEngine --> CandidateResult : 생성
    CandidateResult "1" *-- "1..*" RuleTrace
    CandidateResult "1" *-- "1" RecommendationIntelligence
```

`CardPolicy`와 `BenefitRule`은 기준일별 조건을 담고, `BenefitEngine`은 거래 당시 조건만 읽어 `CandidateResult`를 만듭니다. 추천 AI는 계산 결과를 입력으로 받을 뿐 혜택 금액을 수정하지 못합니다.

### 7.2 주요 모듈의 협업

```mermaid
flowchart LR
    Browser["사용자 화면"]
    Web["Next.js"]
    API["FastAPI"]
    Engine["혜택 계산·추천"]
    DB[("PostgreSQL + PostGIS")]
    Worker["비동기 작업"]
    Public["공공 가맹점 데이터"]
    Maps["NAVER Maps"]
    LLM["승인된 LLM"]

    Browser --> Web --> API
    Browser --> Maps
    API --> Engine --> DB
    Worker --> Engine
    Worker --> Public
    API -. 의도 구조화 .-> LLM
```

웹과 API는 같은 카드 정책과 계산 규칙을 사용합니다. 지도 표시가 어려운 상황에서도 가맹점 추천 목록은 별도로 확인할 수 있고, LLM이 응답하지 않으면 규칙 기반 해석기로 전환합니다.

### 7.3 결제 처리 상태

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> NORMALIZED: 입력 검증 완료
    NORMALIZED --> MATCHED: 가맹점·카드 식별
    MATCHED --> CALCULATED: 혜택 계산 완료
    CALCULATED --> NOTIFIED: 고객 안내 발행

    RECEIVED --> RETRYABLE_FAILED: 일시 오류
    NORMALIZED --> RETRYABLE_FAILED: DB·외부 일시 오류
    MATCHED --> TERMINAL_FAILED: 복구 불가능한 입력
    RETRYABLE_FAILED --> RECEIVED: 제한된 재처리
    TERMINAL_FAILED --> [*]
    NOTIFIED --> [*]
```

일시 장애는 `RETRYABLE_FAILED`에서 횟수와 간격을 제한해 다시 처리합니다. 서명 위조나 필수 식별자 누락처럼 입력 자체를 복구할 수 없는 경우만 `TERMINAL_FAILED`로 격리합니다.

### 7.4 승인 이벤트 처리 순서

```mermaid
sequenceDiagram
    autonumber
    participant Source as 결제 이벤트 소스
    participant API as FastAPI
    participant DB as PostgreSQL
    participant Engine as BenefitEngine
    participant Outbox as Outbox Worker
    participant Web as Next.js

    Source->>API: POST payment-events + HMAC + idempotency key
    API->>API: 서명·시각·스키마 확인
    API->>DB: Inbox 중복 확인
    alt 처음 받은 이벤트
        API->>DB: 이벤트 + 현재 상태 + 계산 작업 저장
        API->>Engine: TransactionContext
        Engine->>Engine: 30종 혜택·한도·1년 가치 계산
        Engine-->>API: 후보·근거·AI 적합도
        API->>DB: 계산 결과 + Outbox 저장 후 commit
        Outbox->>DB: 미발행 메시지 claim
        Outbox-->>Web: SSE 갱신 가능 상태
    else 이미 처리한 이벤트
        DB-->>API: 기존 계산 결과
    end
    API-->>Source: 같은 업무 결과
```

결제 이벤트와 외부 발행 메시지는 하나의 DB 커밋에 함께 저장합니다. 네트워크가 끊겨도 워커가 미발행 메시지를 다시 가져올 수 있고, 같은 이벤트가 재전송되면 기존 업무 결과를 반환합니다.

### 7.5 혜택 계산과 발급 연결 판단

```mermaid
flowchart TD
    Tx["거래금액 · 가맹점 · 결제수단<br/>실제 받은 혜택"]
    Policy["거래일에 유효한 KB카드 정책"]
    Eligible{"혜택 비교 가능?"}
    Rules["전월 이용실적 → 적용 업종 → 건당 조건<br/>→ 월 한도 → 제외조건 순서로 계산"]
    Compare["놓친 혜택 = max(0, KB 혜택 - 실제 혜택)"]
    Annual["소비 빈도와 월 한도를 반영한<br/>1년 고객 혜택 - 연회비"]
    Fit["설명 가능한 AI 적합도<br/>장기가치 35 · 거래적합 30 · 혜택여유 20 · 신뢰도 15"]
    Gate{"고객가치·적합도 기준 충족?"}
    Apply["발급하러 가기"]
    Owned["보유카드와 다음 실적 안내"]
    Unavailable["비교할 수 없음"]

    Tx --> Eligible
    Policy --> Eligible
    Eligible -- 아니요 --> Unavailable
    Eligible -- 예 --> Rules --> Compare --> Annual --> Fit --> Gate
    Gate -- 예 --> Apply
    Gate -- 아니요 --> Owned
```

---

## 8. 데이터 모델과 API

### 주요 데이터 영역

| 영역 | 테이블 | 역할 |
| --- | --- | --- |
| 결제 이벤트 | `payment_transaction_events` | 수정하지 않는 승인·취소·정정 이벤트 |
| 현재 상태 | `payment_transactions_current` | 원승인 기준 최신 상태 조회 |
| 카드 상품 | `card_products` | 카드 식별자와 발급 가능 상태 |
| 혜택 버전 | `card_policy_versions`, `benefit_rules`, `benefit_caps` | 기준일별 카드 조건 |
| 계산 결과 | `benefit_calculation_runs`, `benefit_calculation_entries` | 실행 단위와 카드별 후보 |
| 추천 | `recommendation_runs`, `recommendation_candidates` | 추천 버전과 후보 |
| 월간 분석 | `benefit_monthly_snapshots`, `cohort_benchmarks` | 월별 혜택과 공개통계 비교 그룹 |
| 메시징 | `inbox_messages`, `outbox_messages` | 중복 방지와 안전한 이벤트 발행 |
| 운영 | `reconciliation_runs`, `reconciliation_issues`, `audit_events` | 정합성 확인과 감사 이력 |

### API 요약

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| `POST` | `/api/v1/demo/session` | 선택한 소비 프로필의 체험 세션 생성 |
| `GET` | `/api/v1/demo/scenarios` | 4개 소비 프로필 조회 |
| `POST` | `/api/v1/internal/payment-events` | HMAC 서명이 있는 승인·취소·정정 수신 |
| `GET` | `/api/v1/user/replays` | 놓친 혜택 목록 |
| `GET` | `/api/v1/user/replays/{id}` | 거래·혜택·AI 적합도·공식 출처 상세 |
| `GET` | `/api/v1/user/navigator` | 카드별 이번 달 실적과 다음 달 혜택 조건 |
| `GET` | `/api/v1/user/merchant-map/places` | GPS 주변 가맹점과 카테고리 |
| `GET` | `/api/v1/user/merchant-map/places/{id}/recommendations` | 보유카드 가맹점 추천 |
| `GET` | `/api/v1/public/naver-map/static` | 인증값을 서버에 보관하는 지도 이미지 폴백 |
| `POST` | `/api/v1/user/coach/plans` | 자연어 소비계획 구조화 |
| `GET` | `/api/v1/user/reports/monthly/{ym}` | 월간 혜택과 공개통계 추정 위치 |
| `POST` | `/api/v1/user/recommendation-events` | 노출·열람·숨김·수락·발급 연결 이벤트 |
| `GET` | `/api/v1/user/event-stream` | 계산 완료 SSE |
| `POST` | `/api/v1/internal/public-data/card-franchises/sync` | 가맹점 공개데이터 동기화 |

모든 오류 응답은 RFC 7807 형식과 `request_id`를 포함합니다. 쓰기 API는 중복·지연·순서 변경을 전제로 설계합니다.

---

## 9. 데이터 출처 및 컴플라이언스 (Data Sources & Compliance)

KB Re:Turn은 실제 회원 거래내역에 접근하지 않는 PoC 환경에서도 계산 근거를 확인할 수 있도록 **검수된 KB 공식 정보, 공공 가맹점 데이터, 버전이 고정된 지도 원장과 검수 시드, 공인기관의 집계 통계**를 사용합니다. 출처·확인일·적용 범위를 데이터별로 분리하고, 화면의 금액과 비교 지수가 어디에서 비롯되었는지 추적할 수 있도록 구성했습니다.

### 9.1 KB 공식 자산 및 상품 데이터

KB 브랜드와 상품 혜택은 공식 안내를 기준으로 관리합니다. 런타임 웹 수집으로 정책이 임의 변경되지 않으며, 검수된 계산 정책과 화면 탐색용 상품 카탈로그를 분리합니다.

| 데이터 구분 | 공식 출처 | Re:Turn에서의 활용 |
| --- | --- | --- |
| KB국민카드 상품·혜택 | [KB국민카드 공식 상품 목록](https://card.kbcard.com/CRD/DVIEW/HCAM0101)과 상품별 상세 페이지 | 원 단위 혜택 계산이 가능한 30종 정책, 상품 정보와 **발급하러 가기** 연결 |
| KB금융그룹 CI | [KB금융그룹 CI 가이드](https://www.kbfg.com/kor/about/corporate/ci.htm) | 색상·심볼·조형 원칙을 화면 디자인 토큰과 브랜드 자산에 반영 |
| 스타프렌즈 | [KB금융그룹 스타프렌즈](https://www.kbfg.com/kor/about/corporate/character/star-friends.htm) | 혜택 상태와 월간 금융습관에 반응하는 캐릭터 경험 |
| 캐릭터 성격과 세계관 | [KB골든라이프 캐릭터 소개](https://omoney.kbstar.com/quics?page=C102269) | 화면별 캐릭터 역할과 안내 말투의 기준 |

상품이 탐색 카탈로그에 있더라도 검수된 계산 정책과 연결되지 않으면 혜택 금액·추천 순위·발급 판단에 사용하지 않습니다. 발급 가능 상태와 공식 URL은 정책 기준일과 함께 관리하며, 신규 추천은 `recommendation_eligible=true`인 KB 상품으로 제한합니다.

### 9.2 위치 기반 가맹점 데이터

지도 화면은 한 출처에 의존하지 않습니다. 공공 가맹점 스냅샷, 지도 전용 읽기 원장과 검수 기준 시드를 공통 업종 체계로 정규화하고, NAVER 지도 위에서 거리·업종별로 탐색할 수 있도록 구성했습니다.

| 데이터 구분 | 출처 | Re:Turn에서의 활용 |
| --- | --- | --- |
| 카드 가맹점 기본정보 | [한국조폐공사 카드 가맹점 기본정보](https://www.data.go.kr/data/15108279/openapi.do) · `cardFranchisesV3/cardV3` | 제공기관·기준일·법정동 범위로 수집한 가맹점명, 주소, 업종, 검증 좌표 |
| 별도 가맹점 원장 | 버전 고정 지도 타일 읽기 API | 공공데이터가 부족한 지역의 매장·업종·좌표 보강. 외부 DB에 직접 접속하거나 쓰지 않음 |
| 검수 기준 가맹점 | KB Re:Turn 버전 관리 시드 | 외부 원천 장애 시에도 지도 탐색 흐름을 유지하는 기준 데이터 |
| 지도·마커 | [NAVER Cloud Maps](https://www.ncloud.com/product/applicationService/maps) | GPS 주변 지도, 핀 클러스터와 목록 전환. JavaScript SDK 인증 실패 시 서버 정적 지도 사용 |

> [!IMPORTANT]
> **가맹점 데이터 관리 원칙**
>
> - 동기화 결과에는 제공기관·기준일·법정동·처리 건수·응답 해시를 남겨 어느 범위의 데이터가 반영됐는지 확인할 수 있습니다.
> - 별도 가맹점 원장은 지도 전용 읽기 API로만 연결합니다. 연계가 중단되면 마지막 공공데이터 스냅샷과 검수 시드로 전환하며 내부 주소나 원천 응답을 사용자에게 노출하지 않습니다.

### 9.3 공공 통계 기반 비교 지수

실제 KB국민카드 회원의 순위를 만들거나 내부 결제 데이터를 가공하지 않습니다. 공인기관이 공개한 집계 통계를 비교 기준으로 구성하고, 체험 프로필의 혜택 포착률을 **비슷한 지출 규모·연령대·전체 그룹의 예상 위치**로 바꿔 월간 리포트에 제공합니다.

| 데이터 출처 | 공표 단위와 성격 | 비교 지수에서의 역할 |
| --- | --- | --- |
| [경기도 카드 소비 데이터](https://www.data.go.kr/data/15128475/fileData.do) | 공표된 **10,825개 통계 집계행**. 지역·업종·시간대·성별·연령별 매출금액과 건수 | 대표 소비 바구니와 연령·업종별 소비 구조의 기준 관측값 |
| [인천광역시 금융통계데이터](https://www.data.go.kr/data/15108981/openapi.do) | 2020년 1월~2022년 6월의 거주지·성별·연령·소득구분별 신용·체크카드 월 통계. 소표본은 제공기관에서 결측 처리 | 세대별 신용·체크 소비 구조의 교차확인 |
| [여신금융협회 월별 신용카드 이용실적](https://www.crefia.or.kr/portal/infocenter/statistics/creditcardMonthResultUpdateView.xx) | 카드사별 이용금액·회원수·이용매수 공표값 | 전체 카드 이용규모가 과도하게 확대되지 않았는지 확인하는 보정 기준 |
| [한국은행 2025년도 지급결제보고서](https://www.bok.or.kr/portal/bbs/P0000600/view.do?menuNo=200072&nttId=10097493) | 비현금 지급수단과 지급결제 동향에 관한 공식 보고서 | 결제수단 구성과 시장 추세의 교차확인 |

경기도 자료의 10,825는 **회원 수가 아니라 공표 파일의 집계행 수**입니다. 해당 자료는 공공누리 제2유형인 출처표시·상업적 이용금지 조건을 따르며, Re:Turn은 PoC 비교 지수의 근거로만 사용하고 원천 데이터를 재배포하지 않습니다. 여신금융협회 통계 역시 화면의 개인 순위를 직접 만드는 자료가 아니라 전체 규모를 확인하는 보조 기준으로만 사용합니다.

> [!NOTE]
> **비교 지수 안내**
>
> - 화면의 ‘상위 N%’는 실제 KB 회원 순위가 아니라 공개 통계의 소비 구조와 버전 고정 KB 혜택 기준을 결합한 **통계 기반 예상 위치**입니다.
> - 10,825개 집계행을 가상의 사용자 10,825명으로 확대하거나 특정 개인의 소비내역을 복원하지 않습니다.
> - 원천의 근거가 부족한 비교 그룹은 결과를 만들지 않고 화면에서 숨깁니다.
> - 연령·성별 정보는 카드 추천 점수나 혜택 금액을 바꾸는 입력으로 사용하지 않습니다.

---

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/readme-part-04-dark.svg">
  <img src="./docs/assets/readme-part-04.svg" width="100%" alt="PART 04 신뢰, 보안, 운영 기준 — 금융 정합성, 접근 통제, 검증 체계">
</picture>

## 10. 보안과 금융 정합성

### 트랜잭션 경계

DB 저장과 외부 메시지 발행은 하나의 ACID 트랜잭션으로 묶을 수 없습니다. Re:Turn은 업무 데이터와 Outbox 레코드를 같은 DB commit에 저장하고, 워커가 발행되지 않은 메시지를 안전하게 재처리합니다.

```text
BEGIN
  payment_transaction_events INSERT
  payment_transactions_current UPSERT
  benefit_calculation_runs INSERT
  benefit_calculation_entries INSERT
  outbox_messages INSERT
COMMIT

Worker: unpublished outbox → claim → publish → mark published
Consumer: idempotency key로 같은 업무 결과 한 번만 반영
```

### 주요 보안 통제

- `source_system + source_event_id`와 `X-Idempotency-Key`로 중복 처리 방지
- 내부 이벤트 API에 HMAC 서명과 만료 시각 확인
- PostgreSQL RLS로 사용자 데이터 분리
- 최소권한 런타임 DB 역할
- PAN·CVC·계좌번호 미수집
- 비밀값·개인정보·LLM 키 로그 금지
- 요청 ID, 행위 주체, 대상, 이전·이후 해시, 애플리케이션 버전 감사 기록
- 호스트 allowlist, HTTPS, 보안 헤더, `noindex`
- Git에서 `.env`, 키, WOFF/WOFF2, 실제 개인정보 자동 제외

### 실패 분류

| 분류 | 예 | 처리 |
| --- | --- | --- |
| 재처리 가능 | 일시 DB 연결 실패, 외부 API 시간 초과 | backoff 후 제한 재처리 |
| 복구 불가능 | 서명 위조, 필수 원승인 누락, 금액 범위 위반 | 격리 후 운영 확인 |
| AI 전환 | LLM 시간 초과, JSON Schema 오류 | 로컬 해석기로 즉시 전환 |
| 비교 불가 | 실제 받은 혜택 없음 | 금액을 만들지 않고 상태 표시 |

---

## 11. 오픈소스·폰트·브랜드 권리

### 프로젝트 코드 라이선스

이 저장소의 **직접 작성한 소프트웨어 코드**는 [`LICENSE`](LICENSE)의 **MIT License**를 따릅니다. 다음 항목은 MIT License 대상이 아닙니다.

- KB금융그룹·KB국민카드 상표, CI, 카드 디자인
- 스타프렌즈 캐릭터와 이미지
- KBFG 전용 폰트
- 제3자 API 데이터와 각 제공기관의 저작물

자세한 범위는 [`NOTICE.md`](NOTICE.md)를 확인하세요.

### 주요 오픈소스 출처와 라이선스

| 프로젝트 | 역할 | 라이선스 | 공식 출처 |
| --- | --- | --- | --- |
| Next.js | 웹 프레임워크 | MIT | [vercel/next.js](https://github.com/vercel/next.js) |
| React | UI 런타임 | MIT | [facebook/react](https://github.com/facebook/react) |
| Motion | 애니메이션 | MIT | [motiondivision/motion](https://github.com/motiondivision/motion) |
| Lucide | 아이콘 | ISC | [lucide-icons/lucide](https://github.com/lucide-icons/lucide) |
| Zod | 프론트 스키마 | MIT | [colinhacks/zod](https://github.com/colinhacks/zod) |
| Tailwind CSS | 빌드 CSS 도구 | MIT | [tailwindlabs/tailwindcss](https://github.com/tailwindlabs/tailwindcss) |
| FastAPI | API 프레임워크 | MIT | [fastapi/fastapi](https://github.com/fastapi/fastapi) |
| Pydantic | 데이터 검증 | MIT | [pydantic/pydantic](https://github.com/pydantic/pydantic) |
| SQLAlchemy | ORM·트랜잭션 | MIT | [sqlalchemy/sqlalchemy](https://github.com/sqlalchemy/sqlalchemy) |
| Alembic | DB 마이그레이션 | MIT | [sqlalchemy/alembic](https://github.com/sqlalchemy/alembic) |
| HTTPX | 비동기 HTTP | BSD-3-Clause | [encode/httpx](https://github.com/encode/httpx) |
| Structlog | 구조화 로그 | Apache-2.0 / MIT | [hynek/structlog](https://github.com/hynek/structlog) |
| PostgreSQL | 관계형 DB | PostgreSQL License | [postgres/postgres](https://github.com/postgres/postgres) |
| PostGIS | 공간 확장 | GPL-2.0-or-later | [postgis/postgis](https://github.com/postgis/postgis) |
| Redis | 상태 저장 | 버전별 라이선스 확인 | [redis/redis](https://github.com/redis/redis) |
| Nginx | Gateway | BSD-2-Clause | [nginx/nginx](https://github.com/nginx/nginx) |
| Playwright | 브라우저 테스트 | Apache-2.0 | [microsoft/playwright](https://github.com/microsoft/playwright) |
| Vitest | 프론트 단위 테스트 | MIT | [vitest-dev/vitest](https://github.com/vitest-dev/vitest) |
| Pytest | 백엔드 테스트 | MIT | [pytest-dev/pytest](https://github.com/pytest-dev/pytest) |
| Ruff | Python 정적 검사 | MIT | [astral-sh/ruff](https://github.com/astral-sh/ruff) |

lockfile을 기준으로 사용 중인 패키지와 라이선스를 함께 확인합니다.

### KBFG 전용 폰트

화면에는 제공받은 `KBFGText-Light`와 `KBFGText-Medium` 웹폰트를 사용했습니다. 폰트 파일은 저장소에 포함하지 않습니다.

### CI·캐릭터·카드 이미지

KB CI, 스타프렌즈, KB국민카드 이미지는 KB AI Challenge 2026 허가 범위에서 사용합니다. 공식 자산은 임의로 변형하지 않으며, 상품 혜택과 발급 가능 여부는 공식 KB국민카드 안내를 우선합니다.

---

## 12. 프로젝트 문서

- [시스템 설계](docs/ARCHITECTURE.md)
- [데이터와 출처](docs/DATA_SOURCES.md)
- [서비스 확인과 운영 원칙](docs/OPERATIONS.md)
- [제품 명세와 발표 근거](docs/SUBMISSION.md)

---

<p align="center">
  <strong>KB AI Challenge 2026</strong><br/>
  XAI(설명 가능한 AI) 기반 고객의 금융 소비를 돕는 혜택 에이전트
</p>
