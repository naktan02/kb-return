# KB Re:Turn

> 놓친 혜택은 확인하고, 다음 결제는 더 똑똑하게.

KB Re:Turn은 카드 승인 이벤트의 실제 수혜액과 거래시점 KB국민카드 정책을 대사해, 고객이 놓친 혜택과 다음 결제수단을 설명하는 모바일 금융습관 코치입니다. 추천 후보는 검수된 KB국민 신용·체크카드로 한정하며, 현재 30종을 기준 정책 원장으로 운영하고 상품을 중단 없이 확장할 수 있습니다.

실서비스: [https://kbreturn-aichallenge-demo.825722.xyz/](https://kbreturn-aichallenge-demo.825722.xyz/)

## 무엇이 다른가

- 경쟁사 혜택을 추측하지 않습니다. 거래 이벤트의 `actual_reward_amount`만 원장값으로 사용합니다.
- “취향이 비슷한 사람이 좋아한 카드”가 아니라 승인·실적·한도·제외조건을 적용한 정책 대사 결과를 제시합니다.
- LLM은 자연어 소비 의도와 4개 소비 에이전트의 다음 소비 맥락을 해석합니다. 카드 코드·거래 금액·혜택·한도는 결정론적 엔진만 확정합니다.
- 이벤트 원장과 계산원장은 append-only로 보존하고, 현재 상태는 별도 프로젝션으로 관리합니다.
- 한국조폐공사 카드 가맹점 기본정보를 기준일·지역 단위 스냅샷으로 동기화해 지도 추천의 출처를 남깁니다.

## 주요 흐름

1. 첫 화면에서 **살펴보러 가기**를 누릅니다.
2. 연령·성별·직업·취향이 다른 4개 소비 시나리오 중 하나를 고르고, 별도 정보 입력 없이 **로그인 하기**를 누릅니다.
3. 타사 카드로 스타벅스에서 20,000원을 결제한 거래를 엽니다.
4. **노리2 체크카드(KB Pay) 이용 시 혜택 2,000원**과 실제 수혜액의 차이를 확인합니다.
5. 계산근거에서 전월실적, 적용 규칙, 한도 전후값과 정책 해시를 봅니다.
6. 혜택 내비게이터와 공공데이터 가맹점 지도로 다음 결제 카드를 확인합니다.
7. 자연어 소비계획을 입력하고 예산 안에서만 배분된 전략을 확인합니다.
8. 월간 성적표와 동년배 백분위를 확인한 뒤 **발급하러 가기**로 이동합니다.

서비스의 이름·거래·동년배 통계는 개인정보가 포함되지 않은 테스트 데이터입니다.

## 구현 범위

### 고객 경험

- `/`: 제품 소개와 개인정보 입력 없는 시작 흐름
- `/workspace/return`: 오늘의 리턴과 월간 포착률
- `/workspace/replay/[id]`: 건별 정책 대사와 계산근거
- `/workspace/navigator`: 전월실적·혜택한도·소진율
- `/workspace/map`: 한국조폐공사 가맹점 기반 보유카드 추천
- `/workspace/coach`: 과소비를 유도하지 않는 예정 지출 배분
- `/workspace/report/[ym]`: 월말 성적표·백분위·스타프렌즈 보상
- `/workspace/cards`: 정책 기준일에 동결한 확장형 KB국민카드 원장

### 금융 원장

- 승인·취소·정정 append-only 이벤트
- Inbox 멱등성, Transactional Outbox, at-least-once 전달
- 원승인 참조, 지연·중복·순서역전 입력 전제
- 변경 불가능한 계산 결과와 재현 가능한 입력·출력 해시
- PostgreSQL RLS 사용자 분리와 최소권한 런타임 역할
- 일별 대사·감사 이벤트·배포 버전 추적

### AI 소비 에이전트

| 시나리오 | 생활 맥락 | 카드 포트폴리오 |
| --- | --- | --- |
| 20대 서비스 기획자 | 카페·문화·간편결제 | KB 2종 + 타사 2종 |
| 40대 제조업 팀장 | 마트·교육·주유·가족외식 | KB 2종 + 타사 2종 |
| 30대 소프트웨어 엔지니어 | 해외여행·교통·구독 | KB 2종 + 타사 2종 |
| 50대 카페 운영자 | 동네상권·건강·외식 | KB 2종 + 타사 2종 |

비동기 워커는 활성 세션마다 지속적으로 승인 이벤트를 추가합니다. 기본 추론기는 페르소나 취향·KST 시간대·활동 다양성을 특징으로 사용하는 설명 가능한 로컬 컨텍스트 모델입니다. 승인된 OpenAI 호환 게이트웨이가 연결되면 다음 소비 맥락의 **인덱스만** strict JSON Schema로 선택합니다. 가맹점·금액·카드·실제 수혜액은 검수된 시나리오 목록에서 결정론적으로 생성하며, LLM 오류·타임아웃·범위 밖 인덱스는 로컬 모델로 폴백합니다. 선택 출처·모델·프롬프트·스키마 버전·신뢰도는 `audit_events`에 남습니다.

### 공공데이터

- 제공기관: 한국조폐공사
- 서비스: 카드 가맹점 기본정보 V3
- 엔드포인트: `GET /B190001/cardFranchisesV3/cardV3`
- 동기화 키: 제공기관, 기준일자, 법정동 앞 8자리
- 저장 방식: 원문 응답 해시 + 최소화된 스냅샷 + 정규화 가맹점
- 민감 최소화: 대표전화는 마스킹, 사업자번호와 원 전화번호는 저장 전 제거
- 인증키: 환경변수 `KOMSCO_SERVICE_KEY`로만 주입하며 Git·로그·오류에 노출하지 않음

세부 계약은 [공공데이터 연계 명세](docs/PUBLIC_DATA_INTEGRATION.md)를 참고하세요.

## 기술 구성

| 영역 | 구성 |
| --- | --- |
| 웹 | Next.js 16, React 19, TypeScript, Motion, NAVER Maps JavaScript API v3 |
| API | FastAPI, Pydantic v2, SQLAlchemy 2 async |
| 계산 | Decimal/정수 KRW 기반 순수 결정론 엔진 |
| 데이터 | PostgreSQL 16 + PostGIS, Redis |
| 운영 | Nginx, Docker Compose, Cloudflare Tunnel |
| AI | 로컬 컨텍스트 모델, OpenAI 호환 게이트웨이, strict JSON Schema, 감사 원장 |
| 품질 | Pytest 143건, Vitest 8건, Ruff, TypeScript, Playwright |

## 로컬 실행

요구사항은 Docker Compose v2입니다.

```bash
cp .env.example .env
# APP_SECRET, HMAC, DB/Redis 비밀번호를 각각 다른 난수로 교체
# KOMSCO_SERVICE_KEY는 공공데이터 동기화 때만 입력
docker compose up -d --build
```

브라우저에서 `http://localhost:18080`을 엽니다.

```bash
curl http://localhost:18080/health/live
curl http://localhost:18080/health/ready
```

KBFG WOFF 두 종은 저장소에 포함되지 않습니다. `.env`의 `KB_FONT_DIR`이 가리키는 디렉터리에 다음 파일을 두면 게이트웨이가 읽기 전용으로 제공합니다.

```text
KBFGText-Light.woff
KBFGText-Medium.woff
```

폰트가 없어도 시스템 폰트 폴백으로 기능은 동작합니다.

## 개발 검증

```bash
cd backend
pip install -r requirements-dev.txt
ruff check app tests
pytest -q

cd ../frontend
npm ci
npm run lint
npm test -- --run
npm run build
```

공공데이터 키, WOFF/WOFF2, 실제 개인정보, `.env`는 자동·수동으로 Git 포함 여부를 확인합니다.

## API 요약

| 메서드 | 경로 | 설명 |
| --- | --- | --- |
| POST | `/api/v1/demo/session` | 선택한 AI 소비활동 프로필 세션 |
| GET | `/api/v1/demo/scenarios` | 선택 가능한 4개 AI 소비활동 프로필 |
| POST | `/api/v1/internal/payment-events` | HMAC·멱등 승인/취소/정정 수신 |
| GET | `/api/v1/user/replays` | 혜택 리플레이 |
| GET | `/api/v1/user/navigator` | 실적·한도 내비게이터 |
| GET | `/api/v1/user/merchant-map/places` | 공공데이터 가맹점 추천 |
| POST | `/api/v1/user/coach/plans` | 구조화 소비계획 |
| GET | `/api/v1/user/reports/monthly/{ym}` | 월간 성적표 |
| POST | `/api/v1/internal/public-data/card-franchises/sync` | 스냅샷 동기화 작업 |

OpenAPI는 `/api/docs`, 원문 스키마는 `/api/openapi.json`에서 제공합니다.

## 정책 운영 원칙

- 카드 정책은 런타임 웹 스크래핑으로 변경하지 않습니다.
- 정책 변경은 출처 확인 → 정책 시드 수정 → Golden Test → 이중검수 → 새 버전 배포 순서로만 반영합니다.
- 발급 중단 상품은 계산 재현용으로 보존하되 `recommendation_eligible=false`로 전환합니다.
- 실제 수혜액이 없으면 비교 불가로 표시하며 0원이라고 추정하지 않습니다.
- 추가 소비를 권하지 않고 고객이 입력한 예정 지출 안에서만 조합합니다.
- CTA는 공식 KB국민카드 상품·신청 URL만 사용합니다.

## 문서

- [개발명세](docs/DEVELOPMENT_SPEC.md)
- [아키텍처와 정합성](docs/ARCHITECTURE.md)
- [API·이벤트 계약](docs/API.md)
- [공공데이터 연계 명세](docs/PUBLIC_DATA_INTEGRATION.md)
- [데이터 출처 원장](docs/DATA_SOURCES.md)
- [개인정보·보안 설계](docs/SECURITY_PRIVACY.md)
- [운영·배포·롤백](docs/OPERATIONS.md)
- [평가기준 추적표](docs/EVALUATION_TRACEABILITY.md)
- [제품 살펴보기·3분 발표 대본](docs/DEMO_SCRIPT.md)
- [ADR](docs/adr/0001-deterministic-ledger.md)

## 제출 산출물

- [14장 발표자료](artifacts/KB_ReTurn_발표자료.pptx)
- [발표자료 PDF](artifacts/KB_ReTurn_발표자료.pdf)
- [1080×1350 개인화 카드뉴스](artifacts/KB_ReTurn_카드뉴스_1080x1350.png)
- 발표자료와 카드뉴스는 `python scripts/generate_deliverables.py`로 재생성할 수 있습니다.

## 브랜드와 권리

KB금융그룹 CI, KB국민카드 브랜드, KBFG 전용 폰트와 스타프렌즈는 허가된 KB AI Challenge 2026 프로토타입 범위에서 사용합니다. 공식 자산은 임의 변형하지 않고, 저장소에는 재배포가 허용된 웹 자산만 포함했습니다. WOFF는 항상 외부 읽기 전용 런타임 자산으로 유지합니다.

본 저장소는 실카드 발급·결제 승인을 수행하지 않는 데모입니다. 금융상품의 최종 혜택·발급 가능 여부는 각 공식 상품 안내장과 약관을 우선합니다.
