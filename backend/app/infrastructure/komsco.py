from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from app.core.config import Settings


class KomscoGatewayError(RuntimeError):
    pass


@dataclass(frozen=True)
class KomscoPage:
    page: int
    per_page: int
    total_count: int
    records: list[dict[str, Any]]
    response_hash: str


class KomscoCardFranchiseGateway:
    """Adapter for 한국조폐공사 카드 가맹점 기본정보 `/cardV3`.

    The service key is intentionally held as SecretStr and is never included in
    log fields or exception messages.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def fetch_page(
        self,
        *,
        page: int,
        per_page: int,
        provider_code: str,
        criterion_date: str,
        emd_code: str,
    ) -> KomscoPage:
        service_key = self.settings.komsco_service_key.get_secret_value()
        if not service_key:
            raise KomscoGatewayError("KOMSCO_SERVICE_KEY가 구성되지 않았습니다.")
        params = {
            "serviceKey": service_key,
            "page": page,
            "perPage": per_page,
            "cond[pvsn_inst_cd::EQ]": provider_code,
            "cond[crtr_ymd::EQ]": criterion_date,
            "cond[emd_cd::EQ]": emd_code,
            "returnType": "JSON",
        }
        endpoint = f"{self.settings.komsco_api_base_url.rstrip('/')}/cardV3"
        try:
            async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
                response = await client.get(endpoint, params=params)
            if response.status_code != 200:
                raise KomscoGatewayError(
                    f"공공데이터 API가 HTTP {response.status_code}를 반환했습니다."
                )
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise KomscoGatewayError("공공데이터 API 응답을 처리하지 못했습니다.") from exc

        records = payload.get("data")
        if not isinstance(records, list):
            nested = payload.get("response", {}).get("body", {})
            items = nested.get("items", {})
            records = items.get("item", []) if isinstance(items, dict) else items
        if isinstance(records, dict):
            records = [records]
        if not isinstance(records, list):
            raise KomscoGatewayError("공공데이터 API 응답에 가맹점 목록이 없습니다.")
        canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        return KomscoPage(
            page=int(payload.get("page", page)),
            per_page=int(payload.get("perPage", per_page)),
            total_count=int(
                payload.get("matchCount")
                or payload.get("totalCount")
                or payload.get("response", {}).get("body", {}).get("totalCount")
                or len(records)
            ),
            records=[record for record in records if isinstance(record, dict)],
            response_hash=hashlib.sha256(canonical.encode()).hexdigest(),
        )


NAME_KEYS = (
    "mrhst_nm",
    "frcs_nm",
    "card_frcs_nm",
    "상호명",
    "가맹점명",
    "merchantName",
)
ROAD_ADDRESS_KEYS = (
    "road_nm_addr",
    "frcs_addr",
    "도로명주소",
    "roadAddress",
    "addr",
)
DETAIL_ADDRESS_KEYS = ("frcs_dtl_addr", "상세주소", "detailAddress")
LOT_ADDRESS_KEYS = ("lotno_addr", "지번주소", "lotAddress")
CATEGORY_KEYS = (
    "inds_nm",
    "ksic_cd_nm",
    "업종명",
    "merchantCategory",
    "frcs_type_nm",
)
PHONE_KEYS = ("telno", "frcs_rprs_telno", "전화번호", "phoneNumber")
LATITUDE_KEYS = ("lat", "latitude", "위도")
LONGITUDE_KEYS = ("lot", "lng", "longitude", "경도")
MINIMIZED_RAW_FIELDS = {
    "brno",
    "frcs_rprs_telno",
    "telno",
    "전화번호",
    "phoneNumber",
}


def first_value(record: dict[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        value = record.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def normalized_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def decimal_or_none(value: str) -> Decimal | None:
    if not value:
        return None
    try:
        parsed = Decimal(value)
    except InvalidOperation:
        return None
    return parsed if Decimal("-180") <= parsed <= Decimal("180") else None


def mask_phone(value: str) -> str | None:
    digits = re.sub(r"\D", "", value)
    if len(digits) < 8:
        return None
    return f"{digits[:3]}-****-{digits[-4:]}"


def normalize_public_record(
    record: dict[str, Any],
    *,
    provider_code: str,
    criterion_date: str,
    emd_code: str,
) -> dict[str, Any] | None:
    name = normalized_space(first_value(record, NAME_KEYS))
    road = normalized_space(first_value(record, ROAD_ADDRESS_KEYS))
    detail = normalized_space(first_value(record, DETAIL_ADDRESS_KEYS))
    if road and detail and detail not in road:
        road = f"{road} {detail}"
    lot = normalized_space(first_value(record, LOT_ADDRESS_KEYS))
    if not name or not (road or lot):
        return None
    raw_canonical = json.dumps(record, ensure_ascii=False, sort_keys=True, default=str)
    raw_hash = hashlib.sha256(raw_canonical.encode()).hexdigest()
    address = road or lot
    canonical_key = hashlib.sha256(
        f"{name.casefold()}|{address.casefold()}|{emd_code}".encode()
    ).hexdigest()
    source_record_key = hashlib.sha256(
        f"{provider_code}|{criterion_date}|{emd_code}|{name.casefold()}|{address.casefold()}".encode()
    ).hexdigest()
    minimized_raw_payload = {
        key: value for key, value in record.items() if key not in MINIMIZED_RAW_FIELDS
    }
    return {
        "source_record_key": source_record_key,
        "canonical_key": canonical_key,
        "merchant_name": name,
        "road_address": road or None,
        "lot_address": lot or None,
        "normalized_address": address,
        "merchant_category": first_value(record, CATEGORY_KEYS) or None,
        "phone_number_masked": mask_phone(first_value(record, PHONE_KEYS)),
        "latitude": decimal_or_none(first_value(record, LATITUDE_KEYS)),
        "longitude": decimal_or_none(first_value(record, LONGITUDE_KEYS)),
        "raw_payload": minimized_raw_payload,
        "raw_payload_hash": raw_hash,
    }
