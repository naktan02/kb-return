"use client";

import { MapPinned } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { MerchantPlace } from "@/lib/types";
import {
  getNaverMapsClientId,
  loadNaverMapsApi,
  type NaverMap,
  type NaverMarker,
  type NaverMapsApi,
} from "@/lib/naver-maps";

export function MerchantMap({
  center,
  places,
  selectedId,
  onSelect,
  locationKind,
}: {
  center: { lat: number; lng: number };
  places: MerchantPlace[];
  selectedId?: string;
  onSelect: (place: MerchantPlace) => void;
  locationKind: "gps" | "fallback";
}) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<NaverMap | null>(null);
  const apiRef = useRef<NaverMapsApi | null>(null);
  const markersRef = useRef<NaverMarker[]>([]);
  const listenersRef = useRef<unknown[]>([]);
  const userMarkerRef = useRef<NaverMarker | null>(null);
  const [mapError, setMapError] = useState<string | null>(null);
  const [mapReady, setMapReady] = useState(false);

  useEffect(() => {
    const clientId = getNaverMapsClientId();
    if (!clientId) {
      setMapError("네이버 지도 Client ID가 설정되지 않았습니다.");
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
          zoom: 15,
          zoomControl: true,
          zoomControlOptions: { position: maps.Position.TOP_RIGHT },
          scaleControl: false,
          mapDataControl: true,
        });
        mapRef.current = map;
        userMarkerRef.current = new maps.Marker({
          map,
          position,
          zIndex: 200,
          icon: locationMarkerIcon(locationKind),
        });
        setMapError(null);
        setMapReady(true);
      })
      .catch((reason: unknown) => {
        if (!cancelled) {
          setMapError(
            reason instanceof Error ? reason.message : "지도를 불러오지 못했습니다.",
          );
        }
      });
    return () => {
      cancelled = true;
      userMarkerRef.current?.setMap(null);
      mapRef.current?.destroy();
      mapRef.current = null;
      apiRef.current = null;
    };
  }, []); // 지도 인스턴스는 한 번만 생성하고 이후 좌표는 별도 동기화한다.

  useEffect(() => {
    const maps = apiRef.current;
    const map = mapRef.current;
    if (!maps || !map) return;
    const position = new maps.LatLng(center.lat, center.lng);
    map.setCenter(position);
    map.setZoom(15, true);
    userMarkerRef.current?.setMap(null);
    userMarkerRef.current = new maps.Marker({
      map,
      position,
      zIndex: 200,
      icon: locationMarkerIcon(locationKind),
    });
  }, [center.lat, center.lng, locationKind, mapReady]);

  useEffect(() => {
    const maps = apiRef.current;
    const map = mapRef.current;
    if (!maps || !map) return;
    markersRef.current.forEach((marker) => marker.setMap(null));
    listenersRef.current.forEach((listener) => maps.Event.removeListener(listener));
    markersRef.current = [];
    listenersRef.current = [];

    places.slice(0, 150).forEach((place) => {
      const selected = selectedId === place.id;
      const marker = new maps.Marker({
        map,
        position: new maps.LatLng(place.lat, place.lng),
        zIndex: selected ? 120 : 80,
        icon: {
          content: `<button class="merchantMarker${selected ? " selected" : ""}" type="button" aria-label="가맹점 선택">${categoryGlyph(place.merchant_category)}</button>`,
          anchor: { x: 21, y: 42 },
        },
      });
      markersRef.current.push(marker);
      listenersRef.current.push(
        maps.Event.addListener(marker, "click", () => onSelect(place)),
      );
    });
    return () => {
      markersRef.current.forEach((marker) => marker.setMap(null));
      listenersRef.current.forEach((listener) => maps.Event.removeListener(listener));
      markersRef.current = [];
      listenersRef.current = [];
    };
  }, [places, selectedId, onSelect, mapReady]);

  return (
    <div className="merchantMap" aria-label="네이버 가맹점 혜택 지도">
      <div ref={container} className="naverMapCanvas" />
      {mapError && (
        <div className="mapProviderError" role="status">
          <MapPinned size={20} />
          <strong>지점 목록은 계속 확인할 수 있어요</strong>
          <span>{mapError}</span>
        </div>
      )}
    </div>
  );
}

function locationMarkerIcon(locationKind: "gps" | "fallback") {
  if (locationKind === "gps") {
    return {
      content: '<div class="naverUserMarker"><span></span><i></i></div>',
      anchor: { x: 16, y: 16 },
    };
  }
  return {
    content:
      '<div aria-label="KB국민은행 본점" style="display:grid;width:38px;height:38px;place-items:center;border:3px solid white;border-radius:50% 50% 50% 0;color:#262626;background:#ffbc00;box-shadow:0 8px 18px rgba(0,0,0,.22);transform:rotate(-45deg)"><strong style="font:900 10px/1 Arial,sans-serif;transform:rotate(45deg)">KB</strong></div>',
    anchor: { x: 19, y: 38 },
  };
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
      education: "學",
      accommodation: "宿",
      leisure: "樂",
      telecom: "通",
      delivery: "배",
      culture: "文",
      shopping: "쇼",
      transit: "T",
      local: "KB",
    }[category] || "KB"
  );
}
