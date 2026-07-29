# 정책 시드 데이터

이 디렉터리의 JSON은 실행 중 수집한 캐시가 아니라, **출처와 기준일을 검수한 배포 입력값**이다. JSON 표준은 주석을 허용하지 않으므로 필드 의미와 변경 규칙을 이 문서에서 관리한다.

## `kb_cards.json`

KB국민카드 추천·혜택 계산에 사용하는 정책 카탈로그다.

- `code`: 내부에서 변하지 않는 `KB-` 접두 상품 코드
- `name`, `card_type`, `annual_fee_krw`: 고객 표시와 연간 순혜택 계산의 기본정보
- `recommendation_eligible`: 발급 중단 상품의 신규 추천·발급 이동 차단값
- `policy_version`, `effective_from`: 거래시점에 적용할 정책 버전과 시작일
- `source_url`, `source_checked_at`: 공식 상품 원문과 마지막 확인일
- `source_sha256`: 로드 시 정규화된 상품 정책으로 다시 계산되는 원문 해시
- `performance_exclusions`: 카드 공통 실적 제외업종
- `rules`: 업종·결제수단·전월실적·할인율·월 한도를 계산 가능한 형태로 옮긴 규칙

`stack_group`이 같은 규칙은 중복 적용하지 않고 혜택이 가장 큰 한 건만 채택한다. 서로 다른 그룹만 합산할 수 있다.

## `comparison_cards.json`

고객이 실제 결제에 사용한 타사 카드의 공개 표시정보다. 이 파일의 상품은 추천 후보나 타사 혜택 추정에 사용하지 않는다.

- `issuer_code`, `issuer_name`: 카드사 식별정보
- `product_code`, `product_name`, `display_name`: 고객 거래에 표시할 상품정보
- `disclosure_scope`: 상품명 공개 범위
- `benefits_inferred`: 항상 `false`; 타사 혜택을 생성하지 않는다는 명시값
- `source_url`: 상품 확인에 사용한 공식 출처

## 변경 절차

1. 공식 상품 원문과 발급 가능 여부를 확인한다.
2. 기존 `policy_version` 행을 덮어쓰지 않고 새 버전을 만든다.
3. 정상·실적 미달·한도 소진·제외업종·정책 경계일 Golden Test를 추가한다.
4. 동일 입력의 계산 해시 결정성과 30종 이상·KB 코드 제한 검사를 실행한다.
5. 출처 확인일과 `docs/DATA_SOURCES.md`를 같은 커밋에서 갱신한다.

실제 개인정보, API 키, 원본 카드번호, 회사 전용 WOFF는 이 디렉터리에 저장하지 않는다.
