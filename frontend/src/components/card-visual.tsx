export function CardVisual({
  name,
  code,
  accent = "#ffbc00",
  size = "normal",
}: {
  name: string;
  code?: string;
  accent?: string;
  size?: "small" | "normal" | "large";
}) {
  return (
    <div
      className={`cardVisual cardVisual-${size}`}
      style={{ "--card-accent": accent } as React.CSSProperties}
      aria-label={`${name} 실제 카드 이미지`}
    >
      <img
        src={`/cards/${encodeURIComponent(code || "KB-ALL")}.png`}
        alt={`${name} 실제 카드`}
      />
    </div>
  );
}
