# 데이터 출처 원장

## KB국민카드 정책

- 기준일: 2026-07-29
- 정책 버전: `2026-07-29.1`
- 상위 출처: [KB국민카드 카드 한눈에보기](https://card.kbcard.com/CRD/DVIEW/HCAM0101)
- 상세 출처: `backend/app/data/kb_cards.json`의 상품별 `source_url`
- 무결성: 실행 시 각 정규화 정책문서와 전체 등록 상품 스냅샷 SHA-256 생성
- 운영 원칙: 상세 상품 안내장·약관 2인 교차검증 전에는 추천 비활성 상태로 취급

| No. | 코드 | 상품 | 구분 |
| ---: | --- | --- | --- |
| 1 | KB-ALL | ALL 카드 | 신용 |
| 2 | KB-WISH-DAILY | WE:SH Daily 카드 | 신용 |
| 3 | KB-MY-WISH | My WE:SH 카드 | 신용 |
| 4 | KB-WISH-TOGETHER | WE:SH Together 카드 | 신용 |
| 5 | KB-WISH-TRAVEL | WE:SH Travel 카드 | 신용 |
| 6 | KB-YOU-WITH | YOU With 카드 | 신용 |
| 7 | KB-YOU-WISH-UP | YOU Wish up 카드 | 신용 |
| 8 | KB-YOU-PRIME | YOU Prime 카드 | 신용 |
| 9 | KB-NEED-GLOBAL | NEED Global 카드 | 신용 |
| 10 | KB-KPASS-CREDIT | K-패스카드 | 신용 |
| 11 | KB-MARATHON | 마라톤카드 | 신용 |
| 12 | KB-AMEX-BLUE | American Express Blue Card | 신용 |
| 13 | KB-AMEX-ROSE | American Express Rose Gold Card | 신용 |
| 14 | KB-COUPANG-WOW | 쿠팡 와우 카드 | 신용 |
| 15 | KB-BIZ-PRIME | Biz Prime 카드 | 신용 |
| 16 | KB-HERITAGE-SKYPASS | HERITAGE Classic 스카이패스형 | 신용 |
| 17 | KB-GOODDAY | 굿데이카드 | 신용 |
| 18 | KB-EASY-ON | Easy on카드 | 신용 |
| 19 | KB-TOKTOK-WITH | 톡톡 with카드 | 신용 |
| 20 | KB-SKYPASS-PLATINUM | 스카이패스 KB국민 플래티늄카드 | 신용 |
| 21 | KB-ON-THE-GO | On the Go 체크카드 | 체크 |
| 22 | KB-YOUTH-CLUB | Youth Club 체크카드 | 체크 |
| 23 | KB-NORI2-KBPAY | 노리2 체크카드(KB Pay) | 체크 |
| 24 | KB-NORI2-GLOBAL | 노리2 체크카드(Global) | 체크 |
| 25 | KB-NORI2-PLAY | 노리2 체크카드(Play) | 체크 |
| 26 | KB-TRAVELERS-SPECIAL | 트래블러스 체크카드(스페셜) | 체크 |
| 27 | KB-TRAVELERS-TOSIM | 트래블러스 체크카드(토심이) | 체크 |
| 28 | KB-KPASS-CHECK | K-패스 체크카드 | 체크 |
| 29 | KB-CHECKCHECK | 첵첵 체크카드 | 체크 |
| 30 | KB-OUR-NEIGHBORHOOD | 우리동네 체크카드 | 체크 |

정책 변경 시 기존 행을 덮어쓰지 않고 새 `policy_version`과 유효기간을 추가한다. 발급 중단이 확인되면 과거 계산 재현은 유지하고 신규 추천만 차단한다.

## 비교 결제수단 마스터

- 기준일: 2026-07-29
- 대상: 삼성카드 4종, 신한카드 4종
- 원장: `backend/app/data/comparison_cards.json`
- 사용 범위: 고객 본인의 원 결제수단 식별과 공식 상품 출처 추적
- 계산 경계: 타사 정책은 계산하지 않고 승인 원장의 실제 수혜액만 사용
- 표시 경계: 인증된 고객의 거래 상세에서만 상품명을 표시

비교 카드 마스터는 KB 추천 카탈로그와 물리적으로 분리한다. `issuer_code`와
`card_product_code`를 별도 저장하고, 원문 해시로 기준일 스냅샷을 만든다.

## 한국조폐공사 가맹점

| 항목 | 내용 |
| --- | --- |
| 출처기관 | 한국조폐공사 |
| 데이터셋 | 카드 가맹점 기본정보 V3 |
| 포털 형식 | JSON/XML |
| 기준시점 | API의 `crtr_ymd` |
| 지역 | `emd_cd` 법정동 앞 8자리 |
| 무결성 | 페이지별 원문 SHA-256 |
| 갱신 | 운영자 승인 범위의 스냅샷 배치 |
| 라이선스 확인 | 공공데이터포털 이용조건을 배포 전 재확인 |

지도 표현 계층은 NAVER Maps JavaScript API v3를 사용한다. 공개 Client ID만
웹 빌드에 주입하고 Client Secret은 서버 환경변수에만 둔다. 동적 SDK 인증이나
네트워크 문제가 감지되면 서버가 NAVER Static Map API를 호출해 지도 이미지를
제공한다. 인증값은 요청 헤더에만 사용하며 브라우저 URL·응답·로그에 포함하지 않는다.
지도 렌더링 실패가 가맹점 조회와 보유카드 추천을 중단시키지 않도록 두 흐름을 분리한다.

## 브랜드 자산

| 자산 | 출처 | 저장 정책 |
| --- | --- | --- |
| KB CI | KB금융그룹 CI 소개 | 공식 웹 자산, 임의 변형 금지 |
| 스타프렌즈 | [KB국민은행 스타프렌즈 스토리](https://omoney.kbstar.com/quics?page=C102269) | 5종 성격·역할과 공식 웹 자산 반영 |
| 30종 카드 이미지 | KB국민카드 상품별 `img1.kbcard.com/ST/.../product/*_img.png` | 2026-07-29 상품명 교차검증 후 저장 |
| KBFG WOFF | 별도 제공 | Git 제외, 런타임 읽기 전용 마운트 |
