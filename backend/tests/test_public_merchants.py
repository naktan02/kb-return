"""한국조폐공사 응답 정규화·마스킹·신규/재관측 저장 흐름을 검증한다."""

from __future__ import annotations

from app.infrastructure.komsco import mask_phone, normalize_public_record


def test_public_merchant_record_is_normalized_and_hashed() -> None:
    normalized = normalize_public_record(
        {
            "가맹점명": "  국민   카페 ",
            "도로명주소": "서울특별시 강남구 테헤란로 1",
            "업종명": "카페",
            "전화번호": "02-1234-5678",
            "위도": "37.4981",
            "경도": "127.0276",
        },
        provider_code="I0000004",
        criterion_date="20230601",
        emd_code="11680108",
    )
    assert normalized is not None
    assert normalized["merchant_name"] == "국민 카페"
    assert normalized["phone_number_masked"] == "021-****-5678"
    assert len(normalized["canonical_key"]) == 64
    assert len(normalized["source_record_key"]) == 64


def test_public_merchant_without_name_or_address_is_rejected() -> None:
    assert (
        normalize_public_record(
            {"가맹점명": ""},
            provider_code="I0000004",
            criterion_date="20230601",
            emd_code="11680108",
        )
        is None
    )


def test_phone_is_masked_before_storage() -> None:
    assert mask_phone("010-1234-5678") == "010-****-5678"


def test_live_komsco_v3_fields_are_mapped_and_minimized() -> None:
    normalized = normalize_public_record(
        {
            "frcs_nm": "리턴 카페",
            "frcs_addr": "서울특별시 강남구 테헤란로 1",
            "frcs_dtl_addr": "1층",
            "ksic_cd_nm": "음식점 및 주점업",
            "frcs_rprs_telno": "02-1234-5678",
            "brno": "1234567890",
            "lat": "37.4981",
            "lot": "127.0276",
        },
        provider_code="I0000004",
        criterion_date="20260401",
        emd_code="11680101",
    )
    assert normalized is not None
    assert normalized["normalized_address"].endswith("1층")
    assert normalized["merchant_category"] == "음식점 및 주점업"
    assert normalized["phone_number_masked"] == "021-****-5678"
    assert "frcs_rprs_telno" not in normalized["raw_payload"]
    assert "brno" not in normalized["raw_payload"]
