"use client";

import {
  ChevronRight,
  LocateFixed,
  MapPinned,
  Monitor,
  ShieldCheck,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { CardVisual } from "@/components/card-visual";
import { ErrorState, LoadingState } from "@/components/loading";
import { MerchantMap } from "@/components/merchant-map";
import { useResource } from "@/hooks/use-resource";
import { endpoints } from "@/lib/api";
import {
  isLikelyDesktopBrowser,
  isUsableKoreaCoordinate,
  KB_HEADQUARTERS_LOCATION,
} from "@/lib/location";
import type { MerchantPlace } from "@/lib/types";
import styles from "./map.module.css";

const CATEGORY_OPTIONS = [
  ["all", "전체"],
  ["cafe", "카페"],
  ["convenience", "편의점"],
  ["food", "음식점"],
  ["grocery", "마트"],
  ["shopping", "쇼핑"],
  ["healthcare", "병원·약국"],
  ["bakery", "베이커리"],
  ["beauty", "뷰티"],
  ["gas", "주유"],
  ["delivery", "배달"],
  ["education", "교육"],
  ["accommodation", "숙박"],
  ["leisure", "레저"],
  ["telecom", "통신"],
  ["culture", "문화"],
  ["transit", "교통"],
  ["local", "지역 가맹점"],
] as const;

type LocationMode = "fallback" | "locating" | "gps";

export default function MapPage() {
  const [center, setCenter] = useState<{ lat: number; lng: number }>({
    lat: KB_HEADQUARTERS_LOCATION.lat,
    lng: KB_HEADQUARTERS_LOCATION.lng,
  });
  const [radiusM, setRadiusM] = useState(3000);
  const [category, setCategory] = useState("all");
  const [locationMode, setLocationMode] =
    useState<LocationMode>("fallback");
  const [desktopGpsNotice, setDesktopGpsNotice] = useState(false);
  const [selected, setSelected] = useState<MerchantPlace | null>(null);
  const selectedRecommendation = useRef<HTMLElement>(null);
  const desktopNoticeTimer = useRef<ReturnType<typeof setTimeout> | null>(
    null,
  );
  const select = useCallback((place: MerchantPlace) => setSelected(place), []);
  const { data, loading, error, refresh } = useResource(
    () =>
      endpoints.places({
        lat: center.lat,
        lng: center.lng,
        radiusM,
        category,
      }),
    [center.lat, center.lng, radiusM, category],
  );

  const useFallbackLocation = useCallback(() => {
    setCenter({
      lat: KB_HEADQUARTERS_LOCATION.lat,
      lng: KB_HEADQUARTERS_LOCATION.lng,
    });
    setLocationMode("fallback");
  }, []);

  const showDesktopGpsNotice = useCallback(() => {
    const hasFinePointer =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(pointer: fine)").matches;
    if (!isLikelyDesktopBrowser(navigator.userAgent, hasFinePointer)) return;
    setDesktopGpsNotice(true);
    if (desktopNoticeTimer.current) {
      clearTimeout(desktopNoticeTimer.current);
    }
    desktopNoticeTimer.current = setTimeout(
      () => setDesktopGpsNotice(false),
      2_800,
    );
  }, []);

  const locate = useCallback(() => {
    if (!navigator.geolocation) {
      useFallbackLocation();
      return;
    }
    setLocationMode("locating");
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        if (!isUsableKoreaCoordinate(coords.latitude, coords.longitude)) {
          useFallbackLocation();
          return;
        }
        setCenter({ lat: coords.latitude, lng: coords.longitude });
        setLocationMode("gps");
        showDesktopGpsNotice();
      },
      useFallbackLocation,
      { enableHighAccuracy: true, timeout: 8_000, maximumAge: 60_000 },
    );
  }, [showDesktopGpsNotice, useFallbackLocation]);

  useEffect(() => {
    locate();
  }, [locate]);

  useEffect(
    () => () => {
      if (desktopNoticeTimer.current) {
        clearTimeout(desktopNoticeTimer.current);
      }
    },
    [],
  );

  useEffect(() => {
    setSelected(null);
  }, [category, radiusM, center.lat, center.lng]);

  useEffect(() => {
    if (!selected) return;
    selectedRecommendation.current?.scrollIntoView({
      behavior: "smooth",
      block: "nearest",
    });
  }, [selected]);

  const categoryCount = (code: string) =>
    data?.categories.find((item) => item.code === code)?.count ?? 0;

  return (
    <AppShell
      title="혜택 지도"
      action={
        <button
          className={`mapLocateAction ${locationMode === "gps" ? "active" : ""}`}
          type="button"
          onClick={locate}
          aria-label="현재 위치로 이동"
        >
          <LocateFixed size={20} />
        </button>
      }
    >
      {loading && <LoadingState label="내 주변 가맹점 혜택을 찾고 있어요" />}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="mapPage">
          <div className="mapCanvas">
            <MerchantMap
              center={center}
              places={data.items}
              selectedId={selected?.id}
              onSelect={select}
              locationKind={locationMode === "gps" ? "gps" : "fallback"}
            />
            <div className="mapTopNotice">
              <ShieldCheck size={16} />
              <span>내 보유 KB카드 {data.owned_card_count}장만 비교</span>
            </div>
            {desktopGpsNotice && (
              <div
                className={styles.desktopGpsNotice}
                role="status"
                aria-live="polite"
              >
                <Monitor size={17} />
                <strong>PC 위치 안내</strong>
                <span>PC에서는 현재 위치가 정확하지 않을 수 있어요.</span>
              </div>
            )}
            <div className="mapRadiusControl" aria-label="검색 반경 선택">
              {[1000, 3000, 5000].map((value) => (
                <button
                  type="button"
                  className={radiusM === value ? "selected" : ""}
                  key={value}
                  onClick={() => setRadiusM(value)}
                >
                  {value / 1000}km
                </button>
              ))}
            </div>
          </div>

          <section className="merchantSheet">
            <div className="sheetHandle" />
            <div className="sheetLead">
              <div>
                <span>
                  {locationMode === "gps"
                    ? `내 위치 반경 ${radiusM / 1000}km`
                    : locationMode === "locating"
                      ? "현재 위치 확인 중 · KB국민은행 본점 기준"
                      : `KB국민은행 본점 기준 반경 ${radiusM / 1000}km`}
                </span>
                {locationMode !== "gps" && (
                  <small className={styles.fallbackAddress}>
                    {KB_HEADQUARTERS_LOCATION.address}
                  </small>
                )}
                <h1>가까운 곳부터 혜택 찾기</h1>
              </div>
              <StarFriend
                friend="ager"
                pose={2}
                motion="curious"
                className="mapFriend"
              />
            </div>

            {selected && (
              <section className="selectedMerchant" ref={selectedRecommendation}>
                <div className="selectedMerchantCard">
                  <CardVisual
                    name={selected.recommended_card}
                    code={selected.card_code}
                    accent="#5B55E7"
                    size="small"
                  />
                </div>
                <div>
                  <span>{selected.name} 결제 추천</span>
                  <h2>{selected.recommended_card}</h2>
                  <p>{selected.reason}</p>
                  <strong>보유카드 정책 기준 1순위</strong>
                  {selected.source && (
                    <small>출처 · 한국조폐공사 카드 가맹점 기본정보</small>
                  )}
                </div>
              </section>
            )}

            <div className="mapCategoryRail" aria-label="가맹점 업종 필터">
              {CATEGORY_OPTIONS.map(([code, label]) => (
                <button
                  type="button"
                  className={category === code ? "selected" : ""}
                  key={code}
                  onClick={() => setCategory(code)}
                >
                  <strong>{label}</strong>
                  <span>
                    {code === "all"
                      ? data.categories.reduce((sum, item) => sum + item.count, 0)
                      : categoryCount(code)}
                  </span>
                </button>
              ))}
            </div>

            <div className="mapPublicSource">
              <ShieldCheck size={15} />
              <div>
                <strong>네이버 지도 × {data.public_data.source}</strong>
                <span>
                  GPS 거리순 · 표준 업종분류 · 공공데이터{" "}
                  {data.public_data.integrated_count}건 연동
                </span>
              </div>
            </div>

            {data.items.length ? (
              <div className="merchantScroller">
                {data.items.slice(0, 30).map((place) => (
                  <button
                    type="button"
                    key={place.id}
                    className={selected?.id === place.id ? "selected" : ""}
                    onClick={() => setSelected(place)}
                  >
                    <div className="merchantDistance">
                      <strong>
                        {place.distance_m && place.distance_m >= 1000
                          ? `${(place.distance_m / 1000).toFixed(1)}km`
                          : `${place.distance_m ?? 0}m`}
                      </strong>
                      <span>{place.category}</span>
                    </div>
                    <div className="merchantCopy">
                      <strong>{place.name}</strong>
                      <span>{place.recommended_card}</span>
                      <em>보유카드 1순위</em>
                    </div>
                    <ChevronRight size={18} />
                  </button>
                ))}
              </div>
            ) : (
              <div className="mapEmpty">
                <MapPinned size={24} />
                <strong>이 조건의 인근 가맹점이 아직 없어요</strong>
                <span>검색 반경을 넓히거나 다른 업종을 선택해 보세요.</span>
              </div>
            )}
          </section>
        </div>
      )}
    </AppShell>
  );
}
