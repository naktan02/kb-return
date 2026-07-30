import type { MerchantPlace } from "@/lib/types";

export type MerchantCluster = {
  id: string;
  lat: number;
  lng: number;
  places: MerchantPlace[];
};

/** 검색 반경과 화면 축척을 같은 기준으로 유지한다. */
export function zoomForSearchRadius(radiusM: number): number {
  if (radiusM <= 1_000) return 15;
  if (radiusM <= 3_000) return 14;
  return 13;
}

/**
 * 축소된 지도에서는 가까운 핀을 화면 격자 단위로 묶는다.
 * 위도가 높을수록 경도 1도의 실제 거리가 짧아지는 점을 보정해 서울 밖에서도
 * 군집이 한쪽 방향으로 과도하게 길어지지 않도록 한다.
 */
export function clusterMerchantPlaces(
  places: MerchantPlace[],
  zoom: number,
): MerchantCluster[] {
  if (zoom >= 15) {
    return places.map((place) => ({
      id: place.id,
      lat: place.lat,
      lng: place.lng,
      places: [place],
    }));
  }

  const cellSize = 0.0045 * 2 ** Math.max(0, 14 - zoom);
  const averageLatitude =
    places.reduce((sum, place) => sum + place.lat, 0) /
    Math.max(places.length, 1);
  const longitudeScale = Math.max(
    0.5,
    Math.cos((averageLatitude * Math.PI) / 180),
  );
  const cells = new Map<string, MerchantPlace[]>();

  for (const place of places) {
    const row = Math.floor(place.lat / cellSize);
    const column = Math.floor((place.lng * longitudeScale) / cellSize);
    const key = `${row}:${column}`;
    const members = cells.get(key);
    if (members) {
      members.push(place);
    } else {
      cells.set(key, [place]);
    }
  }

  return Array.from(cells.values(), (members) => ({
    id:
      members.length === 1
        ? members[0].id
        : `cluster-${members
            .map((place) => place.id)
            .sort()
            .join("-")}`,
    lat:
      members.reduce((sum, place) => sum + place.lat, 0) / members.length,
    lng:
      members.reduce((sum, place) => sum + place.lng, 0) / members.length,
    places: members,
  }));
}
