"use client";

/**
 * 현재 위치 주변 가맹점을 업종별로 찾고 보유 KB카드 1순위를 보여주는 화면이다.
 * GPS가 없거나 한국 범위를 벗어난 좌표이면 KB국민은행 본점을 사용하며,
 * 지도 렌더링 실패와 가맹점 추천 목록은 서로 독립적으로 동작한다.
 */
import {
  ChevronRight,
  List,
  LocateFixed,
  Map as MapIcon,
  MapPinned,
  Monitor,
} from "lucide-react";
import {
  motion,
  type PanInfo,
  useDragControls,
} from "motion/react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { AppShell } from "@/components/app-shell";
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
  ["automotive", "자동차"],
  ["pets", "반려동물"],
  ["delivery", "배달"],
  ["education", "교육"],
  ["travel", "여행·항공"],
  ["accommodation", "숙박"],
  ["sports", "스포츠·운동"],
  ["leisure", "레저"],
  ["living", "생활"],
  ["telecom", "통신"],
  ["culture", "문화"],
  ["transit", "교통"],
] as const;

// fallback은 권한 거부·좌표 오류·위치 API 미지원 상태를 모두 포함한다.
// locating을 별도 상태로 둬 GPS 확인 중에 본점 주소가 확정 위치처럼 보이지 않게 한다.
type LocationMode = "fallback" | "locating" | "gps" | "map";
type SheetSnap = "expanded" | "half" | "peek";

const DEFAULT_SHEET_OFFSETS: Record<SheetSnap, number> = {
  expanded: 0,
  half: 320,
  peek: 520,
};

