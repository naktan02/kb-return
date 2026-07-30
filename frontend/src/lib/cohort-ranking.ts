/** 백분위 값은 '상위 N%'로 표시하므로 작을수록 더 좋은 결과다. */
export function normalizeCohortPercentile(value: number | undefined): number {
  if (!Number.isFinite(value)) return 50;
  return Math.max(1, Math.min(99, Math.round(value ?? 50)));
}

/** 순위를 과장하지 않으면서 다음 행동을 가볍게 북돋는 한 문장을 고른다. */
export function cohortEncouragement(percentile: number): string {
  if (percentile <= 10) return "혜택을 정말 야무지게 챙기고 있어요!";
  if (percentile <= 25) return "좋아요, 혜택 감각이 아주 뛰어나요!";
  if (percentile <= 50) return "차근차근 잘 챙기고 있어요. 조금만 더 올라가 볼까요?";
  return "아직 더 챙길 수 있어요. 다음 혜택부터 같이 시작해 봐요!";
}
