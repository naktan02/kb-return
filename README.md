<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme-hero-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/readme-hero.svg" />
    <img src="docs/assets/readme-hero.svg" width="100%" alt="KB Re:Turn — 고객의 잃어버린 혜택도, 흩어진 결제액도 KB로 Re:Turn." />
  </picture>
</p>

<h1 align="center">KB Re:Turn</h1>

<p align="center">
  <strong>XAI(설명 가능한 AI) 기반 고객의 금융 소비를 돕는 혜택 에이전트</strong><br />
  고객에게는 잃어버린 혜택을 되찾는 초개인화 경험을 제공하고,<br/>
  타사 결제금액의 전환 유도·이용 지속 기반을 확보하도록 구성하였습니다.
</p>


<p align="center">
  <a href="https://kbreturn-aichallenge-demo.825722.xyz/"><strong>KB Re:Turn 프로토타입 시연</strong></a>
  &nbsp;·&nbsp;
  <a href="https://kbreturn-aichallenge-demo.825722.xyz/api/docs">API 문서</a>
  &nbsp;·&nbsp;
  <a href="#3-고객-경험">고객 경험(CX)</a>
  &nbsp;·&nbsp;
  <a href="#7-시스템-설계와-핵심-흐름">시스템 설계</a>
  &nbsp;·&nbsp;
  <a href="docs/ARCHITECTURE.md">프로젝트 문서</a>
</p>

**KB Re:Turn**은 타사 카드에 분산된 고객의 과거 결제를 거래시점의 KB 카드 정책으로 다시 계산하는 결제 혜택 분석 서비스입니다. 다변수 조건 최적화 엔진이 전월 이용실적·업종·월 한도·제외조건·실제 수혜액을 함께 판정하고, 설명 가능한 AI가 확정 금액의 근거를 전달하도록 역할을 분리하였습니다. 고객에게는 놓친 혜택을 다음 결제의 더 나은 선택으로 연결하는 경험을 제공하며, KB 생태계에는 타사 결제액을 KB 중심의 카드 이용으로 전환할 접점을 마련합니다.

