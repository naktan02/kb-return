/**
 * 0~100 값을 원형 진행률로 표현하는 순수 표시 컴포넌트다.
 * 숫자 의미와 접근성 레이블은 호출 화면이 전달하며 여기서 값을 계산하지 않는다.
 */
export function ProgressRing({
  value,
  label,
  tone = "yellow",
}: {
  value: number;
  label: string;
  tone?: "yellow" | "dark";
}) {
  const safe = Math.max(0, Math.min(100, value));
  return (
    <div
      className={`progressRing progressRing-${tone}`}
      style={{ "--progress": `${safe * 3.6}deg` } as React.CSSProperties}
      aria-label={`${label} ${safe}%`}
    >
      <div>
        <strong>{safe}%</strong>
        <span>{label}</span>
      </div>
    </div>
  );
}
