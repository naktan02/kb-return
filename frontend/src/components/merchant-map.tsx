"use client";

/**
 * NAVER Maps 브라우저 SDK와 서버 정적 지도 폴백을 겹쳐 운용한다.
 * 지도 객체·마커·이벤트 리스너의 생명주기를 React 상태와 분리해 관리하며,
 * SDK가 실패해도 부모의 가맹점 목록과 카드 추천은 계속 사용할 수 있다.
 */
import { MapPinned } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { StarFriend } from "@/components/brand";
import {
  clusterMerchantPlaces,
  zoomForSearchRadius,
} from "@/lib/map-clustering";
import type { MerchantPlace } from "@/lib/types";
import {
  getNaverMapsClientId,
  loadNaverMapsApi,
  NAVER_MAP_AUTH_FAILURE_EVENT,
  type NaverMap,
  type NaverMarker,
  type NaverMapsApi,
} from "@/lib/naver-maps";

export function MerchantMap({
  center,
  places,
  selectedId,
  onSelect,
  onCenterChange,
  locationKind,
  radiusM,
}: {
  center: { lat: number; lng: number };
  places: MerchantPlace[];
  selectedId?: string;
  onSelect: (place: MerchantPlace) => void;
  onCenterChange: (center: { lat: number; lng: number }) => void;
  locationKind: "gps" | "fallback" | "map";
  radiusM: number;
}) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<NaverMap | null>(null);
  const apiRef = useRef<NaverMapsApi | null>(null);
  const markersRef = useRef<NaverMarker[]>([]);
  const listenersRef = useRef<unknown[]>([]);
  const mapListenersRef = useRef<unknown[]>([]);
  const [mapError, setMapError] = useState<string | null>(null);
  const [mapReady, setMapReady] = useState(false);
  const [zoomLevel, setZoomLevel] = useState(15);
  const selectedPlace = places.find((place) => place.id === selectedId);
  const staticMapSearch = new URLSearchParams({
    lat: String(center.lat),
    lng: String(center.lng),
  });
  if (selectedPlace) {
    staticMapSearch.set("selected_lat", String(selectedPlace.lat));
    staticMapSearch.set("selected_lng", String(selectedPlace.lng));
  }
  const staticMapUrl = `/api/v1/public/naver-map/static?${staticMapSearch.toString()}`;

  const clearMap = () => {
    // NAVER 객체는 React가 자동 정리할 수 없는 외부 자원이다. 마커를 지도에서
    // 분리하고 리스너·지도 참조를 비워 재진입 때 이전 객체가 남지 않게 한다.
    const maps = apiRef.current;
    markersRef.current.forEach((marker) => {
      try {
        marker.setMap(null);
      } catch {
        // 인증 실패 순간 SDK 객체가 이미 무효화될 수 있으므로 정리 오류는 무시한다.
      }
    });
    markersRef.current = [];
    if (maps) {
      listenersRef.current.forEach((listener) =>
        maps.Event.removeListener(listener),
      );
      mapListenersRef.current.forEach((listener) =>
        maps.Event.removeListener(listener),
      );
    }
    listenersRef.current = [];
    mapListenersRef.current = [];
    try {
      mapRef.current?.destroy();
    } catch {
      // 동적 SDK가 무효여도 아래 정적 지도 이미지는 계속 사용할 수 있다.
    }
    mapRef.current = null;
    apiRef.current = null;
  };

  useEffect(() => {
    // 지도 인스턴스는 마운트 때 한 번만 만든다. 중심점 변경은 아래 effect에서
    // setCenter로 반영해야 매 위치 변경마다 SDK와 모든 마커를 다시 만들지 않는다.
    const clientId = getNaverMapsClientId();
    if (!clientId) {
      setMapError("가까운 지점과 카드 추천은 그대로 확인할 수 있어요.");
      return;
    }
    let cancelled = false;
    void loadNaverMapsApi(clientId)
      .then((maps) => {
        if (cancelled || !container.current) return;
        apiRef.current = maps;
        const position = new maps.LatLng(center.lat, center.lng);
        const map = new maps.Map(container.current, {
          center: position,
          zoom: zoomForSearchRadius(radiusM),
          zoomControl: true,
          zoomControlOptions: { position: maps.Position.TOP_RIGHT },
          scaleControl: false,
          mapDataControl: true,
        });
        mapRef.current = map;
        setZoomLevel(map.getZoom());
        mapListenersRef.current.push(
          maps.Event.addListener(map, "zoom_changed", () => {
            setZoomLevel(map.getZoom());
          }),
          maps.Event.addListener(map, "dragend", () => {
            const movedCenter = map.getCenter();
            onCenterChange({
              lat: movedCenter.lat(),
              lng: movedCenter.lng(),
            });
          }),
        );
        setMapError(null);
        setMapReady(true);
      })
      .catch((reason: unknown) => {
        if (!cancelled) {
          clearMap();
          setMapReady(false);
          setMapError("가까운 지점과 카드 추천은 그대로 확인할 수 있어요.");
        }
      });
    return () => {
      cancelled = true;
      clearMap();
    };
  }, []); // 지도 인스턴스는 한 번만 생성하고 이후 좌표는 별도 동기화한다.

  useEffect(() => {
    // NAVER SDK의 전역 인증 실패 콜백을 컴포넌트 상태로 연결한다.
    const useStaticMap = () => {
      clearMap();
      setMapReady(false);
      setMapError("가까운 지점과 카드 추천은 그대로 확인할 수 있어요.");
    };
    window.addEventListener(NAVER_MAP_AUTH_FAILURE_EVENT, useStaticMap);
    return () =>
      window.removeEventListener(NAVER_MAP_AUTH_FAILURE_EVENT, useStaticMap);
  }, []);

  useEffect(() => {
    // GPS·폴백·지도 이동으로 검색 중심이 바뀌면 지도 중심을 같은 좌표로 맞춘다.
    const maps = apiRef.current;
    const map = mapRef.current;
    if (!maps || !map) return;
    const position = new maps.LatLng(center.lat, center.lng);
    map.setCenter(position);
  }, [center.lat, center.lng, mapReady]);

  useEffect(() => {
    // 반경 버튼은 조회 쿼리뿐 아니라 실제 지도 축척에도 즉시 반영한다.
    const map = mapRef.current;
    if (!map) return;
    map.setZoom(zoomForSearchRadius(radiusM), true);
  }, [radiusM, mapReady]);

  useEffect(() => {
    // 가맹점 목록이나 선택 상태가 바뀔 때 마커와 클릭 리스너를 한 묶음으로
    // 다시 만든다. 화면 성능과 SDK 객체 상한을 위해 서버 계약과 같은 150개로 제한한다.
    const maps = apiRef.current;
    const map = mapRef.current;
    if (!maps || !map) return;
    markersRef.current.forEach((marker) => marker.setMap(null));
    listenersRef.current.forEach((listener) => maps.Event.removeListener(listener));
    markersRef.current = [];
    listenersRef.current = [];

    const clusters = clusterMerchantPlaces(places.slice(0, 150), zoomLevel);
    clusters.forEach((cluster) => {
      const selected = cluster.places.some((place) => selectedId === place.id);
      const isCluster = cluster.places.length > 1;
      const marker = new maps.Marker({
        map,
        position: new maps.LatLng(cluster.lat, cluster.lng),
        zIndex: selected ? 120 : 80,
        icon: isCluster
          ? {
              content: `<button class="merchantClusterMarker${selected ? " selected" : ""}" type="button" aria-label="가맹점 ${cluster.places.length}곳 모아 보기"><span>${cluster.places.length}</span><small>혜택처</small></button>`,
              anchor: { x: 27, y: 27 },
            }
          : {
              content: `<button class="merchantMarker${selected ? " selected" : ""}" type="button" aria-label="가맹점 선택">${categoryGlyph(cluster.places[0].merchant_category)}</button>`,
              anchor: { x: 21, y: 42 },
            },
      });
      markersRef.current.push(marker);
      listenersRef.current.push(
        maps.Event.addListener(marker, "click", () => {
          if (!isCluster) {
            onSelect(cluster.places[0]);
            return;
          }
          map.setCenter(new maps.LatLng(cluster.lat, cluster.lng));
          map.setZoom(Math.min(17, zoomLevel + 2), true);
          onCenterChange({ lat: cluster.lat, lng: cluster.lng });
        }),
      );
    });
    return () => {
      markersRef.current.forEach((marker) => marker.setMap(null));
      listenersRef.current.forEach((listener) => maps.Event.removeListener(listener));
      markersRef.current = [];
      listenersRef.current = [];
    };
  }, [
    places,
    selectedId,
    onSelect,
    onCenterChange,
    mapReady,
    zoomLevel,
  ]);

  return (
    <div className="merchantMap" aria-label="네이버 가맹점 혜택 지도">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        className="naverStaticMap"
        src={staticMapUrl}
        alt="현재 위치 주변 네이버 지도"
      />
      <div
        ref={container}
        className={`naverMapCanvas ${mapReady ? "ready" : ""}`}
      />
      <div
        className={`mapCenterCharacter mapCenterCharacter--${locationKind}`}
        aria-label={
          locationKind === "gps"
            ? "현재 위치 중심"
            : locationKind === "map"
              ? "선택한 지도 중심"
              : "KB국민은행 본점 중심"
        }
      >
        <StarFriend friend="ager" pose={1} motion="curious" />
        <span>
          {locationKind === "gps"
            ? "내 위치"
            : locationKind === "map"
              ? "이곳에서 찾기"
              : "KB 본점"}
        </span>
      </div>
      {mapError && (
        <div className="mapProviderError" role="status">
          <MapPinned size={20} />
          <strong>간편 지도로 보여드리고 있어요</strong>
          <span>{mapError}</span>
        </div>
      )}
    </div>
  );
}

function categoryGlyph(category: string): string {
  return (
    {
      cafe: "☕",
      convenience: "24",
      food: "식",
      grocery: "장",
      healthcare: "+",
      bakery: "빵",
      beauty: "美",
      gas: "油",
      automotive: "車",
      pets: "펫",
      education: "學",
      travel: "旅",
      accommodation: "宿",
      sports: "動",
      leisure: "樂",
      living: "집",
      telecom: "通",
      delivery: "배",
      culture: "文",
      shopping: "쇼",
      transit: "T",
    }[category] || "KB"
  );
}
