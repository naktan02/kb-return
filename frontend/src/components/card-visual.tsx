/**
 * 카드 코드에 대응하는 실제 상품 이미지를 일관된 비율로 표시한다.
 * 이미지가 없는 상품도 같은 레이아웃을 유지할 수 있도록 이름·색상 대체 표현을 제공한다.
 */
export function CardVisual({
  name,
  code,
  imageUrl,
  accent = "#ffbc00",
  size = "normal",
}: {
  name: string;
  code?: string;
  imageUrl?: string | null;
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
        src={imageUrl || `/cards/${encodeURIComponent(code || "KB-ALL")}.png`}
        alt={`${name} 실제 카드`}
        onError={(event) => {
          const fallback = `/cards/${encodeURIComponent(code || "KB-ALL")}.png`;
          if (event.currentTarget.src.endsWith(fallback)) return;
          event.currentTarget.src = fallback;
        }}
      />
    </div>
  );
}
