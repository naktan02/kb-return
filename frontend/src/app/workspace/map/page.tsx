"use client";

import { ChevronRight, LocateFixed, ShieldCheck } from "lucide-react";
import { useCallback, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { CardVisual } from "@/components/card-visual";
import { ErrorState, LoadingState } from "@/components/loading";
import { MerchantMap } from "@/components/merchant-map";
import { useResource } from "@/hooks/use-resource";
import { endpoints } from "@/lib/api";
import { won } from "@/lib/format";
import type { MerchantPlace } from "@/lib/types";

export default function MapPage() {
  const { data, loading, error, refresh } = useResource(endpoints.places, []);
  const [selected, setSelected] = useState<MerchantPlace | null>(null);
  const select = useCallback((place: MerchantPlace) => setSelected(place), []);

  return (
    <AppShell title="혜택 지도" action={<LocateFixed size={20} />}>
      {loading && <LoadingState label="주변 가맹점 혜택을 찾고 있어요" />}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="mapPage">
          <div className="mapCanvas">
            <MerchantMap
              center={data.center}
              places={data.items}
              selectedId={selected?.id}
              onSelect={select}
            />
            <div className="mapTopNotice">
              <ShieldCheck size={16} />
              <span>보유 KB카드 2장 기준</span>
            </div>
          </div>

          <section className="merchantSheet">
            <div className="sheetHandle" />
            <div className="sheetLead">
              <div>
                <span>강남역 주변</span>
                <h1>지금 여기서는 이 카드</h1>
              </div>
              <StarFriend
                friend="ager"
                pose={2}
                motion="curious"
                className="mapFriend"
              />
            </div>
            <div className="mapPublicSource">
              <ShieldCheck size={15} />
              <div>
                <strong>{data.public_data.source}</strong>
                <span>
                  기준일 스냅샷 연동 · 좌표 검증{" "}
                  {data.public_data.integrated_count}건
                </span>
              </div>
            </div>
            <div className="merchantScroller">
              {data.items.slice(0, 10).map((place) => (
                <button
                  type="button"
                  key={place.id}
                  className={selected?.id === place.id ? "selected" : ""}
                  onClick={() => setSelected(place)}
                >
                  <div className="merchantDistance">
                    <strong>{place.distance_m ? `${place.distance_m}m` : "공공"}</strong>
                    <span>{place.category}</span>
                  </div>
                  <div className="merchantCopy">
                    <strong>{place.name}</strong>
                    <span>{place.recommended_card}</span>
                    <em>약 {won(place.estimated_benefit_krw)}</em>
                  </div>
                  <ChevronRight size={18} />
                </button>
              ))}
            </div>
          </section>

          {selected && (
            <section className="selectedMerchant">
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
                <strong>예상 혜택 {won(selected.estimated_benefit_krw)}</strong>
                {selected.source && (
                  <small>출처 · 한국조폐공사 카드 가맹점 기본정보</small>
                )}
              </div>
            </section>
          )}
        </div>
      )}
    </AppShell>
  );
}
