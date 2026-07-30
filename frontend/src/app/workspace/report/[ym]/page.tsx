"use client";

/**
 * 월간 혜택 성적과 공인 통계 기반 비교 그룹을 보여주고 카드뉴스를 저장한다.
 * 비교 수치는 추정 여부와 출처를 함께 표시하며 실제 KB 회원 분포처럼 표현하지 않는다.
 */
import { Download, ExternalLink, LockKeyhole, Sparkles, TrendingUp } from "lucide-react";
import { motion } from "motion/react";
import { useParams } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/app-shell";
import { StarFriend } from "@/components/brand";
import { ErrorState, LoadingState } from "@/components/loading";
import { useResource } from "@/hooks/use-resource";
import { api } from "@/lib/api";
import { won } from "@/lib/format";

type Report = {
  year_month: string;
  captured_benefit_krw: number;
  missed_benefit_krw: number;
  potential_benefit_krw: number;
  capture_rate: number;
  previous_month_capture_rate: number;
  cohort: {
    label: string;
    percentile: number;
    message: string;
  };
  cohorts: Array<{
    code: string;
    label: string;
    available: boolean;
    source_observation_count: number;
    percentile: number | null;
    message: string;
    estimated: boolean;
    source_ids: string[];
    method: string;
    algorithm_version: string;
  }>;
  cohort_metric: string;
  cohort_notice: string;
  cohort_sources: Array<{
    id: string;
    label: string;
    url: string;
    use: string;
    checked_at: string;
    published_row_count: number | null;
    observation_unit: string;
  }>;
  character: {
    name: string;
    mood: string;
    message: string;
    unlocked_item: string;
  };
  category_rows: Array<{
    category: string;
    captured_krw: number;
    missed_krw: number;
  }>;
  privacy: string;
};

function downloadCardNews(report: Report) {
  // 외부 이미지나 폰트 파일을 직접 읽지 않는 Canvas로 만들어 CORS 실패를 피한다.
  // API가 확정한 금액·비교 문구만 그리며 화면에서 통계를 다시 계산하지 않는다.
  const canvas = document.createElement("canvas");
  canvas.width = 1080;
  canvas.height = 1350;
  const context = canvas.getContext("2d");
  if (!context) return;
  context.fillStyle = "#ffbc00";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.fillStyle = "#262626";
  context.font = "800 44px 'KBFG Text', sans-serif";
  context.fillText("KB Re:Turn", 80, 100);
  context.font = "400 70px 'KBFG Text', sans-serif";
  context.fillText("7월 혜택 성적표", 80, 230);
  context.font = "800 156px 'KBFG Text', sans-serif";
  context.fillText(`${report.capture_rate}%`, 80, 440);
  context.font = "600 38px 'KBFG Text', sans-serif";
  context.fillText("혜택을 챙긴 비율", 86, 500);
  context.fillStyle = "#ffffff";
  context.fillRect(80, 580, 920, 500);
  context.fillStyle = "#262626";
  context.font = "500 38px 'KBFG Text', sans-serif";
  context.fillText("이번 달 받은 혜택", 130, 665);
  context.font = "800 72px 'KBFG Text', sans-serif";
  context.fillText(won(report.captured_benefit_krw), 130, 760);
  context.fillStyle = "#147a56";
  context.font = "700 34px 'KBFG Text', sans-serif";
  context.fillText(report.cohort.message, 130, 845);
  context.fillStyle = "#262626";
  context.font = "400 29px 'KBFG Text', sans-serif";
  context.fillText(report.character.message, 130, 940);
  context.fillStyle = "#6b6963";
  context.font = "400 24px 'KBFG Text', sans-serif";
  context.fillText("개인정보 입력 없는 소비 프로필 · 발급 전 상품설명서 확인", 80, 1250);
  // 임시 링크는 DOM에 붙이지 않아도 브라우저 다운로드를 시작할 수 있다.
  const link = document.createElement("a");
  link.download = `KB-ReTurn-${report.year_month}-cardnews.png`;
  link.href = canvas.toDataURL("image/png");
  link.click();
}