export default function MapPage() {
  const router = useRouter();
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
  const [sheetSnap, setSheetSnap] = useState<SheetSnap>("peek");
  const [sheetOffsets, setSheetOffsets] = useState(DEFAULT_SHEET_OFFSETS);
  const sheetRef = useRef<HTMLElement>(null);
  const sheetDragControls = useDragControls();
  const selectedRecommendation = useRef<HTMLElement>(null);
  const desktopNoticeTimer = useRef<ReturnType<typeof setTimeout> | null>(
    null,
  );
  const select = useCallback((place: MerchantPlace) => {
    setSelected(place);
    setSheetSnap("expanded");
  }, []);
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
    // 위치를 얻지 못한 상태에서도 빈 지도를 보이지 않고, 사전에 합의한
    // KB국민은행 본점 주변 혜택처를 즉시 다시 조회한다.
    setCenter({
      lat: KB_HEADQUARTERS_LOCATION.lat,
      lng: KB_HEADQUARTERS_LOCATION.lng,
    });
    setLocationMode("fallback");
    setSheetSnap("peek");
  }, []);

  const useMapCenter = useCallback(
    (nextCenter: { lat: number; lng: number }) => {
      // API가 지원하는 국내 좌표 안에서만 검색 중심을 바꾼다. 지도 자체는 계속
      // 움직일 수 있지만 범위를 벗어난 좌표로 잘못된 가맹점 요청을 보내지 않는다.
      if (!isUsableKoreaCoordinate(nextCenter.lat, nextCenter.lng)) return;
      setCenter(nextCenter);
      setLocationMode("map");
      setSelected(null);
    },
    [],
  );

  const showDesktopGpsNotice = useCallback(() => {
    // User-Agent와 fine pointer를 함께 보되 이 판정으로 GPS를 버리지는 않는다.
    // 데스크톱 브라우저 위치가 네트워크 기반일 수 있음을 짧게 알리는 용도다.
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
        // 잘못된 0,0 좌표나 해외 네트워크 추정값으로 국내 가맹점 API를 호출하지
        // 않도록 한국 서비스 범위를 먼저 확인한다.
        if (!isUsableKoreaCoordinate(coords.latitude, coords.longitude)) {
          useFallbackLocation();
          return;
        }
        setCenter({ lat: coords.latitude, lng: coords.longitude });
        setLocationMode("gps");
        setSheetSnap("peek");
        showDesktopGpsNotice();
      },
      useFallbackLocation,
      { enableHighAccuracy: true, timeout: 8_000, maximumAge: 60_000 },
    );
  }, [showDesktopGpsNotice, useFallbackLocation]);

  useEffect(() => {
    const sheet = sheetRef.current;
    if (!sheet) return;

    const measure = () => {
      const sheetHeight = sheet.offsetHeight;
      const halfVisible = Math.min(
        460,
        Math.max(350, window.innerHeight * 0.48),
      );
      const peekVisible = 190;
      setSheetOffsets({
        expanded: 0,
        half: Math.max(0, sheetHeight - halfVisible),
        peek: Math.max(0, sheetHeight - peekVisible),
      });
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(sheet);
    window.addEventListener("resize", measure);
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, []);

  const settleSheet = useCallback(
    (_event: MouseEvent | TouchEvent | PointerEvent, info: PanInfo) => {
      const projected =
        sheetOffsets[sheetSnap] + info.offset.y + info.velocity.y * 0.08;
      const nextSnap = (Object.keys(sheetOffsets) as SheetSnap[]).reduce(
        (nearest, candidate) =>
          Math.abs(sheetOffsets[candidate] - projected) <
          Math.abs(sheetOffsets[nearest] - projected)
            ? candidate
            : nearest,
        "expanded",
      );
      setSheetSnap(nextSnap);
    },
    [sheetOffsets, sheetSnap],
  );

  useEffect(() => {
    // 첫 진입 시 한 번 위치를 확인한다. locate는 useCallback으로 안정화되어
    // 관련 정책이 바뀔 때만 다시 실행된다.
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
    // 반경·업종·중심점이 바뀌면 이전 가맹점 상세를 닫는다. 새 목록에 없는
    // 선택 항목이 지도 위에 남아 보이는 상태 불일치를 방지한다.
    setSelected(null);
  }, [category, radiusM, center.lat, center.lng]);

  useEffect(() => {
    // 모바일 바텀시트 아래에서 선택 결과가 가려질 수 있어 카드가 생긴 뒤에만
    // 자연스럽게 보이는 영역으로 이동한다.
    if (!selected) return;
    selectedRecommendation.current?.scrollIntoView({
      behavior: "smooth",
      block: "nearest",
    });
  }, [selected]);

  const categoryCount = (code: string) =>
    data?.categories.find((item) => item.code === code)?.count ?? 0;
  const availableCategoryOptions = CATEGORY_OPTIONS.filter(
    ([code]) => code === "all" || categoryCount(code) > 0,
  );
  const classifiedPlaceCount =
    data?.categories.reduce(
      (sum, item) => sum + (item.code === "local" ? 0 : item.count),
      0,
    ) ?? 0;

  return (
    <AppShell>
      {loading && !data && (
        <LoadingState label="KB Re:Turn이 내 주변 혜택을 찾고 있어요" />
      )}
      {error && !data && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="mapPage">
          <div className="mapCanvas">
            <MerchantMap
              center={center}
              places={data.items}
              selectedId={selected?.id}
              onSelect={select}
              onCenterChange={useMapCenter}
              locationKind={
                locationMode === "gps"
                  ? "gps"
                  : locationMode === "map"
                    ? "map"
                    : "fallback"
              }
              radiusM={radiusM}
            />
            {loading && (
              <div className="mapRefreshing" role="status" aria-live="polite">
                <span />
                이곳 주변을 다시 찾고 있어요
              </div>
            )}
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
                  onClick={() => {
                    setRadiusM(value);
                    setSelected(null);
                  }}
                >
                  {value / 1000}km
                </button>
              ))}
            </div>
            <button
              className={`mapLocateAction ${locationMode === "gps" ? "active" : ""}`}
              type="button"
              onClick={locate}
              aria-label="현재 위치로 이동"
            >
              <LocateFixed size={20} />
            </button>
          </div>

          <motion.section
            ref={sheetRef}
            className={`merchantSheet merchantSheet--${sheetSnap}`}
            initial={false}
            animate={{ y: sheetOffsets[sheetSnap] }}
            transition={{ type: "spring", stiffness: 420, damping: 38 }}
            drag="y"
            dragControls={sheetDragControls}
            dragListener={false}
            dragConstraints={{ top: 0, bottom: sheetOffsets.peek }}
            dragElastic={0.035}
            dragMomentum={false}
            onDragEnd={settleSheet}
          >
            <div className="sheetControlBar">
              <div
                className="sheetDragTarget"
                role="separator"
                aria-label="혜택처 목록 높이 조절"
                aria-orientation="horizontal"
                tabIndex={0}
                onPointerDown={(event) => sheetDragControls.start(event)}
                onKeyDown={(event) => {
                  if (event.key === "ArrowUp") setSheetSnap("expanded");
                  if (event.key === "ArrowDown") setSheetSnap("peek");
                }}
              >
                <span className="sheetHandle" />
              </div>
              <div className="mapViewSwitcher" aria-label="지도와 목록 보기">
                <button
                  type="button"
                  className={sheetSnap === "peek" ? "selected" : ""}
                  onClick={() => setSheetSnap("peek")}
                >
                  <MapIcon size={16} /> 지도
                </button>
                <button
                  type="button"
                  className={sheetSnap !== "peek" ? "selected" : ""}
                  onClick={() => setSheetSnap("expanded")}
                >
                  <List size={16} /> 목록
                </button>
              </div>
            </div>

            <div className="merchantSheetViewport">
              <div className="sheetLead">
                <div>
                  <span>
                    {locationMode === "gps"
                      ? `내 위치 반경 ${radiusM / 1000}km`
                      : locationMode === "locating"
                        ? "현재 위치 확인 중 · KB국민은행 본점 기준"
                        : locationMode === "map"
                          ? `선택한 지도 중심 반경 ${radiusM / 1000}km`
                          : `KB국민은행 본점 기준 반경 ${radiusM / 1000}km`}
                  </span>
                  {(locationMode === "fallback" ||
                    locationMode === "locating") && (
                    <small className={styles.fallbackAddress}>
                      {KB_HEADQUARTERS_LOCATION.address}
                    </small>
                  )}
                  <h1>가까운 곳에서 혜택을 받아 볼까요?</h1>
                </div>
              </div>

              {selected && (
                <section
                  className="selectedMerchant"
                  ref={selectedRecommendation}
                >
                  <div className="selectedMerchantCard">
                    <CardVisual
                      name={selected.recommended_card}
                      code={selected.card_code}
                      accent="#5B55E7"
                      imageUrl={selected.card_image_url}
                      size="small"
                    />
                  </div>
                  <div>
                    <span>{selected.name}</span>
                    <h2>최대로 받을 수 있는 혜택</h2>
                    <strong>{selected.benefit_name}</strong>
                    <p>{selected.reason}</p>
                    <small>추천 카드 · {selected.recommended_card}</small>
                    <button
                      type="button"
                      onClick={() =>
                        router.push(`/workspace/cards/${selected.card_code}`)
                      }
                    >
                      카드 혜택 자세히 보기 <ChevronRight size={16} />
                    </button>
                  </div>
                </section>
              )}

            <div className="mapCategoryRail" aria-label="가맹점 업종 필터">
              {availableCategoryOptions.map(([code, label]) => (
                <button
                  type="button"
                  className={category === code ? "selected" : ""}
                  key={code}
                  onClick={() => setCategory(code)}
                >
                  <strong>{label}</strong>
                  <span>
                    {code === "all"
                      ? classifiedPlaceCount
                      : categoryCount(code)}
                  </span>
                </button>
              ))}
            </div>

            {data.items.length ? (
              <>
                <div className="merchantTableHead" aria-hidden="true">
                  <span>거리·업종</span>
                  <span>혜택처</span>
                  <span>추천</span>
                </div>
                <div className="merchantScroller">
                  {data.items.slice(0, 30).map((place) => (
                    <button
                      type="button"
                      key={place.id}
                      className={selected?.id === place.id ? "selected" : ""}
                      onClick={() => select(place)}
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
                        <em>추천 확인하기</em>
                      </div>
                      <ChevronRight size={18} />
                    </button>
                  ))}
                </div>
              </>
            ) : (
              <div className="mapEmpty">
                <MapPinned size={24} />
                <strong>앗, 이 근처에서는 아직 찾지 못했어요</strong>
                <span>조금 더 멀리 보거나 다른 종류를 골라 볼까요?</span>
              </div>
            )}
            </div>
          </motion.section>
        </div>
      )}
    </AppShell>
  );
}
