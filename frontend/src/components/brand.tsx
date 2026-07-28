import Image from "next/image";

export function KBBrand({ inverse = false }: { inverse?: boolean }) {
  return (
    <div className={`kbBrand ${inverse ? "kbBrandInverse" : ""}`} aria-label="KB금융그룹 KB Re:Turn">
      <span className="kbSymbol" aria-hidden="true" />
      <span className="kbBrandText">KB Re:Turn</span>
    </div>
  );
}

export function StarCoach({
  pose = 1,
  className = "",
}: {
  pose?: 0 | 1 | 2 | 3;
  className?: string;
}) {
  return (
    <span
      className={`starCoach ${className}`}
      style={{ "--pose": pose } as React.CSSProperties}
      role="img"
      aria-label="스타프렌즈 금융습관 코치"
    />
  );
}

export function StarFriendsGroup({ className = "" }: { className?: string }) {
  return (
    <Image
      className={className}
      src="/brand/starfriends-lamu.png"
      alt="KB금융그룹 스타프렌즈"
      width={762}
      height={256}
      priority
    />
  );
}

