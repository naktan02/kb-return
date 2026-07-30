/**
 * KB 브랜드 표식과 스타프렌즈의 허용된 이미지·동작을 제공한다.
 * 캐릭터 원본 자산은 변형하지 않고, 표정 선택과 움직임은 CSS 클래스만 조합한다.
 */
import Image from "next/image";
import type { CSSProperties } from "react";

export type StarFriendName = "kiki" | "ager" | "bibi" | "lamu" | "collie";
export type StarFriendMotion = "action" | "curious" | "care" | "groove" | "grow";

const starFriends: Record<
  StarFriendName,
  {
    name: string;
    trait: string;
    image: string;
    motion: StarFriendMotion;
  }
> = {
  kiki: {
    name: "루나키키",
    trait: "다음 행동을 이끄는 열정 행동대장",
    image: "/brand/starfriends-kiki.png",
    motion: "action",
  },
  ager: {
    name: "포스아거",
    trait: "새 혜택을 탐색하는 호기심 대장",
    image: "/brand/starfriends-kiki.png",
    motion: "curious",
  },
  bibi: {
    name: "심쿵비비",
    trait: "혜택을 다정하게 챙기는 금융습관 코치",
    image: "/brand/starfriends-lamu.png",
    motion: "care",
  },
  lamu: {
    name: "롤로라무",
    trait: "소비계획을 긍정적으로 풀어주는 안내자",
    image: "/brand/starfriends-collie.png",
    motion: "groove",
  },
  collie: {
    name: "멜랑콜리",
    trait: "매달의 성장을 차분히 기록하는 코치",
    image: "/brand/starfriends-mello.png",
    motion: "grow",
  },
};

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
  return <StarFriend friend="bibi" pose={pose} className={className} />;
}

export function StarFriend({
  friend = "bibi",
  pose = 0,
  motion,
  className = "",
}: {
  friend?: StarFriendName;
  pose?: 0 | 1 | 2 | 3;
  motion?: StarFriendMotion;
  className?: string;
}) {
  const meta = starFriends[friend];
  return (
    <span
      className={`starCoach starFriend starFriendMotion--${motion ?? meta.motion} ${className}`}
      style={
        {
          "--pose": pose,
          "--friend-image": `url("${meta.image}")`,
        } as CSSProperties
      }
      role="img"
      aria-label={`${meta.name}, ${meta.trait}`}
    >
      <span className="starFriendSprite" aria-hidden="true" />
    </span>
  );
}

export function StarFriendsCrew() {
  return (
    <div className="starFriendsCrew" aria-label="KB 스타프렌즈 역할 소개">
      {(Object.keys(starFriends) as StarFriendName[]).map((friend, index) => {
        const meta = starFriends[friend];
        return (
          <article key={friend}>
            <StarFriend friend={friend} pose={(index % 4) as 0 | 1 | 2 | 3} />
            <strong>{meta.name}</strong>
            <span>{meta.trait}</span>
          </article>
        );
      })}
    </div>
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
