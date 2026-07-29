/**
 * 서버가 확정한 값의 한국어 표시 형식만 담당한다.
 * 금액 계산이나 반올림은 하지 않으며 null은 0원이 아닌 '비교 불가'로 구분한다.
 */
export function won(value: number | null | undefined): string {
  if (value === null || value === undefined) return "비교 불가";
  return `${new Intl.NumberFormat("ko-KR").format(value)}원`;
}

export function compactWon(value: number): string {
  if (value >= 10_000) {
    const amount = value / 10_000;
    return `${Number.isInteger(amount) ? amount : amount.toFixed(1)}만원`;
  }
  return won(value);
}

export function dateLabel(value: string): string {
  return new Intl.DateTimeFormat("ko-KR", {
    month: "long",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

export const categoryIcon: Record<string, string> = {
  cafe: "☕",
  online_shopping: "◼",
  transit: "↗",
  convenience: "＋",
  food: "●",
};
