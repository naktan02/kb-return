import { describe, expect, it } from "vitest";
import type { MerchantPlace } from "@/lib/types";
import {
  clusterMerchantPlaces,
  zoomForSearchRadius,
} from "./map-clustering";

const place = (id: string, lat: number, lng: number): MerchantPlace => ({
  id,
  name: id,
  category: "카페",
  merchant_category: "cafe",
  lat,
  lng,
  distance_m: 100,
  recommended_card: "노리2 체크카드",
  card_code: "KB-NORI2-KBPAY",
  card_image_url: null,
  estimated_benefit_krw: 1_000,
  benefit_name: "커피 할인",
  reason: "카페 혜택을 확인했어요.",
});

describe("merchant map clustering", () => {
  it("keeps map zoom synchronized with the selected search radius", () => {
    expect(zoomForSearchRadius(1_000)).toBe(15);
    expect(zoomForSearchRadius(3_000)).toBe(14);
    expect(zoomForSearchRadius(5_000)).toBe(13);
  });

  it("keeps every merchant selectable at a close zoom", () => {
    const clusters = clusterMerchantPlaces(
      [
        place("a", 37.5208, 126.9279),
        place("b", 37.521, 126.9281),
      ],
      15,
    );

    expect(clusters).toHaveLength(2);
    expect(clusters.every((cluster) => cluster.places.length === 1)).toBe(true);
  });

  it("groups nearby merchants and keeps distant merchants separate when zoomed out", () => {
    const clusters = clusterMerchantPlaces(
      [
        place("a", 37.5208, 126.9279),
        place("b", 37.521, 126.9281),
        place("c", 37.56, 126.99),
      ],
      12,
    );

    expect(clusters.map((cluster) => cluster.places.length).sort()).toEqual([
      1, 2,
    ]);
    expect(clusters.flatMap((cluster) => cluster.places)).toHaveLength(3);
  });
});
