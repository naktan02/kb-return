# 한국조폐공사 카드 가맹점 기본정보 연계

## 계약

| 항목 | 값 |
| --- | --- |
| 서비스 | 한국조폐공사 카드 가맹점 기본정보 V3 |
| 방식 | REST |
| 포맷 | JSON 기본, XML 대응 |
| Base URL | `https://apis.data.go.kr/B190001/cardFranchisesV3` |
| 기능 | `GET /cardV3` |
| 호출한도 | 개발계정 일 10,000회 |
| 인증 | 공공데이터포털 일반 인증키 |

인증키는 `KOMSCO_SERVICE_KEY`에만 저장한다. 예제·테스트·로그·Git에는 실제 키를 쓰지 않는다.

## 요청 매핑

| 공공데이터 변수 | 내부 의미 |
| --- | --- |
| `page` | 페이지 번호 |
| `perPage` | 페이지 크기, 운영 기본 500 |
| `cond[pvsn_inst_cd::EQ]` | 제공기관 코드 |
| `cond[crtr_ymd::EQ]` | 스냅샷 기준일 |
| `cond[emd_cd::EQ]` | 법정동 코드 앞 8자리 |
| `returnType` | `JSON` |

문서의 샘플 조건은 데이터가 없는 시점이 있을 수 있으므로 동기화 전에 `matchCount`를 확인한다. 페이지 종료 판정은 전체 데이터의 `totalCount`보다 필터 결과인 `matchCount`를 우선한다.

## 실제 V3 응답 매핑

| 원천 필드 | 내부 필드 | 처리 |
| --- | --- | --- |
| `frcs_nm` | `merchant_name` | 공백 정규화 |
| `frcs_addr` + `frcs_dtl_addr` | `normalized_address` | 중복 상세주소 제거 후 결합 |
| `ksic_cd_nm` | `merchant_category` | 원 분류 보존 |
| `lat` | `latitude` | Decimal 범위 검증 |
| `lot` | `longitude` | Decimal 범위 검증 |
| `emd_cd` | `emd_code` | 법정동 스코프 |
| `frcs_rprs_telno` | `phone_number_masked` | 마스킹 후 저장 |
| `brno` | 미저장 | 원문 저장 전 제거 |

## 동기화 파이프라인

```text
관리 API 요청
  → Outbox KOMSCO_MERCHANT_SYNC_REQUESTED
  → Worker 페이지 수집
  → 응답 SHA-256
  → 필드 검증·최소화
  → public_merchant_records 스냅샷 upsert
  → merchant_places 정규화/provenance upsert
  → 완료·오류 건수 기록
```

스냅샷의 업무키는 `source + 제공기관 + 기준일 + 법정동 + 정규화 상호/주소`로 만든다. 내용이 바뀌면 같은 업무키의 원문 해시와 `last_seen_at`을 갱신한다.

## 지도·업종 정규화

- 지도 공급자: NAVER Maps JavaScript API v3 (`ncpKeyId`)
- 위치: 브라우저 GPS 동의 시 고객 좌표, 미동의 시 서비스 기본 중심점
- 조회: 반경 1km·3km·5km, 거리순 최대 150건
- 추천: 해당 고객의 `owned_cards`에 포함된 KB국민카드만 규칙 엔진으로 비교
- 업종: KOMSCO `ksic_cd_nm`과 CardPicker 가맹점 분류를 공통 표준 코드로 변환

표준 분류는 카페, 편의점, 베이커리, 배달, 음식점, 마트, 병원·약국,
뷰티, 주유, 교육, 숙박, 레저, 통신, 문화, 쇼핑, 교통, 지역 가맹점으로
구성한다. 원천 분류는 provenance에 보존하고 화면 필터와 계산에는 표준
코드만 사용한다.

## 실행

```bash
curl -X POST https://kbreturn-aichallenge-demo.825722.xyz/api/v1/internal/public-data/card-franchises/sync \
  -H "Content-Type: application/json" \
  -H "X-Internal-Key: $EVENT_HMAC_SECRET" \
  -d '{
    "provider_code": "I0000004",
    "criterion_date": "20260401",
    "emd_codes": ["11680101"],
    "per_page": 500,
    "max_pages": 20
  }'
```

실행 전 해당 조건의 `matchCount`와 기준일을 운영자가 확인한다. 일일 한도 보호를 위해 기본 최대 페이지를 20으로 제한한다.

## 검증 결과

2026-07-29 실제 API를 읽기 전용으로 호출해 다음을 확인했다.

- 응답 필드명과 JSON 구조
- 필터 결과의 페이지 수와 응답 해시
- `frcs_nm/frcs_addr/ksic_cd_nm/lat/lot` 정규화 성공
- 전화번호·사업자번호 최소화
- 인증키가 오류와 구조화 로그에 포함되지 않음
