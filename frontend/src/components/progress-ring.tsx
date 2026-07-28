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

