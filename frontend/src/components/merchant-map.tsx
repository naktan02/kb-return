"use client";

import { AttributionControl, Map, Marker } from "maplibre-gl";
import { useEffect, useRef } from "react";
import type { MerchantPlace } from "@/lib/types";

export function MerchantMap({
  center,
  places,
  selectedId,
  onSelect,
}: {
  center: { lat: number; lng: number };
  places: MerchantPlace[];
  selectedId?: string;
  onSelect: (place: MerchantPlace) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<Map | null>(null);

  useEffect(() => {
    if (!container.current || mapRef.current) return;
    const map = new Map({
      container: container.current,
      center: [center.lng, center.lat],
      zoom: 14.2,
      attributionControl: false,
      style: {
        version: 8,
        sources: {
          osm: {
            type: "raster",
            tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
            tileSize: 256,
            attribution: "© OpenStreetMap contributors",
          },
        },
        layers: [{ id: "osm", type: "raster", source: "osm" }],
      },
    });
    map.addControl(new AttributionControl({ compact: true }), "top-left");
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [center.lat, center.lng]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const markers = places.slice(0, 30).map((place) => {
      const element = document.createElement("button");
      element.className = `merchantMarker ${selectedId === place.id ? "selected" : ""}`;
      element.type = "button";
      element.title = place.name;
      element.setAttribute("aria-label", `${place.name}, ${place.recommended_card} 추천`);
      element.textContent = "KB";
      element.addEventListener("click", () => onSelect(place));
      return new Marker({ element, anchor: "bottom" })
        .setLngLat([place.lng, place.lat])
        .addTo(map);
    });
    return () => markers.forEach((marker) => marker.remove());
  }, [places, selectedId, onSelect]);

  return <div className="merchantMap" ref={container} aria-label="가맹점 혜택 지도" />;
}