export default function ReportPage() {
  const params = useParams<{ ym: string }>();
  const [selectedCohortCode, setSelectedCohortCode] = useState("SAME_SPEND");
  const { data, loading, error, refresh } = useResource(
    () => api<Report>(`/api/v1/user/reports/monthly/${params.ym}`),
    [params.ym],
  );
  const selectedCohort =
    data?.cohorts.find(
      (cohort) => cohort.code === selectedCohortCode && cohort.available,
    ) ?? data?.cohorts.find((cohort) => cohort.available);

  return (
    <AppShell title="월간 Re:Turn" back action={<Sparkles size={20} />}>
      {loading && (
        <LoadingState label="KB Re:Turn이 월간 혜택을 정리하고 있어요" />
      )}
      {error && <ErrorState message={error} retry={refresh} />}
      {data && (
        <div className="reportPage">
          <section className="reportHero">
            <span>2026년 7월</span>
            <h1>
              혜택을
              <br />
              <strong>{data.capture_rate}%</strong> 챙겼어요
            </h1>
            <p>{data.character.message}</p>
            <StarFriend friend="collie" pose={1} motion="grow" />
            <div className="reportDelta">
              <TrendingUp size={17} />
              지난달보다 +{data.capture_rate - data.previous_month_capture_rate}%p
            </div>
          </section>

          <section className="reportBenefitTotal">
            <div>
              <span>받은 혜택</span>
              <strong>{won(data.captured_benefit_krw)}</strong>
            </div>
            <div>
              <span>놓친 혜택</span>
              <strong>{won(data.missed_benefit_krw)}</strong>
            </div>
            <p>
              전체 가능 혜택 <strong>{won(data.potential_benefit_krw)}</strong>
            </p>
          </section>

          {selectedCohort && selectedCohort.percentile !== null && (
            <section className="cohortFeature" id="cohort-comparison">
              <div className="cohortTitleRow">
                <span>비슷한 지출 규모와 비교</span>
                <em>예상 순위</em>
              </div>
              <div className="cohortTabs" role="tablist" aria-label="비교 고객 선택">
                {data.cohorts.map((cohort) => (
                  <button
                    type="button"
                    role="tab"
                    aria-selected={cohort.code === selectedCohort.code}
                    className={cohort.code === selectedCohort.code ? "active" : ""}
                    disabled={!cohort.available}
                    onClick={() => setSelectedCohortCode(cohort.code)}
                    key={cohort.code}
                  >
                    {cohort.code === "SAME_SPEND"
                      ? "지출 규모"
                      : cohort.label.replace(" 그룹", "")}
                  </button>
                ))}
              </div>
              <motion.div
                className="cohortResult"
                key={selectedCohort.code}
                initial={{ opacity: 0, y: 14 }}
                animate={{ opacity: 1, y: 0 }}
              >
                <h2>
                  {selectedCohort.label}에서
                  <br />
                  <strong>상위 {selectedCohort.percentile}%</strong>
                </h2>
                <p className="cohortAssessment">{selectedCohort.message}</p>
                <div className="cohortTrack">
                  <i style={{ width: `${100 - selectedCohort.percentile}%` }} />
                  <b style={{ left: `${100 - selectedCohort.percentile}%` }}>나</b>
                </div>
                <p className="cohortPrivacy">
                  <LockKeyhole size={14} />
                  {data.privacy}
                </p>
              </motion.div>
              <small className="cohortNotice">
                공식 소비 통계{" "}
                {selectedCohort.source_observation_count.toLocaleString()}개를 참고한
                예상 결과예요.
              </small>
              <div className="cohortSources">
                {data.cohort_sources.map((source) => (
                  <a href={source.url} target="_blank" rel="noreferrer" key={source.id}>
                    {source.label}
                    <ExternalLink size={11} />
                  </a>
                ))}
              </div>
            </section>
          )}

          <section className="categoryReport">
            <h2>카테고리별 성적</h2>
            {data.category_rows.map((row) => {
              const total = row.captured_krw + row.missed_krw;
              return (
                <div key={row.category}>
                  <span>{row.category}</span>
                  <i>
                    <b style={{ width: `${(row.captured_krw / total) * 100}%` }} />
                  </i>
                  <strong>{won(row.captured_krw)}</strong>
                  <small>-{won(row.missed_krw)}</small>
                </div>
              );
            })}
          </section>

          <section className="unlockedReward">
            <div className="rewardVisual">
              <span>KB</span>
            </div>
            <div>
              <span>이번 달 습관 보상</span>
              <h2>{data.character.unlocked_item}</h2>
              <p>혜택을 60% 넘게 챙겨 코치 아이템이 열렸어요.</p>
            </div>
          </section>

          <button
            className="downloadCardNews"
            type="button"
            onClick={() => downloadCardNews(data)}
          >
            <Download size={18} />
            내 성적표 카드뉴스 저장
          </button>
        </div>
      )}
    </AppShell>
  );
}