- **서비스 체험**: [https://kbreturn-aichallenge-demo.825722.xyz/](https://kbreturn-aichallenge-demo.825722.xyz/)
- **API 문서**: [https://kbreturn-aichallenge-demo.825722.xyz/api/docs](https://kbreturn-aichallenge-demo.825722.xyz/api/docs)
- **상태 확인**: [`/health/live`](https://kbreturn-aichallenge-demo.825722.xyz/health/live)

> [!IMPORTANT]
> 프로토타입 시연 화면은 성별과 연령층을 고려한 가상의 시나리오 기반 모의 데이터로 구동 됩니다.

---

## 목차

1. [개요](#1-개요)
2. [문제와 해결 방식](#2-문제와-해결-방식)
3. [고객 경험](#3-고객-경험)
4. [AI가 하는 일](#4-ai가-하는-일)
5. [혜택 계산 원칙](#5-혜택-계산-원칙)
6. [기술 구성](#6-기술-구성)
7. [시스템 설계와 핵심 흐름](#7-시스템-설계와-핵심-흐름)
8. [데이터 모델과 API](#8-데이터-모델과-api)
9. [공공데이터와 외부 출처](#9-공공데이터와-외부-출처)
10. [보안과 금융 정합성](#10-보안과-금융-정합성)
11. [로컬 실행과 개발](#11-로컬-실행과-개발)
12. [테스트와 품질 기준](#12-테스트와-품질-기준)
13. [오픈소스·폰트·브랜드 권리](#13-오픈소스폰트브랜드-권리)
14. [프로젝트 문서](#14-프로젝트-문서)

---

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/readme-part-01-dark.svg">
  <img src="./docs/assets/readme-part-01.svg" width="100%" alt="PART 01 제품과 고객 가치 — 문제 정의, 핵심 기능, 기대 효과">
</picture>

## 1. 개요

### To. Customer — 잃어버린 혜택을 찾아주는 초개인화 지출 리모델링

| 고객의 질문 (Pain Point) | KB Re:Turn의 솔루션 (Solution) |
| --- | --- |
| 지난 결제에서 혜택을 얼마나 놓쳤나요? | 타사 카드 사용 시의 실제 수혜액과 당행(KB) 카드 결제 시의 잠재 혜택 차이를 원 단위로 산출하여, 팩트 기반의 기회비용을 제시합니다. |
| 왜 이 카드가 추천됐나요? | 단순히 상품을 나열하는 것이 아니라, 전월 실적, 통합 할인 한도, 제외 조건 등 엔진의 결정론적 계산 근거를 투명하게 공개합니다. (설명 가능한 AI, XAI) |
| 다음에는 어떤 카드를 써야 하나요? | 보유 중인 KB카드 포트폴리오 내에서 해당 가맹점 결제 시 가장 유리한 카드를 우선 배치하여, 스마트한 소비 방향성을 유도합니다. |
| 다음 달 혜택을 받으려면 얼마나 더 이용해야 하나요? | 실적 구간 도달까지 필요한 추가 결제 금액을 내비게이션 형태로 시각화하여, 계획적인 지출 관리를 돕습니다. |
| 내 혜택 이용 수준은 어느 정도인가요? | 연령·성별 소비 통계 데이터를 기반으로 동일 그룹 내 고객의 혜택 활용 수준(백분위)을 객관적으로 진단합니다. |
| 새 카드를 발급할 가치가 있나요? | 연회비와 월 한도를 상계하고도 연간 기대 혜택이 압도적으로 높은 경우에만 타겟팅 발급을 제안하여 마케팅 피로도를 낮춥니다. |

### To. KB 생태계 (KB Ecosystem) — 타사 결제액을 전환 유치하는 강력한 플랫폼 락인(Lock-in)

| KB 생태계 효과 | 프로토타입 내 핵심 연결점 |
| --- | --- |
| 타사 결제액 전환 유치 | 타사 카드를 결제한 바로 그 맥락(What-If)을 역이용하여, 전환 확률이 가장 높은 단 하나의 KB카드만을 핀셋 제안해 발급 전환율 극대화 |
| KB 중심의 지출 단권화 | 실적 달성 내비게이터와 위치 기반 혜택 가맹점 매칭을 통해, 고객의 다음 결제가 자연스럽게 KB 생태계 내에서 이루어지도록 유도 |
| 장기적 락인(Lock-in) 확보 | 일회성 혜택 체리피킹을 방지하고, 연간 단위의 혜택 시뮬레이션을 통해 고객의 지출 포트폴리오를 당행 중심으로 재편 |
| 초개인화 마케팅 고도화 | 고객의 열람, 수락, 발급 클릭 등 단계별 전환 퍼널(Funnel) 데이터를 분리 측정하여 아웃바운드 마케팅 비용 및 타겟팅 최적화 |
| 브랜드 신뢰도 제고 | 투명한 혜택 계산 로직과 팩트 기반의 XAI 컨설팅을 통해, '평생 금융 파트너'라는 KB의 브랜드 가치 실현 |

### 서비스 경계

**구현 범위**

- KB국민카드 공식 상품 DB 탐색 및 버전 관리형 혜택 계산 알고리즘
- 타사 카드 결제 건 대비 실제 수혜액 비교 시뮬레이터 (What-If)
- 위치 기반(LBS) 가맹점 지도, 실적 내비게이터, 자연어 기반 사전 혜택 질의응답
- 공개 통계 기반 혜택 수준 진단 및 XAI 기반 카드 발급 연결 로직

**제외 범위**

- 실제 마이데이터 API 및 금융망 직접 연동 (사전 정의된 시나리오 기반 모의 테스트 데이터로 구동)
- 민감 금융 정보 저장 (PAN, CVC, 계좌번호 등 수집 및 저장 불가)
- 실제 금융 거래 (실제 카드 신청서 작성 및 여신 심사 프로세스 단계는 구현 제외)
- 타사 상품 정보의 임의 추정 (타사 카드 혜택의 불확실한 추정 배제)
- 생성형 AI의 혜택 수치 개입 (할루시네이션 방지를 위해, LLM이 임의로 창작한 혜택 금액이나 조건 안내 원천 차단)

---

## 2. 문제와 해결 방식 (Problem & Solution)

### 문제 1 — 혜택의 사후 인지와 파편화된 정보 비대칭

복잡한 결제 조건(실적, 한도, 가맹점, 간편결제 등)의 실시간 교차 연산이 불가하여, 고객은 항상 결제 사후에야 혜택의 파편화를 체감하며 합리적인 의사결정을 내리지 못했습니다.

**판단과 구현: [What-If 시뮬레이션 기반 기회비용 산출]**

타사 카드 결제 시점의 맥락을 당행(KB) 카드 정책에 대입하는 역산(Back-calculation) 로직을 구축했습니다. 실제 수혜액과 KB 카드를 사용했을 때의 잠재 혜택 차이를 원 단위로 증명하여, 고객에게는 명확한 기회비용을 인지시키고 당행에는 결제 전환의 강력한 명분을 제공합니다.

### 문제 2 — AI 추천의 환각(Hallucination) 위험과 신뢰도 하락

단순 유사도 기반 추천이나 생성형 AI 단독 추론은 개인별 복잡한 제약조건(실적/한도/제외항목)을 정확히 연산하지 못해, 금융 서비스의 치명적인 신뢰도 하락을 초래할 수 있습니다.

**판단과 구현: [결정론적 룰 엔진과 XAI의 구조적 분리]**

금융 금액 및 상품 조건의 산출은 '다변수 최적화 엔진'이 100% 결정론적으로 확정합니다. LLM은 엔진이 도출한 팩트 데이터를 바탕으로 추천 사유(장기 혜택, 적합도 등)만을 해설하는 XAI(설명 가능한 AI)의 역할만 수행하도록 구조를 철저히 분리하여, 금융 서비스의 무결성을 확보했습니다.

### 문제 3 — 단건 혜택 마케팅과 장기 이용 가치(LTV)의 괴리

결제 한 건의 혜택만으로 발급을 유도하는 맹목적인 마케팅은 일시적 체리피킹(단기 이탈)만을 유발할 뿐, 지속적인 플랫폼 락인(Lock-in)과 주거래 전환으로 이어지지 않습니다.

**판단과 구현: [고객 생애 가치(LTV) 중심의 타겟팅 발급 연결]**

연회비와 월 통합 할인 한도를 상계한 '1년 누적 기대 혜택'을 선제적으로 산출합니다. 장기적 포트폴리오 관점에서 고객과 KB 생태계 양측 모두에 실질적 이익이 보장되는 최적의 임계점에서만 '발급 연결'을 제안하여, 고효율의 우량 고객 유치를 이끌어냅니다.

### 문제 4 — PoC 모의 데이터와 실회원 통계의 컴플라이언스 경계

테스트 환경의 모의 데이터만으로 '실제 회원 중 상위 N%'라고 단정하는 것은 금융 서비스의 객관성을 훼손하고 규제 준수(Compliance) 요건에 위배될 우려가 있습니다.

**판단과 구현: [공신력 기반의 공개 소비 지수 모델링]**

여신금융협회, 한국은행 지급결제보고서 및 지자체 공공 소비 데이터를 교차 결합하여 객관적인 비교 표준군을 구축했습니다. 화면상에 '공개 통계 기반 추정 위치'임을 투명하게 명시하여, 내부 민감 데이터 접근 없이도 완성도 높은 UI/UX 경험과 객관적 신뢰성을 동시에 충족시켰습니다.

---

## 3. 고객 여정 (Customer Journey) 및 UI 시나리오

KB Re:Turn은 기능을 차례로 보여주는 화면 모음이 아닙니다. 고객이 **놓치고 있던 혜택을 발견하고 → 계산 근거를 확인하고 → 다음 결제 전에 행동하고 → 더 나은 금융 습관을 이어가는 과정**을 하나의 흐름으로 설계했습니다. 고객에게는 매 순간 한 가지 분명한 선택을 제시하고, KB에는 타사 결제액의 전환과 지속 이용으로 이어지는 접점을 만듭니다.

### Step 1. 온보딩과 기회비용 인지 · Awareness

<p align="center">
  <img src="./docs/assets/experience/01-landing.png" width="32%" alt="KB Re:Turn 랜딩 화면 — 놓친 혜택을 발견하는 첫 화면">
  &nbsp;&nbsp;
  <img src="./docs/assets/experience/02-login.png" width="32%" alt="KB Re:Turn 프로필 선택 화면 — 연령과 생활이 다른 소비 시나리오 선택">
</p>
<p align="center"><sub>01. 놓치고 있던 혜택 발견 &nbsp;·&nbsp; 02. 나와 가까운 소비 시나리오 선택</sub></p>

> **고객의 순간** — “내가 놓치고 있던 혜택이 정말 있을까?”

- **첫 화면에서 가능성을 발견합니다.** 최근 결제 장면과 KB카드 이용 시 받을 수 있었던 혜택을 함께 보여주어, 복잡한 설명을 읽기 전에 서비스가 주는 가치를 이해할 수 있습니다.
- **나와 가까운 생활을 선택합니다.** 연령대·직업·생활 방식이 다른 네 가지 소비 시나리오 가운데 하나를 고르면 별도의 계정 입력 없이 바로 개인화된 여정이 시작됩니다.

### Step 2. 혜택 확인과 근거 검증 · Validation

<p align="center">
  <img src="./docs/assets/experience/03-return.png" width="32%" alt="KB Re:Turn 홈 화면 — 이번 달 받은 혜택과 다음 행동 확인">
  &nbsp;&nbsp;
  <img src="./docs/assets/experience/04-replay.png" width="32%" alt="결제 리플레이 화면 — 실제 결제와 받을 수 있었던 KB 혜택 비교">
</p>
<p align="center"><sub>03. 이번 달 혜택 브리핑 &nbsp;·&nbsp; 04. 결제 한 건의 혜택과 이유 확인</sub></p>

> **고객의 순간** — “얼마를 받았고, 왜 이 카드를 추천했을까?”

- **홈에서 중요한 것부터 확인합니다.** 이번 달 받은 혜택, 공개 통계 기반 예상 위치, 최근 결제, 다음 달 혜택을 위한 행동을 한 화면에 정리해 매일 무엇을 확인할지 분명하게 보여줍니다.
- **결제 한 건을 끝까지 살펴봅니다.** 결제금액과 실제 수혜액, KB카드 이용 시 적용 가능한 혜택을 원 단위로 비교합니다. 상세 화면에서는 실적·한도·제외조건과 XAI 적합도 신호까지 열어볼 수 있어 추천 결과를 고객이 직접 검증할 수 있습니다.

### Step 3. 다음 결제 전환과 AI 코칭 · Action

<p align="center">
  <img src="./docs/assets/experience/06-map.png" width="32%" alt="혜택 지도 화면 — 현재 위치 주변 가맹점과 핀 클러스터 탐색">
  &nbsp;&nbsp;
  <img src="./docs/assets/experience/07-coach.png" width="32%" alt="AI 혜택 코치 화면 — 결제할 곳과 금액을 자연어로 질문">
</p>
<p align="center"><sub>05. 주변 매장에서 쓸 카드 찾기 &nbsp;·&nbsp; 06. 결제 전에 혜택 물어보기</sub></p>

> **고객의 순간** — “이번에는 결제하기 전에 어떤 카드를 쓸지 알고 싶다.”

- **현재 위치에서 바로 찾습니다.** 지도와 목록을 오가며 카페·편의점·음식점 등 원하는 업종을 좁히고, 가까운 가맹점에서 보유 KB카드로 받을 수 있는 혜택을 확인합니다.
- **평소 말투로 물어봅니다.** “스타벅스에서 2만원 쓰면 어떤 혜택이 있어요?”처럼 결제할 곳과 금액을 입력하면 AI가 의도를 이해하고, 검증된 카드 정책과 현재 이용 상태를 바탕으로 실행 가능한 답을 안내합니다.

### Step 4. 실적 관리와 카드 사용 재편 · Retention & Consolidation

<p align="center">
  <img src="./docs/assets/experience/05-navigator.png" width="28%" alt="혜택 내비게이터 화면 — 보유 카드의 이용금액과 다음 실적 구간 확인">
  &nbsp;
  <img src="./docs/assets/experience/08-report.png" width="28%" alt="월간 혜택 리포트 화면 — 혜택 포착률과 공개 통계 기반 예상 위치 확인">
  &nbsp;
  <img src="./docs/assets/experience/09-cards.png" width="28%" alt="카드 사용 진단 화면 — 최근 소비에 맞는 KB카드 확인">
</p>
<p align="center"><sub>07. 다음 달 혜택 준비 &nbsp;·&nbsp; 08. 한 달의 금융 습관 확인 &nbsp;·&nbsp; 09. 지금 카드 사용 진단</sub></p>

> **고객의 순간** — “한 번의 할인보다, 매달 더 잘 쓰는 방법을 알고 싶다.”

- **다음 혜택 구간을 미리 준비합니다.** 보유 카드별 이용금액과 여러 실적 구간을 나란히 보여주어, 예정된 소비를 어느 카드에 이용할지 스스로 판단할 수 있습니다.
- **한 달의 변화를 확인합니다.** 받은 혜택과 놓친 혜택, 공개 통계를 참고한 비교 그룹 내 예상 위치를 함께 보여주어 단건 할인보다 장기적인 금융 습관의 변화를 돌아보게 합니다.
- **지금 쓰는 카드를 먼저 진단합니다.** 최근 소비와 실제 수혜를 기준으로 현재 카드 사용이 적절한지 확인하고, 더 잘 맞는 상품이 있을 때에만 상세 비교와 **발급하러 가기**로 자연스럽게 이어집니다.

---

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/readme-part-02-dark.svg">
  <img src="./docs/assets/readme-part-02.svg" width="100%" alt="PART 02 AI 추천과 판단 구조 — 추천 알고리즘, 공개통계, 생성형 AI">
</picture>

## 4. AI가 하는 일

KB Re:Turn은 금융 금액을 생성형 AI에 맡기지 않았습니다. 다변수 조건 최적화 엔진이 계산과 후보 선정을 확정하고, 설명 가능한 추천 계층과 LLM은 결과 해석과 고객 안내를 담당하도록 분리하였습니다.

### NVIDIA Build LLM 연동

<p align="center">
  <a href="https://build.nvidia.com/explore/discover">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://www.nvidia.com/content/dam/en-zz/Solutions/about-nvidia/nvidia-brochure/images/nvidia-logo-white.svg">
      <img src="https://www.nvidia.com/content/dam/en-zz/Solutions/about-nvidia/nvidia-brochure/images/nvidia-logo-black.svg" width="220" alt="NVIDIA">
    </picture>
  </a>
</p>

AI 코치는 [NVIDIA Build 모델 카탈로그](https://build.nvidia.com/explore/discover)에서 제공되는 [`openai/gpt-oss-20b`](https://build.nvidia.com/openai/gpt-oss-20b)를 [NVIDIA NIM의 OpenAI 호환 API](https://docs.nvidia.com/nim/large-language-models/latest/api-reference.html)로 호출합니다. 모델은 예정 소비 질문의 의도와 허용된 소비 항목만 닫힌 스키마로 구조화합니다. 카드 선택·실적 판정·혜택 금액과 고객에게 보여주는 결과 문장은 검수된 정책을 읽는 결정론적 계층이 확정합니다. 응답 지연, 스키마 오류 또는 허용 범위를 벗어난 답변은 서버의 규칙 기반 해석기로 전환합니다. API 키는 런타임 환경변수로만 주입하며 저장소에 포함하지 않습니다.

> [!NOTE]
> NVIDIA, the NVIDIA logo, and other NVIDIA marks are trademarks or registered trademarks of NVIDIA Corporation in the United States and other countries. 로고는 NVIDIA 기술 사용을 식별하기 위해 [공식 브랜드 가이드](https://www.nvidia.com/en-us/about-nvidia/legal-info/logo-brand-usage/)에 따라 원본 그대로 표시하며, NVIDIA의 제휴·후원·보증을 의미하지 않습니다. 서비스 이용에는 [NVIDIA 이용약관](https://www.nvidia.com/en-us/about-nvidia/terms-of-service/)과 해당 모델 페이지에 명시된 별도 약관이 적용됩니다.

### 4.1 네 계층의 AI

| 계층 | 기술 | 하는 일 | 금액 변경 권한 |
| --- | --- | --- | --- |
| 혜택 계산 | 정수 KRW·`Decimal` 규칙 계산기 | 실적, 업종, 한도, 제외조건 적용 | **있음 — 유일한 확정 계층** |
| 설명 가능한 추천 | 다요인 가중 점수 | 장기 이용가치와 추천 이유 평가 | 없음 |
| 공개통계 추정 | 공개 소비 바구니 + 혜택 재계산 | 연령·성별·전체 그룹 대비 위치 추정 | 없음 |
| 생성형 AI | NVIDIA Build · NVIDIA NIM API + strict JSON Schema | 질문 의도·허용 소비 항목 구조화, 봇 활동 선택 | 없음 |

### 4.2 설명 가능한 AI 추천 점수

알고리즘 버전: `benefit-fit-2026.08.02.2`

> **AI 적합도** = `0.35L + 0.30T + 0.20H + 0.15C`

| 기호 | 신호 | 가중치 | 0~100점 환산 기준 | 고객에게 보여주는 근거 |
| --- | --- | ---: | --- | --- |
| `L` | 1년 고객 혜택 | 35% | 연회비 차감 후 60,000원 이상을 100점으로 제한 | 월 한도와 연회비를 반영한 예상 혜택 |
| `T` | 이번 결제 적합도 | 30% | 건별 적용 혜택 2,000원 이상을 100점으로 제한 | 이 거래에서 실제 적용 가능한 혜택 |
| `H` | 카드별 혜택 여유 | 20% | 적용 규칙별 `한도 적용 후 ÷ 적용 전`의 평균 | 해당 혜택의 월 한도 잔여 비율 |
| `C` | 계산 근거 완결성 | 15% | 정책 출처 30·거래 25·실제 수혜액 20·전월 실적 15·월 한도 10 | 확인한 근거와 누락된 근거 |

**발급 연결 기준**

```text
AI 적합도 ≥ 70점
AND
1년 고객 혜택 ≥ max(30,000원, 연회비 × 2)
```

이 구조는 결과 뒤에서 이유를 추정하는 블랙박스 사후 설명이 아니라, 처음부터 사람이 읽을 수 있는 네 신호와 정책 규칙으로 결정을 구성하는 **내재적 해석 가능 XAI**입니다. 화면에는 네 신호의 원점수·가중치·최종 기여점수와 적용·제외 규칙을 모두 표시합니다. 계산 시점의 전체 설명은 `benefit_calculation_entries.intelligence_snapshot`에 저장하므로 이후 알고리즘이 바뀌어도 당시 판단을 그대로 재현할 수 있습니다. 점수는 발급 연결 여부와 설명에만 사용하며, 계산된 혜택 금액을 수정할 수 없습니다.

### 4.3 공개 통계 기반 추정 위치

알고리즘 버전: `public-benchmark-2026.07.29.3`

1. 공개데이터에서 성별·연령별·업종별 카드 소비 비중을 추출하였습니다.
2. 경기도가 공표한 10,825개 집계행을 관측 기반으로 사용하였습니다.
3. 인천광역시 금융통계, 여신금융협회 이용실적, 한국은행 지급결제보고서로 소비 구조와 전체 규모를 교차확인하였습니다.
4. 버전이 고정된 KB 카드 혜택을 공식 집계의 업종별 소비 비중에 적용하였습니다.
5. 체험 프로필의 혜택 포착률을 공인 통계로 보정한 비교 분포와 대조하였습니다.
6. **20대 그룹**, **여성 그룹**, **전체 그룹**의 추정 위치를 확인하도록 구성하였습니다.

집계행 수를 가상의 사용자 수로 확대하지 않았습니다. 특정 개인의 소비내역을 복원하거나 저장하지 않고, 그룹별 분포 요약값만 사용하도록 구성하였습니다.

화면에는 다음 근거를 함께 표시하도록 구성하였습니다.

- `공개 통계 기반`
- `공식 통계 집계행 10,825개 활용`
- `추정 위치`
- `실회원 순위가 아님`
- 사용한 공개데이터 링크

### 4.4 생성형 AI 안전경계

- 응답은 JSON Schema를 통과한 경우에만 사용하도록 구성하였습니다.
- 서버가 제공하지 않은 카드 코드와 가맹점을 선택할 수 없도록 제한하였습니다.
- 혜택 금액, 월 한도, 실적 구간을 생성하거나 수정할 수 없도록 분리하였습니다.
- 시간 초과·스키마 오류·허용 범위 밖 응답은 로컬 해석기로 전환하도록 구성하였습니다.
- 질문 원문 대신 SHA-256만 남기고 모델명, 프롬프트 버전, 스키마 버전, 의도, 허용 항목, 신뢰도와 전환 여부를 감사 이력에 기록하도록 구성하였습니다.

---

## 5. 혜택 계산 원칙

### 거래 한 건의 계산

```text
놓친 혜택 = max(0, KB카드 적용 혜택 - 실제 받은 혜택)
```

- 실제 받은 혜택이 없으면 `0원`으로 추정하지 않고 **비교할 수 없음**으로 처리하였습니다.
- 타사 카드는 고객의 원 결제수단을 설명하기 위한 비교 정보로만 사용하였습니다.
- 추천 후보는 `recommendation_eligible=true`인 KB 상품만 허용하였습니다.
- 금액은 KRW 최소단위 정수 또는 `Decimal`만 사용하였습니다.
- 같은 혜택 그룹의 중복 적용을 차단하고 가장 큰 규칙 하나만 반영하였습니다.
- 취소·정정은 원승인을 참조하는 반대 이벤트로 기록하였습니다.

### 1년 고객 혜택

기존의 `이번 혜택 × 월 이용횟수 × 12` 방식은 월 할인한도를 초과하여 고객 가치를 과대평가할 수 있다고 판단하였습니다. 이에 혜택별 월 예상값을 월 한도 이내로 제한하였습니다.

```text
혜택별 월 예상값 = min(건당 혜택 × 월 이용빈도, 월 할인한도)
1년 고객 혜택 = max(0, 혜택별 월 예상값 합계 × 12 - 연회비)
```

### 혜택 조건 버전

각 카드에는 다음 정보를 함께 저장하도록 구성하였습니다.

- 기준 버전과 적용 시작일
- 신용·체크 구분과 연회비
- 전월 이용실적 구간
- 업종·가맹점·결제수단 조건
- 건당 최소금액
- 할인·적립률, 월 한도
- 실적·혜택 제외조건
- 공식 상품 URL, 확인일, 원문 해시

런타임 웹 수집으로 카드 조건이 자동 변경되지 않도록 구성하였습니다. 출처 확인 → 시드 수정 → 기준값 테스트 → 이중검수 → 새 정책 버전 반영 순서로만 변경하도록 제한하였습니다.

혜택 금액을 계산하는 `kb_cards.json`의 검수 정책과, 공식 상품을 탐색하는 `kb_product_catalog.json`은 책임을 분리하였습니다. 탐색 카탈로그에 상품이 있어도 검수 정책과 연결되지 않은 상품은 금액 계산이나 추천 순위에 넣지 않습니다.

---

## 6. 기술 구성

### 전체 기술 스택

#### Client Experience · 사용자 경험

[![Next.js 16](https://img.shields.io/badge/Next.js_16-60584C?style=for-the-badge&logo=nextdotjs&logoColor=white)](https://nextjs.org/docs)
[![React 19](https://img.shields.io/badge/React_19-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript 5.9](https://img.shields.io/badge/TypeScript_5.9-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/docs/)
[![Tailwind CSS 4](https://img.shields.io/badge/Tailwind_CSS_4-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/docs)
[![Motion 12](https://img.shields.io/badge/Motion_12-FFBC00?style=for-the-badge&logo=framer&logoColor=262626)](https://motion.dev/docs/react)
[![Lucide](https://img.shields.io/badge/Lucide-F56565?style=for-the-badge&logo=lucide&logoColor=white)](https://lucide.dev/)

#### Financial Core · 금융 계산

[![Python 3.12](https://img.shields.io/badge/Python_3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://docs.python.org/3.12/)
[![FastAPI](https://img.shields.io/badge/FastAPI_0.116-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic_2.11-E92063?style=for-the-badge&logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy_2-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)](https://docs.sqlalchemy.org/)
[![Alembic](https://img.shields.io/badge/Alembic-60584C?style=for-the-badge&logo=alembic&logoColor=white)](https://alembic.sqlalchemy.org/)
[![Decimal Rules](https://img.shields.io/badge/Decimal_Rules-8D744A?style=for-the-badge&logo=python&logoColor=white)](./docs/ARCHITECTURE.md)

#### AI & Data · 추천·통계·공공데이터

[![Explainable AI](https://img.shields.io/badge/Explainable_AI-FFBC00?style=for-the-badge&logo=probot&logoColor=262626)](./docs/ARCHITECTURE.md)
[![Deterministic Engine](https://img.shields.io/badge/Deterministic_Engine-8D744A?style=for-the-badge&logo=dependabot&logoColor=white)](./docs/ARCHITECTURE.md)
[![NVIDIA NIM](https://img.shields.io/badge/NVIDIA_NIM-76B900?style=for-the-badge&logo=nvidia&logoColor=white)](https://build.nvidia.com/explore/discover)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL_16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/docs/16/)
[![PostGIS 3.5](https://img.shields.io/badge/PostGIS_3.5-336791?style=for-the-badge&logo=postgresql&logoColor=white)](https://postgis.net/documentation/)
[![Redis](https://img.shields.io/badge/Redis_7-DC382D?style=for-the-badge&logo=redis&logoColor=white)](https://redis.io/docs/latest/)
[![NAVER Maps](https://img.shields.io/badge/NAVER_Maps-03C75A?style=for-the-badge&logo=naver&logoColor=white)](https://www.ncloud.com/product/applicationService/maps)
[![KOMSCO Public Data](https://img.shields.io/badge/KOMSCO_Public_Data-005BAC?style=for-the-badge&logo=databricks&logoColor=white)](./docs/DATA_SOURCES.md)

#### Quality Engineering · 품질 검증

[![Pytest](https://img.shields.io/badge/Pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)](https://docs.pytest.org/)
[![Vitest](https://img.shields.io/badge/Vitest-6E9F18?style=for-the-badge&logo=vitest&logoColor=white)](https://vitest.dev/)
[![Playwright](https://img.shields.io/badge/Playwright-2EAD33?style=for-the-badge&logo=playwright&logoColor=white)](https://playwright.dev/)
[![Ruff](https://img.shields.io/badge/Ruff-D7FF64?style=for-the-badge&logo=ruff&logoColor=262626)](https://docs.astral.sh/ruff/)

각 배지는 공식 문서 또는 이 저장소의 해당 설계 문서로 연결하였습니다. 아래 표에는 기술 이름보다 중요한 **선택 이유와 실제 책임 경계**를 정리하였습니다.

| 분류 | 기술 | 선택 이유 |
| --- | --- | --- |
| Web | Next.js 16, React 19, TypeScript 5.9 | 서버 렌더링, 타입 안정성, 모바일 웹 성능 |
| Motion | Motion 12 | reduced-motion을 지원하는 화면 전환·차트 애니메이션 |
| UI | CSS Design Tokens, Lucide React | KB 색상 체계와 접근 가능한 아이콘 |
| 지도 | NAVER Maps JavaScript API v3 + Static Map API | GPS 주변 탐색과 도메인·SDK 장애 시 지도 이미지 폴백 |
| API | FastAPI 0.116, Pydantic 2.11 | OpenAPI, strict schema, 비동기 처리 |
| Domain | Python 3.12, `Decimal`, 순수 함수 | 재현 가능한 금융 계산 |
| ORM | SQLAlchemy 2 async, Alembic | 트랜잭션 경계와 확장 가능한 마이그레이션 |
| Database | PostgreSQL 16, PostGIS 3.5 | 원장성 데이터, 공간 검색, RLS |
| Runtime state | Redis 7.4 | 짧은 수명 세션과 이벤트 스트림 보조 |
| Integration | HTTPX, Tenacity, NVIDIA NIM API | 공공데이터·LLM 게이트웨이 연결과 제한된 재시도 |
| Observability | Structlog, Prometheus Client | 요청 ID 기반 구조화 로그와 메트릭 |
| Quality | Pytest, Vitest, Playwright, Ruff, TypeScript | 단위·계약·브라우저·정적 검증 |

### 저장소 구조

```text
.
├─ backend/
│  ├─ app/
│  │  ├─ api/                 # HTTP 계약과 인증 의존성
│  │  ├─ core/                # 설정·보안
│  │  ├─ domain/              # 카드 정책, 혜택 계산, AI 점수, 공개통계 추정
│  │  ├─ infrastructure/      # SQLAlchemy, KOMSCO 연계
│  │  ├─ jobs/                # 공공데이터 동기화
│  │  └─ services/            # 세션, 코치, 계산, Outbox, LLM
│  ├─ alembic/                # DB 마이그레이션
│  └─ tests/                  # 202개 백엔드 테스트
├─ frontend/
│  ├─ public/
│  │  ├─ brand/               # 허가 범위의 KB·스타프렌즈 웹 자산
│  │  └─ cards/               # 대표 카드 이미지 폴백
│  └─ src/
│     ├─ app/                 # App Router 화면
│     ├─ components/          # 브랜드·카드·지도·공통 셸
│     ├─ hooks/               # API 리소스 훅
│     └─ lib/                 # 타입·API·지도·위치·포맷
└─ docs/                      # 아키텍처·데이터·품질·서비스 안내
```

---

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/readme-part-03-dark.svg">
  <img src="./docs/assets/readme-part-03.svg" width="100%" alt="PART 03 시스템 설계와 처리 흐름 — 데이터 모델과 처리 상태">
</picture>

## 7. 시스템 설계와 핵심 흐름

거래 수신부터 혜택 계산, 추천, 화면 반영까지 하나의 흐름으로 연결하였습니다. 금융 금액을 확정하는 규칙 계산과 추천 근거를 전달하는 AI의 책임은 명확히 분리하였습니다.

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
      +algorithm_version: str
      +score_formula: str
      +signals: RecommendationSignal[]
    }
    class RecommendationSignal {
      +score: int
      +weight: int
      +weighted_points: int
      +evidence: str
      +normalization: str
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
    RecommendationIntelligence "1" *-- "4" RecommendationSignal
```

`CardPolicy`와 `BenefitRule`에는 기준일별 조건을 담았으며, `BenefitEngine`은 거래 당시 조건만 읽어 `CandidateResult`를 생성하도록 구성하였습니다. 추천 AI는 계산 결과만 입력으로 받아 혜택 금액을 수정하지 못하도록 분리하였습니다. 추천 설명은 카드별 계산행에 JSON 스냅샷으로 함께 저장하여 조회 시 재계산으로 달라지는 일을 차단하였습니다.

### 7.2 주요 모듈의 협업

```mermaid
flowchart LR
    Browser["사용자 화면"]
    Web["Next.js"]
    API["FastAPI"]
    Engine["혜택 계산·추천"]
    DB[("PostgreSQL + PostGIS")]
    Worker["비동기 작업"]
    Public["한국조폐공사 가맹점 데이터"]
    Merchant["별도 가맹점 DB<br/>지도 전용 읽기 API"]
    Maps["NAVER Maps"]
    LLM["NVIDIA Build · NIM"]

    Browser --> Web --> API
    Browser --> Maps
    API --> Engine --> DB
    Worker --> Engine
    Worker --> Public
    API --> Merchant
    API -. 의도 구조화 .-> LLM
```

웹과 API에는 같은 카드 정책과 계산 규칙을 적용하였습니다. 지도 표시가 어려운 상황에서도 가맹점 추천 목록을 별도로 확인할 수 있도록 구성하였으며, LLM이 응답하지 않으면 규칙 기반 해석기로 전환하도록 설계하였습니다.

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

일시 장애는 `RETRYABLE_FAILED`에서 횟수와 간격을 제한해 다시 처리하도록 구성하였습니다. 서명 위조나 필수 식별자 누락처럼 입력 자체를 복구할 수 없는 경우만 `TERMINAL_FAILED`로 격리하였습니다.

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
        Engine->>Engine: 검수된 혜택·한도·1년 가치 계산
        Engine-->>API: 후보·근거·AI 적합도
        API->>DB: 계산 결과 + Outbox 저장 후 commit
        Outbox->>DB: 미발행 메시지 claim
        Outbox-->>Web: SSE 갱신 가능 상태
    else 이미 처리한 이벤트
        DB-->>API: 기존 계산 결과
    end
    API-->>Source: 같은 업무 결과
```

결제 이벤트와 외부 발행 메시지는 하나의 DB 커밋에 함께 저장하도록 구성하였습니다. 워커는 실행할 행을 `PROCESSING`으로 짧게 임대한 뒤 잠금을 해제하므로 외부 호출 동안 DB 행을 점유하지 않습니다. 중단된 작업은 임대 만료 뒤 다시 가져오며, 같은 이벤트가 재전송되면 기존 업무 결과를 반환합니다.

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
| 계산 결과 | `benefit_calculation_runs`, `benefit_calculation_entries` | 실행 단위, 카드별 후보, 계산 시점 XAI 설명 스냅샷 |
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
| `GET` | `/api/v1/user/portfolio/optimization` | 보유 카드 단독·주/보조 사용 진단 |
| `GET` | `/api/v1/user/portfolio/kb-options` | 최근 결제에 대한 KB 카드 교체 후보 |
| `GET` | `/api/v1/user/merchant-map/places` | GPS 주변 가맹점과 카테고리 |
| `GET` | `/api/v1/user/merchant-map/places/{id}/recommendations` | 보유카드 가맹점 추천 |
| `GET` | `/api/v1/public/naver-map/static` | 인증값을 서버에 보관하는 지도 이미지 폴백 |
| `POST` | `/api/v1/user/coach/plans` | 자연어 소비계획 구조화 |
| `GET` | `/api/v1/user/reports/monthly/{ym}` | 월간 혜택과 공개통계 추정 위치 |
| `POST` | `/api/v1/user/recommendation-events` | 노출·열람·숨김·수락·발급 연결 이벤트 |
| `GET` | `/api/v1/user/event-stream` | 계산 완료 SSE |
| `POST` | `/api/v1/internal/public-data/merchant-sync` | 가맹점 공개데이터 동기화 요청 |
| `GET` | `/api/v1/internal/public-data/merchant-sync/status` | 동기화 이력과 처리 상태 |

모든 오류 응답에는 RFC 7807 형식과 `request_id`를 포함하였습니다. 쓰기 API는 중복·지연·순서 변경을 전제로 설계하였습니다.

---

## 9. 공공데이터와 외부 출처

### 카드·브랜드·상품

| 데이터 | 출처 | 사용 범위 |
| --- | --- | --- |
| KB국민카드 상품과 혜택 | [KB국민카드 공식 상품 목록](https://card.kbcard.com/CRD/DVIEW/HCAM0101) | 상품 정보, 검수된 카드 조건과 공식 링크 |
| KB CI | [KB금융그룹 CI](https://www.kbfg.com/kor/about/corporate/ci.htm) | 색상·심볼 사용 원칙 |
| 스타프렌즈 | [KB금융그룹 스타프렌즈](https://www.kbfg.com/kor/about/corporate/character/star-friends.htm) | 캐릭터 성격과 공식 자산 |
| 캐릭터 세계관 | [KB골든라이프 캐릭터 소개](https://omoney.kbstar.com/quics?page=C102269) | 화면별 캐릭터 역할 |

### 지도와 가맹점

| 데이터 | 출처 | 사용 범위 |
| --- | --- | --- |
| 카드 가맹점 기본정보 | 한국조폐공사 `cardFranchisesV3/cardV3` | 제공기관·기준일·법정동별 가맹점 |
| 검수 기준 가맹점 | KB Re:Turn 버전 관리 시드 | 공공데이터 미수집 구간의 지도·업종·좌표 기준값 |
| 별도 가맹점 DB | 내부 버전 고정 지도 읽기 API | 지도 후보의 매장·업종·좌표 보강에만 사용 |
| 지도 | [NAVER Cloud Maps](https://www.ncloud.com/product/applicationService/maps) | GPS 주변 지도와 마커 |
| GPS 미확인 폴백 | 서울특별시 영등포구 국제금융로8길 26 | KB국민은행 본점 주변 화면 |

한국조폐공사 인증키는 `KOMSCO_SERVICE_KEY` 환경변수로만 주입하도록 구성하였습니다. 대표전화는 마스킹하였으며, 사업자번호와 원 전화번호는 저장하지 않도록 제한하였습니다.

### 공개 통계 기반 비교 그룹

| 출처 | 기준 정보 | Re:Turn에서의 사용 |
| --- | --- | --- |
| [경기도 카드 소비 데이터](https://www.data.go.kr/data/15128475/fileData.do) | 공표 10,825개 집계행 · 성별·연령별·업종별 매출금액·건수 | 관측 기반과 대표 소비 바구니 |
| [인천광역시 금융통계데이터](https://www.data.go.kr/data/15108981/openapi.do) | 성별·연령별 신용·체크카드 월 소비 | 소비 구조 교차확인 |
| [여신금융협회 월별 신용카드 이용실적](https://www.crefia.or.kr/portal/infocenter/statistics/creditcardMonthResultUpdateView.xx) | 카드사별 이용금액·회원·매수 | 카드 이용규모 보정 |
| [한국은행 2025년도 지급결제보고서](https://www.bok.or.kr/portal/bbs/P0000600/view.do?menuNo=200722&nttId=10097493) | 비현금 지급수단 이용 동향 | 전체 지급수단 보정 |

> 공개데이터에는 실제 KB 회원의 혜택 순위가 포함되지 않았습니다. Re:Turn의 백분위는 공개 소비 구조에 KB카드 혜택을 적용한 **추정 결과**로 구성하였습니다.

---

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/readme-part-04-dark.svg">
  <img src="./docs/assets/readme-part-04.svg" width="100%" alt="PART 04 신뢰, 보안, 운영 기준 — 금융 정합성, 접근 통제, 검증 체계">
</picture>

## 10. 보안과 금융 정합성

### 트랜잭션 경계

DB 저장과 외부 메시지 발행은 하나의 ACID 트랜잭션으로 묶을 수 없다고 판단하였습니다. 이에 업무 데이터와 Outbox 레코드를 같은 DB commit에 저장하고, 워커가 발행되지 않은 메시지를 안전하게 재처리하도록 구성하였습니다.

```text
BEGIN
  payment_transaction_events INSERT
  payment_transactions_current UPSERT
  benefit_calculation_runs INSERT
  benefit_calculation_entries INSERT
  outbox_messages INSERT
COMMIT

Worker: due outbox → 짧은 처리 임대 → 잠금 해제 → 업무 실행 → published
Consumer: idempotency key로 같은 업무 결과 한 번만 반영
```

처리 임대는 15분 뒤 만료되며, 일시 오류는 최대 8회까지 간격을 늘려 다시 처리합니다. 허용 목록에 없는 이벤트는 성공으로 넘기지 않고 확인이 필요한 상태로 분리합니다.

### DB가 직접 지키는 업무 규칙

- 취소·정정에는 원승인 식별자가 반드시 존재해야 합니다.
- 결제금액은 0원이 될 수 없고 실제 수혜액·계산 혜택·놓친 혜택은 음수가 될 수 없습니다.
- 한 거래의 계산 실행 번호는 중복될 수 없습니다.
- 같은 카드의 정책 유효기간은 서로 겹칠 수 없습니다.
- 추천 신뢰도와 Outbox 상태·재처리 횟수는 허용 범위를 벗어날 수 없습니다.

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

## 11. 로컬 실행과 개발

### 요구사항

- Docker Engine + Docker Compose v2
- 또는 Python 3.12, Node.js 22, PostgreSQL 16, Redis 7

### Docker Compose 실행

```bash
cp .env.example .env

# 반드시 서로 다른 난수로 교체
# APP_SECRET=
# EVENT_HMAC_SECRET=
# POSTGRES_PASSWORD=
# REDIS_PASSWORD=

docker compose up -d --build
```

브라우저에서 [http://localhost:18080](http://localhost:18080)을 엽니다.

```bash
curl http://localhost:18080/health/live
curl http://localhost:18080/health/ready
```

### 백엔드만 실행

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

개발 기본값에는 SQLite를 사용하였습니다. PostgreSQL 동작과 RLS는 Compose 환경에서 검증하도록 구성하였습니다.

### 프론트엔드만 실행

```bash
cd frontend
npm ci

# .env.local
# API_PROXY_TARGET=http://127.0.0.1:8000

npm run dev
```

### 환경변수

| 변수 | 필수 | 설명 |
| --- | --- | --- |
| `APP_SECRET` | 운영 | 체험 세션 토큰 서명 |
| `EVENT_HMAC_SECRET` | 운영 | 내부 결제 이벤트 서명 |
| `DATABASE_URL` | 운영 | PostgreSQL async URL |
| `REDIS_URL` | 운영 | Redis 연결 |
| `PUBLIC_APP_URL` | 운영 | CORS와 공개 URL |
| `KOMSCO_SERVICE_KEY` | 동기화 시 | 한국조폐공사 API 키 |
| `MAP_MERCHANT_LEDGER_ENABLED` | 선택 | 지도 전용 별도 가맹점 DB 연계 여부 |
| `MAP_MERCHANT_LEDGER_BASE_URL` | 선택 | 내부 버전 고정 지도 읽기 API 주소 |
| `NAVER_MAPS_CLIENT_ID` | 지도 | NAVER Maps Client ID |
| `NAVER_MAPS_CLIENT_SECRET` | 서버 연계 시 | NAVER Maps 비밀값 |
| `LLM_ENABLED` | 선택 | NVIDIA NIM 기반 코치 연결 여부 |
| `LLM_BASE_URL` | 선택 | NVIDIA NIM OpenAI 호환 API URL |
| `LLM_API_KEY` | 선택 | 런타임 비밀값 |
| `LLM_MODEL` | 선택 | 운영 승인 모델명 |
실제 값은 [`.env.example`](.env.example)의 형식을 따르되 저장소에 commit하지 않도록 구성하였습니다.

---

## 12. 테스트와 품질 기준

### 실행 명령

```bash
cd backend
ruff check app tests
pytest -q

cd ../frontend
npm run lint
npm test -- --run
npm run build
```

### 현재 검증 범위

| 영역 | 검증 |
| --- | --- |
| 카드 정책 | 검수된 각 정책의 정상 경로, 다구간 실적과 실적 제외 경로 |
| 월 한도 | 한도 소진 후 혜택 0원, 1년 혜택 상한 적용 |
| 정합성 | 중복 이벤트, 취소, 정정, 원승인 참조 |
| 재현성 | 같은 입력·버전의 계산 해시 일치 |
| AI | 적합도 가중치 100%, AI 조회 전후 금액 불변 |
| 공개통계 | 연령·성별·전체 그룹, 미지원 집단 숨김 |
| 카드 사용 진단 | 보유 카드 단독·주/보조 사용과 교체 후보 산출 |
| 소비 코치 | 다음 혜택 구간과 예정 소비 배분 금액 |
| 지도 | 위치 폴백, 업종 정규화, 핀 클러스터, 공공·검수 기준·별도 가맹점 DB |
| 프론트 | 카드 이미지, 포맷, 위치, 지도 로더, 브랜드 |
| 빌드 | Next.js production build와 TypeScript |

**현재 결과**

- Backend: **202 passed**
- Frontend: **29 passed**
- Next.js production build: **passed**

### 브라우저 인수 기준

- 390×844, 430×932, 768px, 데스크톱 확인
- 로그인부터 혜택 상세·지도·월간 보고서 흐름 확인
- 키보드 탐색과 스크린리더 레이블
- 숫자 대비와 최소 터치 영역
- `prefers-reduced-motion`에서 의미 없는 반복 모션 제거
- 브라우저 콘솔 오류 0건

---

## 13. 오픈소스·폰트·브랜드 권리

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

lockfile을 기준으로 사용 중인 패키지와 라이선스를 함께 확인하였습니다.

### KBFG 전용 폰트

화면에는 제공받은 `KBFGText-Light`와 `KBFGText-Medium` 웹폰트를 사용하였습니다. 폰트 파일은 저장소에 포함하지 않도록 구성하였습니다.

### CI·캐릭터·카드 이미지

KB CI, 스타프렌즈, KB국민카드 이미지는 KB AI Challenge 2026 허가 범위에서 사용하였습니다. 공식 자산은 임의로 변형하지 않았으며, 상품 혜택과 발급 가능 여부는 공식 KB국민카드 안내를 우선하도록 구성하였습니다.

---

## 14. 프로젝트 문서

- [시스템 설계](docs/ARCHITECTURE.md)
- [데이터와 출처](docs/DATA_SOURCES.md)
- [서비스 확인과 운영 원칙](docs/OPERATIONS.md)
- [제품 명세와 발표 근거](docs/SUBMISSION.md)

---

<p align="center">
  <strong>KB Re:Turn · KB AI Challenge 2026</strong><br/>
  고객의 잃어버린 혜택도, 흩어진 결제액도 KB로 Re:Turn.
</p>
